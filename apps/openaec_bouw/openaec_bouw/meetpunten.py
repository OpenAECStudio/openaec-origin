"""Meetpunten: meetwaarden bij een ruimte, een installatie of een project, met bewaking.

Een `Meetpunt` is één ding dat gemeten wordt (de temperatuur in een ruimte, de druk van een cv-installatie, trillingen
bij de buren van een bouwplaats); een `Meetwaarde` is één meting. De waarden komen van buiten: een sensor, een
gebouwbeheersysteem of een script stuurt ze in met de sleutel van het meetpunt.

    POST /api/method/openaec_bouw.meetpunten.meet
    {"sleutel": "…", "waarde": 21.4}                    één waarde, van nu
    {"sleutel": "…", "waarde": 21.4, "tijd": "2026-12-17 08:00:00"}
    POST /api/method/openaec_bouw.meetpunten.meet_reeks
    {"sleutel": "…", "waarden": [["2026-12-17 08:00:00", 21.4], ["2026-12-17 08:15:00", 21.6]]}

Wie de sleutel heeft, kan alleen dat ene meetpunt vullen en niets lezen. Er hoort geen account bij.

- **Bewaken**: een onder- en een bovengrens, en hoe lang het stil mag zijn. Komt de waarde buiten de grenzen, dan
  krijgt de verantwoordelijke een melding; als dat zo is ingesteld, komt er een storing (werkbon) voor de klant van de
  installatie of de plek. Dat gebeurt één keer, bij de overgang; pas na een waarde binnen de grenzen kan het opnieuw.
- **Bewaren**: waarden ouder dan het aantal dagen van het meetpunt worden elke nacht opgeruimd.
- `reeks` geeft de waarden voor de grafiek op het meetpunt, teruggebracht tot hoogstens een paar honderd punten.
"""

import json

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import add_days, add_to_date, cint, flt, get_datetime, now_datetime

MAX_REEKS = 2000
PUNTEN = 400
ALARM = ("Te laag", "Te hoog")


def reken(doc) -> None:
	if not doc.sleutel:
		doc.sleutel = frappe.generate_hash(length=32)
	if doc.bewaak_onder and doc.bewaak_boven and flt(doc.ondergrens) >= flt(doc.bovengrens):
		frappe.throw(_("De ondergrens moet onder de bovengrens liggen."))
	if doc.element and not doc.locatie:
		doc.locatie = frappe.db.get_value("Gebouwelement", doc.element, "locatie")
	if not doc.actief:
		return
	if doc.laatste_op and doc.status != "Stil":
		doc.status = _status(doc, doc.laatste_waarde)


def bij_verwijderen(doc) -> None:
	frappe.db.delete("Meetwaarde", {"meetpunt": doc.name})


def _status(mp, waarde) -> str:
	if mp.bewaak_onder and flt(waarde) < flt(mp.ondergrens):
		return "Te laag"
	if mp.bewaak_boven and flt(waarde) > flt(mp.bovengrens):
		return "Te hoog"
	return "In orde"


# --- waarden in -------------------------------------------------------------------------------------------------


def _meetpunt(sleutel: str):
	naam = frappe.db.get_value("Meetpunt", {"sleutel": sleutel, "actief": 1}, "name") if sleutel and len(sleutel) >= 16 else None
	if not naam:
		frappe.throw(_("Onbekende sleutel."), frappe.PermissionError)
	return frappe.get_doc("Meetpunt", naam)


def verwerk(mp, waarden: list[tuple]) -> int:
	"""Bewaar `[(tijd, waarde)]` bij het meetpunt en werk de stand bij. Geeft het aantal bewaarde waarden."""
	nu = now_datetime()
	schoon = []
	for tijd, waarde in waarden:
		try:
			tijd, waarde = (get_datetime(tijd) if tijd else nu), float(waarde)
		except (TypeError, ValueError):
			continue
		# Een klok die voorloopt is nog te begrijpen; een waarde van volgende week is een fout van de bron.
		if waarde == waarde and tijd <= add_to_date(nu, hours=1):
			schoon.append((tijd, waarde))
	if not schoon:
		return 0
	schoon.sort()
	frappe.db.bulk_insert(
		"Meetwaarde",
		["name", "creation", "modified", "owner", "modified_by", "docstatus", "meetpunt", "tijd", "waarde"],
		[(frappe.generate_hash(length=12), nu, nu, "Administrator", "Administrator", 0, mp.name, tijd, waarde) for tijd, waarde in schoon],
	)
	tijd, waarde = schoon[-1]
	if mp.laatste_op and get_datetime(mp.laatste_op) > tijd:
		return len(schoon)  # oude waarden nageleverd: de stand blijft die van de nieuwste
	oud, nieuw = mp.status, _status(mp, waarde)
	mp.db_set({"laatste_waarde": waarde, "laatste_op": tijd, "status": nieuw}, update_modified=False)
	if nieuw in ALARM and oud not in ALARM:
		_alarm(mp, nieuw, waarde)
	return len(schoon)


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=600, seconds=60)
def meet(sleutel: str, waarde: float | str, tijd: str | None = None) -> dict:
	"""Eén meetwaarde van een sensor of een gebouwbeheersysteem."""
	return {"bewaard": verwerk(_meetpunt(sleutel), [(tijd, waarde)])}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=60, seconds=60)
def meet_reeks(sleutel: str, waarden: str | list) -> dict:
	"""Een reeks meetwaarden in één keer: `[[tijd, waarde], …]`, hoogstens 2000."""
	if isinstance(waarden, str):
		try:
			waarden = json.loads(waarden)
		except ValueError:
			waarden = None
	if not isinstance(waarden, list) or len(waarden) > MAX_REEKS:
		frappe.throw(_("Stuur een lijst van hoogstens {0} waarden.").format(MAX_REEKS))
	return {"bewaard": verwerk(_meetpunt(sleutel), [(w[0], w[1]) for w in waarden if isinstance(w, (list, tuple)) and len(w) == 2])}


# --- bewaken ----------------------------------------------------------------------------------------------------


def _klant(mp) -> str | None:
	klant = frappe.db.get_value("Gebouwelement", mp.element, "klant") if mp.element else None
	if not klant and mp.locatie and frappe.db.has_column("Location", "xyz_klant"):
		klant = frappe.db.get_value("Location", mp.locatie, "xyz_klant")
	return klant


def _meld(mp, tekst: str) -> None:
	if mp.verantwoordelijke:
		frappe.get_doc({"doctype": "Notification Log", "for_user": mp.verantwoordelijke, "type": "Alert", "document_type": "Meetpunt", "document_name": mp.name, "subject": tekst}).insert(ignore_permissions=True)


def _alarm(mp, status: str, waarde: float) -> None:
	grens = mp.ondergrens if status == "Te laag" else mp.bovengrens
	tekst = _("{0}: {1} {2} is {3} (grens {4})").format(mp.naam, frappe.utils.fmt_money(waarde, precision=1), mp.eenheid or "", _(status).lower(), frappe.utils.fmt_money(grens, precision=1))
	_meld(mp, tekst)
	klant = _klant(mp) if mp.bij_alarm == "Storing aanmaken" else None
	if not klant:
		return
	try:
		bon = frappe.get_doc({"doctype": "Werkbon", "soort": "Storing", "klant": klant, "bedrijf": mp.bedrijf, "locatie": mp.locatie, "element": mp.element, "melding": tekst, "gemeld_op": frappe.utils.today()})
		bon.insert(ignore_permissions=True)
		mp.add_comment("Comment", _("Storing {0} aangemaakt.").format(bon.name))
	except Exception:
		frappe.clear_messages()
		frappe.log_error(title=f"Meetpunt {mp.name}: de storing is niet aangemaakt")


def dagelijks() -> None:
	"""Zet stil wat te lang niets stuurde, en ruim oude waarden op."""
	nu = now_datetime()
	for mp in frappe.get_all("Meetpunt", filters={"actief": 1, "stil_na_uren": (">", 0), "status": ("not in", ("Stil", "Geen waarde"))}, fields=["name", "laatste_op", "stil_na_uren"]):
		if mp.laatste_op and get_datetime(mp.laatste_op) < add_to_date(nu, hours=-cint(mp.stil_na_uren)):
			doc = frappe.get_doc("Meetpunt", mp.name)
			doc.db_set("status", "Stil", update_modified=False)
			_meld(doc, _("{0} stuurt al {1} uur geen waarden meer.").format(doc.naam, cint(mp.stil_na_uren)))
	for mp in frappe.get_all("Meetpunt", filters={"bewaar_dagen": (">", 0)}, fields=["name", "bewaar_dagen"]):
		frappe.db.delete("Meetwaarde", {"meetpunt": mp.name, "tijd": ("<", add_days(nu, -cint(mp.bewaar_dagen)))})


# --- lezen ------------------------------------------------------------------------------------------------------


@frappe.whitelist()
def reeks(meetpunt: str, dagen: int | str = 7) -> dict:
	"""De waarden van de laatste `dagen` voor de grafiek, teruggebracht tot hoogstens een paar honderd punten."""
	frappe.has_permission("Meetpunt", "read", doc=meetpunt, throw=True)
	dagen = max(1, min(cint(dagen) or 7, 400))
	rijen = frappe.get_all("Meetwaarde", filters={"meetpunt": meetpunt, "tijd": (">=", add_days(now_datetime(), -dagen))}, fields=["tijd", "waarde"], order_by="tijd asc", limit=200_000)
	stap = max(1, -(-len(rijen) // PUNTEN))
	punten = []
	for i in range(0, len(rijen), stap):
		stuk = rijen[i : i + stap]
		punten.append({"tijd": stuk[len(stuk) // 2].tijd, "waarde": flt(sum(r.waarde for r in stuk) / len(stuk), 3), "min": min(r.waarde for r in stuk), "max": max(r.waarde for r in stuk)})
	waarden = [r.waarde for r in rijen]
	return {"punten": punten, "aantal": len(rijen), "min": min(waarden) if waarden else None, "max": max(waarden) if waarden else None, "gemiddeld": flt(sum(waarden) / len(waarden), 3) if waarden else None}


@frappe.whitelist()
def bij(doctype: str, naam: str) -> list[dict]:
	"""De meetpunten bij een ruimte, een gebouw of een installatie; voor de formulieren daarvan."""
	if doctype not in ("Location", "Gebouwelement", "Project") or not frappe.has_permission("Meetpunt", "read"):
		return []
	veld = {"Location": "locatie", "Gebouwelement": "element", "Project": "project"}[doctype]
	return frappe.get_all("Meetpunt", filters={veld: naam, "actief": 1}, fields=["name", "naam", "grootheid", "eenheid", "status", "laatste_waarde", "laatste_op"], order_by="naam", limit=100)
