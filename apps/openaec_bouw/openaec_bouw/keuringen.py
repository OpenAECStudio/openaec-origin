"""Keuringen en inspecties: wat aan een installatie of element gekeurd is, en wanneer het weer moet.

- **Keuringsoort**: wat er gekeurd wordt en om de hoeveel maanden (`SOORTEN` zet de gangbare soorten: stookinstallatie,
  elektra, brandmeldinstallatie, blusmiddelen, noodverlichting, lift, legionella). Een soort met `conditiemeting` is
  een inspectie volgens NEN 2767: daar hoort een conditiescore bij.
- **Keuring**: één keuring van één element, met de uitslag, het rapport en de datum tot wanneer hij geldt. Die datum
  volgt uit de soort. Een nieuwere keuring van dezelfde soort vervangt de vorige.
- **Het element** draagt de stand: de slechtste van de laatste keuring per soort, en de datum waarop de eerstvolgende
  uiterlijk moet. De laatste conditiescore komt op het element te staan.
- **Meldingen** (`dagelijks`): 60, 30 en 7 dagen voor een keuring verloopt en op de dag zelf, aan wie het onderhoud
  beheert.

Een sticker op de installatie (`codes.py`) opent het element, met zijn keuringen onder de verbindingen.
"""

import frappe
from frappe import _
from frappe.utils import add_days, add_months, cint, date_diff, getdate, today

# (naam, om de zoveel maanden, norm of regeling, conditiemeting, omschrijving)
SOORTEN = (
	("Stookinstallatie", 24, "SCIOS Scope 1 en 2", 0, "Periodieke inspectie van de verwarmingsketel of stookinstallatie."),
	("Elektrische installatie", 60, "NEN 3140, SCIOS Scope 8", 0, "Inspectie van de elektrische installatie op brand- en aanrakingsgevaar."),
	("Zonnestroominstallatie", 60, "SCIOS Scope 12", 0, "Inspectie van de zonnepanelen met omvormer en bekabeling."),
	("Brandmeldinstallatie", 12, "NEN 2654-1", 0, "Jaarlijks onderhoud en beheer van de brandmeldinstallatie."),
	("Ontruimingsalarm", 12, "NEN 2654-2", 0, "Jaarlijks onderhoud van de ontruimingsalarminstallatie."),
	("Blusmiddelen", 12, "NEN 2559, NEN-EN 671-3", 0, "Jaarlijkse controle van brandblussers en brandslanghaspels."),
	("Noodverlichting", 12, "NEN-EN 50172", 0, "Jaarlijkse controle van de nood- en vluchtwegverlichting."),
	("Lift", 12, "Warenwetbesluit liften", 0, "Periodieke keuring van de lift door een aangewezen instelling."),
	("Legionellabeheer", 12, "Drinkwaterbesluit", 0, "Controle van de drinkwaterinstallatie volgens het beheersplan."),
	("Koelinstallatie en warmtepomp", 12, "F-gassenverordening", 0, "Lekcontrole van installaties met gefluoreerde koudemiddelen."),
	("Valbeveiliging", 12, "NEN-EN 795", 0, "Keuring van ankerpunten en leeflijnen op het dak."),
	("Drukvat", 48, "Warenwetbesluit drukapparatuur", 0, "Herkeuring van drukvaten en expansievaten boven de grens."),
	("Conditiemeting", 36, "NEN 2767", 1, "Inspectie van de staat van het element, met een conditiescore van 1 tot 6."),
)
BINNENKORT = 60
MELDEN = (60, 30, 7, 0)
# Van slecht naar goed: de stand van het element is de slechtste van zijn keuringen.
_ERG = ("Afgekeurd", "Verlopen", "Verloopt binnenkort", "Geldig")


def na_migratie() -> None:
	"""De gangbare soorten, op een omgeving die er nog geen heeft. Wie er een weghaalt, krijgt hem niet terug."""
	if not frappe.db.table_exists("Keuringsoort") or frappe.db.count("Keuringsoort"):
		return
	for naam, maanden, norm, meting, omschrijving in SOORTEN:
		frappe.get_doc(
			{"doctype": "Keuringsoort", "soortnaam": naam, "interval_maanden": maanden, "norm": norm, "conditiemeting": meting, "omschrijving": omschrijving}
		).insert(ignore_permissions=True)


def status(uitslag: str | None, geldig_tot, op=None) -> str:
	if uitslag == "Afgekeurd":
		return "Afgekeurd"
	if not geldig_tot:
		return "Geldig"
	over = date_diff(geldig_tot, op or today())
	return "Verlopen" if over < 0 else "Verloopt binnenkort" if over <= BINNENKORT else "Geldig"


def reken(doc) -> None:
	"""De einddatum uit de datum en de soort, als hij niet is ingevuld; daarna de status."""
	soort = frappe.db.get_value("Keuringsoort", doc.soort, ["interval_maanden", "conditiemeting"], as_dict=True) or frappe._dict()
	if not doc.geldig_tot and doc.datum and cint(soort.interval_maanden):
		doc.geldig_tot = add_days(add_months(doc.datum, cint(soort.interval_maanden)), -1)
	if doc.geldig_tot and getdate(doc.geldig_tot) < getdate(doc.datum):
		frappe.throw(_("Geldig tot ligt voor de keuring"))
	if cint(soort.conditiemeting) and not doc.conditie:
		frappe.throw(_("Bij een conditiemeting hoort een conditiescore"))
	if doc.uitslag == "Afgekeurd" and not (doc.herstel or doc.bevindingen):
		frappe.throw(_("Schrijf bij een afgekeurde installatie op wat er mis is of wat er hersteld moet worden"))
	doc.status = status(doc.uitslag, doc.geldig_tot)


def _laatste(element: str, zonder: str | None = None) -> list[dict]:
	"""De laatste keuring per soort van dit element."""
	uit = {}
	for k in frappe.get_all(
		"Keuring",
		filters={"element": element, "name": ("!=", zonder or "")},
		fields=["name", "soort", "datum", "uitslag", "geldig_tot", "conditie", "status"],
		order_by="datum desc, creation desc",
	):
		uit.setdefault(k.soort, k)
	return list(uit.values())


def werk_element_bij(element: str | None, zonder: str | None = None, op=None) -> None:
	"""Na een keuring: oudere keuringen van dezelfde soort zijn vervangen, en het element krijgt zijn stand, de datum
	van de eerstvolgende keuring en de laatste conditiescore."""
	if not element or not frappe.db.exists("Gebouwelement", element):
		return
	laatste = _laatste(element, zonder)
	namen = [k.name for k in laatste]
	for oud in frappe.get_all("Keuring", filters={"element": element, "name": ("not in", [*namen, zonder or ""]), "status": ("!=", "Vervangen")}, pluck="name"):
		frappe.db.set_value("Keuring", oud, "status", "Vervangen", update_modified=False)
	standen = []
	for k in laatste:
		stand = status(k.uitslag, k.geldig_tot, op)
		standen.append(stand)
		if stand != k.status:
			frappe.db.set_value("Keuring", k.name, "status", stand, update_modified=False)
	waarden = {
		"keuring_status": min(standen, key=_ERG.index) if standen else None,
		"keuring_tot": min((getdate(k.geldig_tot) for k in laatste if k.geldig_tot), default=None),
	}
	meting = next((k for k in sorted(laatste, key=lambda k: getdate(k.datum), reverse=True) if k.conditie), None)
	if meting:
		waarden.update({"conditie": meting.conditie, "conditie_datum": meting.datum})
	frappe.db.set_value("Gebouwelement", element, waarden, update_modified=False)


@frappe.whitelist()
def bij_element(element: str) -> list[dict]:
	"""De laatste keuring per soort, voor het formulier van het element."""
	frappe.has_permission("Gebouwelement", "read", doc=element, throw=True)
	return sorted(
		({"keuring": k.name, "soort": k.soort, "datum": str(k.datum), "uitslag": k.uitslag, "geldig_tot": str(k.geldig_tot) if k.geldig_tot else None, "status": status(k.uitslag, k.geldig_tot)} for k in _laatste(element)),
		key=lambda r: _ERG.index(r["status"]),
	)


@frappe.whitelist()
def binnenkort(dagen: int = 60) -> list[dict]:
	"""Wat binnen `dagen` verloopt, verlopen is of afgekeurd, over alles wat de gebruiker mag zien."""
	frappe.has_permission("Keuring", "read", throw=True)
	tot = add_days(today(), cint(dagen))
	rijen = frappe.get_list(
		"Keuring",
		filters={"status": ("in", ("Verloopt binnenkort", "Verlopen", "Afgekeurd"))},
		fields=["name", "element", "element_naam", "soort", "locatie", "bedrijf", "geldig_tot", "status"],
		order_by="geldig_tot",
		limit_page_length=0,
	)
	return [r for r in rijen if r.status == "Afgekeurd" or not r.geldig_tot or getdate(r.geldig_tot) <= getdate(tot)]


def _beheerders() -> list[str]:
	return frappe.get_all("Has Role", filters={"role": "Maintenance Manager", "parenttype": "User", "parent": ("not in", frappe.STANDARD_USERS)}, pluck="parent", distinct=True)


def bijwerken(op=None) -> dict:
	"""Elke dag: de stand van elk element met keuringen, en de meldingen van vandaag (of van de dag `op`)."""
	vandaag, gemeld = getdate(op or today()), 0
	elementen = frappe.get_all("Keuring", filters={"status": ("!=", "Vervangen")}, pluck="element", distinct=True)
	for element in elementen:
		werk_element_bij(element, op=vandaag)
	for k in frappe.get_all("Keuring", filters={"status": ("in", ("Geldig", "Verloopt binnenkort")), "geldig_tot": ("is", "set")}, fields=["name", "element_naam", "soort", "geldig_tot"]):
		over = date_diff(k.geldig_tot, vandaag)
		if over not in MELDEN:
			continue
		tekst = (
			_("Keuring {0} van {1} verloopt vandaag").format(k.soort, k.element_naam)
			if over == 0
			else _("Keuring {0} van {1} verloopt over {2} dagen").format(k.soort, k.element_naam, over)
		)
		for gebruiker in _beheerders():
			frappe.get_doc({"doctype": "Notification Log", "for_user": gebruiker, "type": "Alert", "document_type": "Keuring", "document_name": k.name, "subject": tekst}).insert(
				ignore_permissions=True
			)
			gemeld += 1
	return {"elementen": len(elementen), "gemeld": gemeld}


def dagelijks() -> None:
	bijwerken()
