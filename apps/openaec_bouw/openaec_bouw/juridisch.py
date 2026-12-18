"""Juridische zaken: geschillen en procedures van het bedrijf, met de zittingen in de agenda.

Een **Juridische Zaak** is een geschil met een klant, leverancier, medewerker of overheid: wie eiser is, voor welk forum
(Raad van Arbitrage voor de Bouw, kantonrechter, rechtbank …), het zaaknummer, de advocaat, wat er gevorderd wordt, de
kans en de voorziening in de jaarrekening. De **zittingen** staan in de zaak; een geplande zitting komt in de agenda
(Event) en de behandelaar krijgt zeven dagen en één dag ervoor een melding. De kosten zijn de inkoopfacturen die naar
de zaak verwijzen (`xyz_juridische_zaak`).
"""

import frappe
from frappe import _
from frappe.utils import add_days, add_to_date, flt, get_datetime, getdate, now_datetime, today

AFGEROND = ("Geschikt", "Afgehandeld")
HERINNER_DAGEN = (7, 1)

VELDEN = {
	"Purchase Invoice": [
		{"fieldname": "xyz_juridische_zaak", "fieldtype": "Link", "options": "Juridische Zaak", "label": "Juridische zaak", "insert_after": "project",
		 "description": "Advocaat-, deurwaarders- of griffiekosten van deze zaak."},
	],
}


def na_migratie() -> None:
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(VELDEN, update=True)


def reken(doc) -> None:
	"""Juridische Zaak (validate): naam van de wederpartij, kosten en de volgende zitting."""
	if doc.wederpartij_soort and doc.wederpartij and not doc.wederpartij_naam:
		veld = {"Customer": "customer_name", "Supplier": "supplier_name", "Employee": "employee_name"}.get(doc.wederpartij_soort)
		doc.wederpartij_naam = frappe.db.get_value(doc.wederpartij_soort, doc.wederpartij, veld) if veld else doc.wederpartij
	if doc.advocaat and not doc.advocaat_naam:
		doc.advocaat_naam = frappe.db.get_value("Supplier", doc.advocaat, "supplier_name")
	doc.kosten = flt(doc.kosten)
	if not doc.is_new() and frappe.db.has_column("Purchase Invoice", "xyz_juridische_zaak"):
		rij = frappe.get_all("Purchase Invoice", filters={"xyz_juridische_zaak": doc.name, "docstatus": ("<", 2)}, fields=[{"SUM": "base_net_total", "as": "totaal"}])
		doc.kosten = flt(rij[0].totaal) if rij else 0
	if flt(doc.voorziening) < 0 or flt(doc.vordering) < 0:
		frappe.throw(_("Een vordering of voorziening is niet negatief"))
	nu = now_datetime()
	if doc.status in AFGEROND:
		for z in doc.zittingen:
			if z.status == "Gepland" and get_datetime(z.datum) >= nu:
				z.status = "Vervallen"
	gepland = sorted(get_datetime(z.datum) for z in doc.zittingen if z.status == "Gepland" and get_datetime(z.datum) >= nu)
	doc.volgende_zitting = gepland[0] if gepland else None


def _onderwerp(doc, zitting) -> str:
	return _("Zitting {0}: {1}").format(_(zitting.soort).lower(), doc.titel)


def agenda(doc) -> None:
	"""Juridische Zaak (on_update): elke geplande zitting als agenda-item; een vervallen of uitgestelde gaat eruit."""
	for z in doc.zittingen:
		if z.status == "Gepland":
			event = frappe.get_doc("Event", z.agenda_item) if z.agenda_item and frappe.db.exists("Event", z.agenda_item) else frappe.new_doc("Event")
			event.update(
				{
					"subject": _onderwerp(doc, z),
					"starts_on": z.datum,
					"ends_on": add_to_date(z.datum, hours=2),
					"event_category": "Meeting",
					"event_type": "Public",
					"description": "<br>".join(filter(None, [z.locatie, doc.instantie, doc.zaaknummer and _("Zaaknummer {0}").format(doc.zaaknummer), z.toelichting])),
				}
			)
			if not event.get("event_participants"):
				event.append("event_participants", {"reference_doctype": doc.doctype, "reference_docname": doc.name})
			event.save(ignore_permissions=True)
			if z.agenda_item != event.name:
				z.db_set("agenda_item", event.name, update_modified=False)
		elif z.agenda_item and frappe.db.exists("Event", z.agenda_item):
			frappe.delete_doc("Event", z.agenda_item, ignore_permissions=True, force=True)
			z.db_set("agenda_item", None, update_modified=False)


def _ontvangers(zaak) -> list[str]:
	"""De behandelaar en het hoofd juridische zaken van het bedrijf of de holding."""
	uit = []
	if zaak.behandelaar:
		uit.append(frappe.db.get_value("Employee", zaak.behandelaar, "user_id"))
	if frappe.db.has_column("Department", "xyz_hoofd"):
		bedrijven = [zaak.bedrijf, frappe.db.get_value("Company", zaak.bedrijf, "parent_company")]
		for hoofd in frappe.get_all("Department", filters={"company": ("in", [b for b in bedrijven if b]), "xyz_soort": "Juridische zaken", "disabled": 0}, pluck="xyz_hoofd"):
			if hoofd:
				uit.append(frappe.db.get_value("Employee", hoofd, "user_id"))
	return sorted({u for u in uit if u and frappe.db.get_value("User", u, "enabled")})


def dagelijks() -> int:
	"""Een melding zeven dagen en één dag voor elke geplande zitting."""
	if not frappe.db.exists("DocType", "Juridische Zaak"):
		return 0
	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

	verstuurd = 0
	for dagen in HERINNER_DAGEN:
		dag = add_days(today(), dagen)
		for z in frappe.get_all("Zitting", filters={"parenttype": "Juridische Zaak", "status": "Gepland", "datum": ("between", (f"{dag} 00:00:00", f"{dag} 23:59:59"))}, fields=["parent", "soort", "datum", "locatie"]):
			zaak = frappe.get_doc("Juridische Zaak", z.parent)
			if zaak.status in AFGEROND:
				continue
			ontvangers = _ontvangers(zaak)
			if ontvangers:
				enqueue_create_notification(
					ontvangers,
					{
						"type": "Alert",
						"document_type": "Juridische Zaak",
						"document_name": zaak.name,
						"subject": _("Over {0} dagen: {1} op {2} ({3})").format(dagen, _onderwerp(zaak, z), frappe.utils.format_datetime(z.datum, "dd-MM-yyyy HH:mm"), z.locatie or zaak.instantie or ""),
					},
				)
				verstuurd += 1
	return verstuurd


@frappe.whitelist()
def overzicht(bedrijf: str | None = None) -> dict:
	"""Lopende zaken met de volgende zitting, gevorderde bedragen en voorzieningen (voor het dashboard)."""
	frappe.has_permission("Juridische Zaak", "read", throw=True)
	filters = {"status": ("not in", AFGEROND)}
	if bedrijf:
		filters["bedrijf"] = bedrijf
	zaken = frappe.get_all(
		"Juridische Zaak", filters=filters, fields=["name", "titel", "bedrijf", "soort", "rol", "forum", "status", "wederpartij_naam", "vordering", "voorziening", "kosten", "volgende_zitting"], order_by="modified desc"
	)
	zaken.sort(key=lambda z: (z.volgende_zitting is None, z.volgende_zitting or 0))
	return {"zaken": zaken, "vordering": sum(flt(z.vordering) for z in zaken), "voorziening": sum(flt(z.voorziening) for z in zaken), "eerstvolgende": next((z for z in zaken if z.volgende_zitting and getdate(z.volgende_zitting) >= getdate(today())), None)}
