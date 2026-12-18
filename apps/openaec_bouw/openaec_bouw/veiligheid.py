"""Kwaliteit en veiligheid: werkplekinspecties, incidenten en de certificaten van mensen.

- **Werkplekinspectie**: een ronde over de bouwplaats of de werkplaats langs vaste punten (`PUNTEN`), elk met een
  oordeel. Wat niet in orde is, wordt een taak in het project (`maak_taken`).
- **Incident**: een ongeval, een bijna-ongeval, een gevaarlijke situatie, milieu of schade. Iedere medewerker mag
  melden; het onderzoek en de maatregelen (ook taken) zijn voor wie projecten beheert.
- **Certificaat**: wat iemand mag (VCA, BHV, heftruck), met de datum tot wanneer. De einddatum volgt uit de soort; de
  status schuift elke dag mee, en HR krijgt een melding voordat een certificaat verloopt (`dagelijks`).

De module staat per omgeving aan of uit, en een bedrijf in een groep kan haar voor zichzelf uitzetten
(`mogelijkheden`): een bedrijf dat haar uit heeft staan, legt hier niets vast.
"""

import frappe
from frappe import _
from frappe.utils import add_days, add_years, cint, date_diff, getdate, today

from openaec_bouw import profiel

MODULE = "veiligheid"
PAD = "projecten/veiligheid"
# Waar een ronde standaard langs gaat. Een inspecteur haalt weg wat niet speelt en vult aan wat hij ziet.
PUNTEN = (
	"Orde en netheid",
	"Persoonlijke beschermingsmiddelen",
	"Steigers, ladders en trappen",
	"Valgevaar: randen, sparingen en vloeropeningen",
	"Elektra en verlichting",
	"Gereedschap en machines",
	"Hijsen en materieel",
	"Gevaarlijke stoffen",
	"Brandveiligheid en vluchtwegen",
	"Afzetting, toegang en verkeer",
	"EHBO en noodvoorzieningen",
)
BINNENKORT = 60  # dagen: zo lang van tevoren heet een certificaat "Verloopt binnenkort"
MELDEN = (60, 30, 7, 0)  # dagen voor het verlopen


def aan() -> bool:
	return MODULE in (profiel.ingeschakeld() or [])


def _vereis_bij(bedrijf: str | None) -> None:
	"""Een bedrijf dat de module voor zichzelf uitzette, legt hier niets vast."""
	from openaec_bouw import mogelijkheden

	if bedrijf and aan() and not mogelijkheden.staat_aan(PAD, bedrijf):
		frappe.throw(_("Kwaliteit en veiligheid staat bij {0} uit (Mogelijkheden, per bedrijf).").format(bedrijf))


def _kort(tekst: str | None, lengte: int = 140) -> str:
	tekst = " ".join((tekst or "").split())
	return tekst if len(tekst) <= lengte else tekst[: lengte - 1] + "…"


# --- certificaten -----------------------------------------------------------------------------------------------


def status_certificaat(geldig_tot, op=None) -> str:
	if not geldig_tot:
		return "Geldig"
	over = date_diff(geldig_tot, op or today())
	return "Verlopen" if over < 0 else "Verloopt binnenkort" if over <= BINNENKORT else "Geldig"


def reken_certificaat(doc) -> None:
	"""De einddatum uit de afgifte en de soort, als hij niet is ingevuld; daarna de status."""
	if not doc.geldig_tot and doc.afgegeven_op:
		jaren = cint(frappe.db.get_value("Certificaatsoort", doc.soort, "geldig_jaren"))
		if jaren:
			doc.geldig_tot = add_days(add_years(doc.afgegeven_op, jaren), -1)
	if doc.afgegeven_op and doc.geldig_tot and getdate(doc.geldig_tot) < getdate(doc.afgegeven_op):
		frappe.throw(_("Geldig tot ligt voor de afgifte"))
	doc.status = status_certificaat(doc.geldig_tot)


def _hr() -> list[str]:
	"""Wie de melding krijgt: de gebruikers met de rol HR Manager."""
	return frappe.get_all("Has Role", filters={"role": "HR Manager", "parenttype": "User", "parent": ("not in", frappe.STANDARD_USERS)}, pluck="parent", distinct=True)


def certificaten_bijwerken(op=None) -> dict:
	"""De status van elk certificaat met een einddatum, en de meldingen van vandaag (of van de dag `op`)."""
	vandaag, gewijzigd, gemeld = getdate(op or today()), 0, 0
	for c in frappe.get_all("Certificaat", filters={"geldig_tot": ("is", "set")}, fields=["name", "status", "geldig_tot", "medewerker", "medewerker_naam", "soort"]):
		status = status_certificaat(c.geldig_tot, vandaag)
		if status != c.status:
			frappe.db.set_value("Certificaat", c.name, "status", status, update_modified=False)
			gewijzigd += 1
		over = date_diff(c.geldig_tot, vandaag)
		if over not in MELDEN:
			continue
		tekst = (
			_("{0} van {1} verloopt vandaag").format(c.soort, c.medewerker_naam)
			if over == 0
			else _("{0} van {1} verloopt over {2} dagen").format(c.soort, c.medewerker_naam, over)
		)
		eigen = frappe.db.get_value("Employee", c.medewerker, "user_id")
		for gebruiker in {*_hr(), *([eigen] if eigen else [])}:
			frappe.get_doc(
				{"doctype": "Notification Log", "for_user": gebruiker, "type": "Alert", "document_type": "Certificaat", "document_name": c.name, "subject": tekst}
			).insert(ignore_permissions=True)
			gemeld += 1
	return {"gewijzigd": gewijzigd, "gemeld": gemeld}


@frappe.whitelist()
def mag_werken(medewerker: str, soort: str) -> bool:
	"""Of de medewerker dit certificaat nu geldig heeft: de vraag bij de poort van een bouwplaats."""
	frappe.has_permission("Certificaat", "read", throw=True)
	return bool(frappe.db.exists("Certificaat", {"medewerker": medewerker, "soort": soort, "status": ("!=", "Verlopen")}))


# --- werkplekinspecties -----------------------------------------------------------------------------------------


def standaardpunten(doc) -> None:
	"""Een nieuwe inspectie zonder punten begint met de vaste ronde."""
	if not doc.get("punten"):
		for onderwerp in PUNTEN:
			doc.append("punten", {"onderwerp": onderwerp})


def reken_inspectie(doc) -> None:
	if doc.project and not doc.bedrijf:
		doc.bedrijf = frappe.db.get_value("Project", doc.project, "company")
	_vereis_bij(doc.bedrijf)
	doc.inspecteur = doc.inspecteur or frappe.session.user
	doc.niet_in_orde = sum(1 for p in doc.get("punten") or [] if p.oordeel == "Niet in orde")
	waar = doc.plek or (frappe.db.get_value("Project", doc.project, "project_name") if doc.project else "") or doc.bedrijf
	doc.titel = _kort(f"{waar} {frappe.utils.formatdate(doc.datum)}")
	if doc.status == "Afgerond" and any(not p.oordeel for p in doc.get("punten") or []):
		frappe.throw(_("Geef elk punt een oordeel voordat je de inspectie afrondt; wat niet speelt, is N.v.t."))


# --- incidenten -------------------------------------------------------------------------------------------------


def reken_incident(doc) -> None:
	if doc.project and not doc.bedrijf:
		doc.bedrijf = frappe.db.get_value("Project", doc.project, "company")
	_vereis_bij(doc.bedrijf)
	doc.gemeld_door = doc.gemeld_door or frappe.session.user
	if doc.soort != "Ongeval met verzuim":
		doc.verzuim_dagen = 0
	if doc.status == "Afgehandeld" and any(not m.gereed for m in doc.get("maatregelen") or []):
		frappe.throw(_("Er staan nog maatregelen open; rond die af of haal ze weg voordat je het incident afhandelt."))
	if doc.soort == "Ongeval met verzuim" and doc.ernst == "Hoog" and not doc.arbeidsinspectie:
		frappe.msgprint(
			_("Een ongeval met ziekenhuisopname, blijvend letsel of dodelijke afloop meld je direct bij de Nederlandse Arbeidsinspectie."),
			indicator="orange",
			alert=True,
		)


# --- taken ------------------------------------------------------------------------------------------------------

# Per doctype: de tabel met wat er moet gebeuren, het veld met de tekst, en welke regels een taak worden.
_TAKEN = {
	"Werkplekinspectie": ("punten", lambda r: f"{r.onderwerp}: {r.opmerking or ''}", lambda r: r.oordeel == "Niet in orde", lambda r: False),
	"Incident": ("maatregelen", lambda r: r.omschrijving, lambda r: True, lambda r: bool(r.gereed)),
}


@frappe.whitelist(methods=["POST"])
def maak_taken(doctype: str, naam: str) -> dict:
	"""Wat niet in orde is (inspectie) of wat er moet gebeuren (incident) wordt een taak in het project."""
	if doctype not in _TAKEN:
		frappe.throw(_("Hier horen geen taken bij"))
	tabel, tekst, doet_mee, klaar = _TAKEN[doctype]
	doc = frappe.get_doc(doctype, naam)
	doc.check_permission("write")
	if not doc.project:
		frappe.throw(_("Kies eerst het project"))
	frappe.has_permission("Task", "create", throw=True)
	gemaakt, eind = 0, frappe.db.get_value("Project", doc.project, "expected_end_date")
	for regel in doc.get(tabel):
		if not doet_mee(regel) or (regel.taak and frappe.db.exists("Task", regel.taak)):
			continue
		taak = frappe.get_doc(
			{
				"doctype": "Task",
				"subject": _kort(tekst(regel)),
				"project": doc.project,
				# ERPNext weigert een taak die na het project eindigt; de termijn staat dan alleen bij de regel.
				"exp_end_date": regel.uiterlijk if not (eind and regel.uiterlijk and getdate(regel.uiterlijk) > getdate(eind)) else None,
				"description": _("Uit {0} {1}: {2}").format(_(doctype), doc.name, tekst(regel)),
				"status": "Completed" if klaar(regel) else "Open",
			}
		).insert()
		if regel.wie:
			from frappe.desk.form.assign_to import add as wijs_toe

			wijs_toe({"doctype": "Task", "name": taak.name, "assign_to": [regel.wie], "notify": 0})
		regel.taak = taak.name
		gemaakt += 1
	if gemaakt:
		doc.save()
	return {"gemaakt": gemaakt}


def taak_bijgewerkt(doc, method=None) -> None:
	"""Een taak die klaar is, zet de maatregel van het incident op gereed."""
	if doc.status != "Completed":
		return
	for regel in frappe.get_all("Incident Maatregel", filters={"taak": doc.name, "gereed": 0}, pluck="name"):
		frappe.db.set_value("Incident Maatregel", regel, "gereed", 1, update_modified=False)


# --- het project en de planner ----------------------------------------------------------------------------------


def project_dashboard(data: dict) -> dict:
	"""Inspecties en incidenten bij de verbindingen van een project."""
	data = frappe._dict(data or {})
	data.setdefault("transactions", [])
	data["transactions"].append({"label": _("Kwaliteit en veiligheid"), "items": ["Werkplekinspectie", "Incident", "Toolbox", "Afvalafvoer", "VG Plan", "Taakrisicoanalyse"]})
	return data


def dagelijks() -> None:
	if aan():
		certificaten_bijwerken()
