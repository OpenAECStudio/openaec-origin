"""Eén lijst nog te doen: wat op iemand wacht, uit alle onderdelen bij elkaar.

Elk onderdeel heeft zijn eigen plek waar werk blijft liggen: een weekstaat die beoordeeld moet worden, een wijziging
die op akkoord wacht, een actiepunt uit een verslag, een werkbon, een telronde, een maatregel na een incident. Deze
module vraagt het ze allemaal en legt het in één lijst, met het dringendste bovenaan. Er wordt niets bewaard: de lijst
is steeds de stand van nu, en een punt verdwijnt als het werk in zijn eigen scherm gedaan is.

Een bron is een functie in `BRONNEN` die voor een gebruiker punten geeft: `{titel, uitleg, route, datum}`. Een bron
waarvan het doctype er niet is (ERPNext of Frappe HR staat er niet), slaat zichzelf over; een bron die een fout geeft,
wordt gelogd en overgeslagen, zodat de rest van de lijst blijft staan.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cstr, date_diff, formatdate, getdate, today

from openaec_bouw import uren

OPEN_TAAK = ("Open", "Working", "Pending Review", "Overdue")


class _Wie:
	"""De gebruiker voor wie de lijst is, met wat de bronnen steeds nodig hebben."""

	def __init__(self, gebruiker: str):
		self.gebruiker = gebruiker
		self.rollen = set(frappe.get_roles(gebruiker))
		self.medewerker = frappe.db.get_value("Employee", {"user_id": gebruiker, "status": "Active"}, "name") if frappe.db.exists("DocType", "Employee") else None
		self.beheert = gebruiker == "Administrator" or "System Manager" in self.rollen

	def heeft(self, *rollen: str) -> bool:
		return self.beheert or bool(self.rollen & set(rollen))


def _route(doctype: str, naam: str) -> str:
	return f"/desk/{frappe.scrub(doctype).replace('_', '-')}/{naam}"


def _punt(titel, uitleg, route, datum=None) -> dict:
	return {"titel": cstr(titel)[:140], "uitleg": cstr(uitleg)[:200], "route": route, "datum": getdate(datum) if datum else None}


# --- de bronnen -------------------------------------------------------------------------------------------------


def _toegewezen(w: _Wie) -> list[dict]:
	"""Wat in Frappe aan iemand is toegewezen: taken, en elk ander document met een toewijzing."""
	uit = []
	for t in frappe.get_all("ToDo", filters={"allocated_to": w.gebruiker, "status": "Open"}, fields=["name", "description", "reference_type", "reference_name", "date"], order_by="date asc", limit=100):
		tekst = frappe.utils.strip_html(t.description or "").strip()
		if t.reference_type and t.reference_name:
			uit.append(_punt(tekst or t.reference_name, f"{_(t.reference_type)} {t.reference_name}", _route(t.reference_type, t.reference_name), t.date))
		else:
			uit.append(_punt(tekst or t.name, "", _route("ToDo", t.name), t.date))
	return uit


def _weekstaten_beoordelen(w: _Wie) -> list[dict]:
	uit = []
	for naam in frappe.get_all("Weekstaat", filters={"status": "Ingediend"}, pluck="name", limit=200):
		doc = frappe.get_doc("Weekstaat", naam)
		if uren.mag_beoordelen(doc, w.gebruiker):
			uit.append(_punt(_("Weekstaat van {0}, week {1}").format(doc.medewerker_naam, doc.week), _("{0} uur, ingediend").format(doc.uren), _route("Weekstaat", naam), doc.ingediend_op))
	return uit


def _eigen_weekstaat(w: _Wie) -> list[dict]:
	if not w.medewerker:
		return []
	rijen = frappe.get_all("Weekstaat", filters={"medewerker": w.medewerker, "status": ("in", ("Concept", "Afgekeurd")), "week_van": ("<", uren.maandag())}, fields=["name", "week", "status", "week_van", "reden"])
	return [
		_punt(_("Je weekstaat van week {0}").format(r.week), _("Afgekeurd: {0}").format(r.reden) if r.status == "Afgekeurd" else _("Nog niet ingediend"), _route("Weekstaat", r.name), add_days(r.week_van, 7))
		for r in rijen
	]


def _verlof(w: _Wie) -> list[dict]:
	rijen = frappe.get_all("Leave Application", filters={"status": "Open", "docstatus": 0, "leave_approver": w.gebruiker}, fields=["name", "employee_name", "from_date", "to_date", "leave_type"], limit=100)
	return [_punt(_("Verlof van {0}").format(r.employee_name), f"{_(r.leave_type)}, {formatdate(r.from_date)} – {formatdate(r.to_date)}", _route("Leave Application", r.name), r.from_date) for r in rijen]


def _declaraties(w: _Wie) -> list[dict]:
	rijen = frappe.get_all("Expense Claim", filters={"approval_status": "Draft", "docstatus": 0, "expense_approver": w.gebruiker}, fields=["name", "employee_name", "total_claimed_amount", "posting_date"], limit=100)
	return [_punt(_("Declaratie van {0}").format(r.employee_name), frappe.utils.fmt_money(r.total_claimed_amount, currency="EUR"), _route("Expense Claim", r.name), r.posting_date) for r in rijen]


def _wijzigingen(w: _Wie) -> list[dict]:
	from openaec_bouw import kopers

	uit = []
	if w.heeft(*kopers.BEHEREN):
		for r in frappe.get_all("Wijziging", filters={"status": "Wacht op prijs"}, fields=["name", "titel", "soort", "modified"], limit=100):
			uit.append(_punt(r.titel, _("{0}: wacht op een prijs").format(_(r.soort)), _route("Wijziging", r.name), r.modified))
	for r in frappe.get_all("Wijziging", filters={"status": "In goedkeuring"}, fields=["name", "titel", "soort", "modified"], limit=200):
		open_ = frappe.get_all("Wijziging Goedkeuring", filters={"parent": r.name, "status": "Open"}, fields=["partij", "wie"])
		voor_mij = [g.partij for g in open_ if g.wie == w.gebruiker]
		if not voor_mij:
			# Een partij zonder naam tekent wie de verkoop of het project beheert; de koper tekent zelf, in het portaal.
			voor_mij = [g.partij for g in open_ if not g.wie and g.partij != "Koper" and w.heeft(*(kopers.BEGELEIDEN if g.partij == "Kopersbegeleider" else kopers.BEHEREN))]
		if voor_mij:
			uit.append(_punt(r.titel, _("{0}: wacht op akkoord van {1}").format(_(r.soort), ", ".join(_(p) for p in voor_mij)), _route("Wijziging", r.name), r.modified))
	return uit


def _actiepunten(w: _Wie) -> list[dict]:
	if not w.medewerker:
		return []
	rijen = frappe.get_all("Vergaderactiepunt", filters={"medewerker": w.medewerker, "status": "Open", "parenttype": "Vergaderverslag"}, fields=["parent", "omschrijving", "uiterlijk"], limit=200)
	titels = dict(frappe.get_all("Vergaderverslag", filters={"name": ("in", [r.parent for r in rijen] or [""])}, fields=["name", "title"], as_list=True))
	return [_punt(r.omschrijving, _("Actiepunt uit {0}").format(titels.get(r.parent) or r.parent), _route("Vergaderverslag", r.parent), r.uiterlijk) for r in rijen if r.parent in titels]


def _werkbonnen(w: _Wie) -> list[dict]:
	if not w.medewerker:
		return []
	rijen = frappe.get_all("Werkbon", filters={"monteur": w.medewerker, "status": ("in", ("Open", "Gepland", "Onderweg"))}, fields=["name", "soort", "klant", "melding", "gepland_op", "uiterlijk", "spoed"], limit=100)
	return [_punt(f"{_(r.soort)}: {r.klant or r.name}", (_("Spoed") + ". " if r.spoed else "") + cstr(r.melding), f"/werkbon/{r.name}", r.gepland_op or r.uiterlijk) for r in rijen]


def _telrondes(w: _Wie) -> list[dict]:
	if not w.heeft("Stock Manager"):
		return []
	rijen = frappe.get_all("Telronde", filters={"status": "Open"}, fields=["name", "magazijn", "te_tellen", "aantal_geteld", "verschillen", "creation"], limit=50)
	return [
		_punt(_("Telronde {0}").format(r.magazijn), _("{0} van {1} geteld, {2} verschillen").format(r.aantal_geteld, r.te_tellen, r.verschillen), _route("Telronde", r.name), add_days(r.creation, 7))
		for r in rijen
		if r.te_tellen and r.aantal_geteld >= r.te_tellen
	]


def _bestellijst(w: _Wie) -> list[dict]:
	if not w.heeft("Purchase User", "Purchase Manager", "Stock Manager"):
		return []
	aantal = frappe.db.count("Bestelregel", {"status": "Open"})
	return [_punt(_("{0} regels op de bestellijst").format(aantal), _("Nog niet besteld"), "/desk/magazijn")] if aantal else []


def _maatregelen(w: _Wie) -> list[dict]:
	uit = []
	for r in frappe.get_all("Incident Maatregel", filters={"wie": w.gebruiker, "gereed": 0, "parenttype": "Incident"}, fields=["parent", "omschrijving", "uiterlijk"], limit=100):
		uit.append(_punt(r.omschrijving, _("Maatregel na incident {0}").format(r.parent), _route("Incident", r.parent), r.uiterlijk))
	for r in frappe.get_all("Vergunningvoorwaarde", filters={"verantwoordelijke": w.gebruiker, "gereed": 0, "parenttype": "Vergunning"}, fields=["parent", "omschrijving", "uiterlijk"], limit=100):
		uit.append(_punt(r.omschrijving, _("Voorwaarde bij vergunning {0}").format(r.parent), _route("Vergunning", r.parent), r.uiterlijk))
	return uit


def _afwijkingen(w: _Wie) -> list[dict]:
	if not w.medewerker:
		return []
	rijen = frappe.get_all("Borgingsafwijking", filters={"verantwoordelijke": w.medewerker, "status": ("in", ("Open", "In herstel", "Heropend"))}, fields=["name", "omschrijving", "ernst", "uiterlijk", "project"], limit=100)
	return [_punt(r.omschrijving, _("Afwijking, ernst {0}").format(_(r.ernst)), _route("Borgingsafwijking", r.name), r.uiterlijk) for r in rijen]


def _certificaten(w: _Wie) -> list[dict]:
	if not w.medewerker:
		return []
	rijen = frappe.get_all("Certificaat", filters={"medewerker": w.medewerker, "status": ("in", ("Verloopt binnenkort", "Verlopen"))}, fields=["name", "soort", "geldig_tot", "status"], limit=50)
	return [_punt(_("Je certificaat {0}").format(r.soort), _(r.status), _route("Certificaat", r.name), r.geldig_tot) for r in rijen]


def _materieel(w: _Wie) -> list[dict]:
	if not w.medewerker:
		return []
	rijen = frappe.get_all("Materieel", filters={"medewerker": w.medewerker, "status": "Uitgegeven", "keuring_status": ("in", ("Verloopt binnenkort", "Verlopen", "Afgekeurd"))}, fields=["name", "naam", "keuring_status", "keuring_tot"], limit=50)
	return [_punt(_("{0} moet gekeurd worden").format(r.naam), _(r.keuring_status), _route("Materieel", r.name), r.keuring_tot) for r in rijen]


def _voorstellen(w: _Wie) -> list[dict]:
	"""Inkoopfacturen waar de assistent een boeking bij heeft voorgesteld die nog niemand heeft nagekeken."""
	if not w.heeft("Accounts User", "Accounts Manager") or not frappe.db.has_column("Purchase Invoice", "xyz_voorstel_status"):
		return []
	rijen = frappe.get_all("Purchase Invoice", filters={"docstatus": 0, "xyz_voorstel_status": "Voorgesteld"}, fields=["name", "supplier_name", "grand_total", "currency", "due_date"], limit=100)
	return [_punt(_("Inkoopfactuur van {0}").format(r.supplier_name), _("{0}: boekingsvoorstel nakijken").format(frappe.utils.fmt_money(r.grand_total, currency=r.currency)), _route("Purchase Invoice", r.name), r.due_date) for r in rijen]


def _incasso(w: _Wie) -> list[dict]:
	if not w.heeft("Accounts User", "Accounts Manager") or not frappe.db.exists("DocType", "Incassobatch"):
		return []
	rijen = frappe.get_all("Incassobatch", filters={"status": "Concept"}, fields=["name", "incassodatum", "totaal", "aantal"], limit=20)
	return [_punt(_("Incassobatch {0}").format(r.name), _("{0} incasso's, nog niet naar de bank").format(r.aantal), _route("Incassobatch", r.name), r.incassodatum) for r in rijen]


def _projectvragen(w: _Wie) -> list[dict]:
	"""De vragen die de gebruiker stelde: wachten op antwoord (te laat na "antwoord nodig vóór"), of beantwoord en nog te sluiten."""
	rijen = frappe.get_all("Projectvraag", filters={"gesteld_door": w.gebruiker, "status": ("in", ("Gesteld", "Beantwoord"))}, fields=["name", "project", "nummer", "onderwerp", "status", "aan_naam", "contact", "antwoord_voor"], limit=200)
	uit = []
	for r in rijen:
		if r.status == "Gesteld":
			uit.append(_punt(r.onderwerp, _("Vraag {0} op {1}: wacht op antwoord van {2}").format(r.nummer, r.project, r.aan_naam or r.contact or "?"), _route("Projectvraag", r.name), r.antwoord_voor))
		else:
			uit.append(_punt(r.onderwerp, _("Vraag {0} op {1}: beantwoord, nog verwerken en sluiten").format(r.nummer, r.project), _route("Projectvraag", r.name)))
	return uit


def _garanties(w: _Wie) -> list[dict]:
	"""Een garantie die binnen 30 dagen afloopt (voor de eigenaar en de administratie) en een inhouding die vrijvalt."""
	from openaec_bouw import inhoudingen

	administratie = w.heeft("Accounts User", "Accounts Manager")
	uit = []
	for g in inhoudingen.verloopt_binnenkort():
		if administratie or g.owner == w.gebruiker:
			uit.append(_punt(_("{0} van {1} loopt af").format(_(g.soort), g.partij_naam), frappe.utils.fmt_money(g.bedrag, currency="EUR"), _route("Bankgarantie", g.name), g.einddatum))
	if administratie:
		for p in inhoudingen.vrij_te_geven():
			uit.append(_punt(_("Inhouding opvragen: {0}").format(p.project_name), _("{0} staat nog bij de opdrachtgever").format(frappe.utils.fmt_money(p.bedrag, currency="EUR")), _route("Project", p.name), p.vrijval))
	return uit


def _inkoopakkoord(w: _Wie) -> list[dict]:
	"""De documenten die op het akkoord van de gebruiker wachten (de stap van een goedkeuringsstroom die aan de beurt
	is, ook als vervanger, of de goedkeurder uit de Bedrijfsinstellingen), en zijn eigen afgekeurde concepten."""
	from openaec_bouw import goedkeuring

	def geld(r) -> str:
		return frappe.utils.fmt_money(r.bedrag, currency=frappe.get_cached_value("Company", r.bedrijf, "default_currency") or "EUR")

	uit = []
	for r in goedkeuring.wacht_op(w.gebruiker):
		uitleg = _("{0}, {1} zonder btw").format(r.name, geld(r))
		if r.stap:
			uitleg += " · " + r.stap
		if r.namens:
			uitleg += " · " + _("als vervanger van {0}").format(frappe.utils.get_fullname(r.namens))
		uit.append(_punt(_("Akkoord geven: {0} van {1}").format(_(r.doctype), r.partij or "?"), uitleg, _route(r.doctype, r.name), r.datum))
	for r in goedkeuring.afgekeurd_van(w.gebruiker):
		uit.append(_punt(_("Afgekeurd: {0} van {1}").format(_(r.doctype), r.partij or "?"), r.opmerking or r.name, _route(r.doctype, r.name)))
	return uit


def _opleveringen(w: _Wie) -> list[dict]:
	"""Getekende opnames waarvan de punten binnen een week hersteld moeten zijn of al te laat zijn."""
	from openaec_bouw import oplevering

	return [
		_punt(r.titel, _("{0} punten open, hersteld vóór {1}").format(r.open_punten, formatdate(r.herstel_voor)), _route("Oplevering", r.name), r.herstel_voor)
		for r in oplevering.te_herstellen(w.gebruiker, w.heeft("Projects Manager"))
	]


def _nazorg(w: _Wie) -> list[dict]:
	"""Open meldingen bij een woning: nog door te zetten (zonder datum: er is geen termijn afgesproken), of doorgezet
	met de datum waarop het hersteld moet zijn."""
	from openaec_bouw import nazorg

	uit = []
	issue = nazorg.mag_issue(w.gebruiker)

	def route(r) -> str:
		# Zonder rechten op de Issues van ERPNext opent de melding in het rapport Nazorgmeldingen bij die woning.
		return _route("Issue", r.name) if issue else nazorg.route(r.name, r.bouwnummer, w.gebruiker)

	for r in nazorg.open_voor(w.gebruiker, w.rollen):
		if r.xyz_onderaannemer:
			uit.append(_punt(r.subject, _("Bouwnummer {0}: doorgezet, volgen tot het hersteld is").format(r.nummer), route(r), r.xyz_herstel_voor))
		else:
			uit.append(_punt(r.subject, _("Bouwnummer {0}: nieuwe melding, nog beoordelen en doorzetten").format(r.nummer), route(r)))
	return uit


# (sleutel, de doctypes die er moeten zijn, de functie); de kop staat in `_koppen`
BRONNEN = (
	("toegewezen", ("ToDo",), _toegewezen),
	("weekstaten", ("Weekstaat",), _weekstaten_beoordelen),
	("eigen-weekstaat", ("Weekstaat",), _eigen_weekstaat),
	("verlof", ("Leave Application",), _verlof),
	("declaraties", ("Expense Claim",), _declaraties),
	("wijzigingen", ("Wijziging",), _wijzigingen),
	("actiepunten", ("Vergaderverslag",), _actiepunten),
	("werkbonnen", ("Werkbon",), _werkbonnen),
	("afwijkingen", ("Borgingsafwijking",), _afwijkingen),
	("maatregelen", ("Incident", "Vergunning"), _maatregelen),
	("telrondes", ("Telronde",), _telrondes),
	("bestellijst", ("Bestelregel",), _bestellijst),
	("voorstellen", ("Purchase Invoice",), _voorstellen),
	("incasso", ("Incassobatch",), _incasso),
	("inkoopakkoord", ("Purchase Order", "Purchase Invoice"), _inkoopakkoord),
	("opleveringen", ("Oplevering",), _opleveringen),
	("nazorg", ("Issue", "Bouwnummer"), _nazorg),
	("garanties", ("Bankgarantie",), _garanties),
	("projectvragen", ("Projectvraag",), _projectvragen),
	("certificaten", ("Certificaat",), _certificaten),
	("materieel", ("Materieel",), _materieel),
)

def _koppen() -> dict:
	return {
		"toegewezen": _("Aan jou toegewezen"),
		"weekstaten": _("Weekstaten beoordelen"),
		"eigen-weekstaat": _("Je eigen weekstaat"),
		"verlof": _("Verlof goedkeuren"),
		"declaraties": _("Declaraties goedkeuren"),
		"wijzigingen": _("Wijzigingen"),
		"actiepunten": _("Actiepunten uit verslagen"),
		"werkbonnen": _("Werkbonnen"),
		"afwijkingen": _("Afwijkingen herstellen"),
		"maatregelen": _("Maatregelen en voorwaarden"),
		"telrondes": _("Telrondes goedkeuren"),
		"bestellijst": _("Bestellen"),
		"voorstellen": _("Boekingsvoorstellen nakijken"),
		"incasso": _("Incasso"),
		"inkoopakkoord": _("Goedkeuren"),
		"opleveringen": _("Opleverpunten"),
		"nazorg": _("Garantie en nazorg"),
		"garanties": _("Garanties en inhoudingen"),
		"projectvragen": _("Vragen aan de ontwerpende partij"),
		"certificaten": _("Je certificaten"),
		"materieel": _("Materieel bij jou"),
	}



def _dringend(datum, vandaag) -> str:
	if not datum:
		return ""
	dagen = date_diff(datum, vandaag)
	return "te-laat" if dagen < 0 else "vandaag" if dagen == 0 else "deze-week" if dagen <= 7 else ""


def lijst(gebruiker: str | None = None) -> dict:
	"""Wat op `gebruiker` wacht, per bron, met het dringendste bovenaan."""
	w = _Wie(gebruiker or frappe.session.user)
	vandaag = getdate(today())
	groepen, koppen = [], _koppen()
	for sleutel, doctypes, functie in BRONNEN:
		if not all(frappe.db.exists("DocType", d) for d in doctypes):
			continue
		try:
			punten = functie(w)
		except Exception:
			frappe.log_error(title=f"Nog te doen: bron {sleutel} gaf een fout")
			continue
		if not punten:
			continue
		for p in punten:
			p["dringend"] = _dringend(p["datum"], vandaag)
		punten.sort(key=lambda p: (p["datum"] is None, p["datum"] or vandaag))
		groepen.append({"sleutel": sleutel, "kop": koppen[sleutel], "punten": punten})
	alle = [p for g in groepen for p in g["punten"]]
	return {
		"groepen": groepen,
		"aantal": len(alle),
		"te_laat": sum(p["dringend"] == "te-laat" for p in alle),
		"vandaag": sum(p["dringend"] == "vandaag" for p in alle),
	}


@frappe.whitelist()
def mijn() -> dict:
	"""De lijst van wie is ingelogd; voor het scherm Nog te doen."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Log eerst in."), frappe.PermissionError)
	return lijst()


@frappe.whitelist()
def aantal() -> dict:
	"""Alleen de tellers; voor het cijfer in het menu."""
	uit = mijn()
	return {k: uit[k] for k in ("aantal", "te_laat", "vandaag")}
