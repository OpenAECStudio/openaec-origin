"""Wat het scherm van Y in het model verwacht. Ontwerp: `docs/y-en-z-in-xyz.md`.

Het scherm van Y (de app `y_next`) heeft sinds 0.12 geen eigen doctypes meer: berichten, onkosten, kilometers,
vergaderverslagen, flexplekken, brainstorm en de instellingen staan hier, zonder het voorvoegsel Y. `NAMEN` is de
vertaling van de oude namen; de patch `y_naar_het_model` zet een bestaande site ermee om (ook na `install-app`), en het scherm gebruikt
dezelfde lijst.
"""

import frappe

NAMEN = {
	"Agenda Koppeling": "Agenda Koppeling",
	"Y Agenda Deellink": "Agenda Deellink",
	"Y App": "Ecosysteemapp",
	"Y App Lid": "Ecosysteemapp Lid",
	"Y Bericht": "Chatbericht",
	"Y Brainstorm Idee": "Brainstorm Idee",
	"Y Brainstorm Label": "Brainstorm Label",
	"Y Brainstorm Punt": "Brainstorm Punt",
	"Y Km Registratie": "Kilometerregistratie",
	"Y Meeting Note": "Vergaderverslag",
	"Y Next Setting": "Instelling",
	"Y Office Save": "Office Opslag",
	"Y Onkosten": "Onkosten",
	"Y Onkostensoort": "Onkostensoort",
	"Y Werkplek": "Flexplek",
	"Y Werkplek Boeking": "Flexplekboeking",
	"Y Werkplek Persoon": "Flexplek Persoon",
}

# De velden die het scherm van Y op standaard-doctypes nodig heeft. Wat ERPNext zelf heeft, gebruikt Y zelf: de
# referentie van de klant op de factuur is `po_no`, het bedrijf van een postvak is
# `company`. De huisstijl van de e-mailhandtekening staat in Bedrijfsinstellingen. Hoe de oude velden van Y hierheen
# gaan, staat in `laag.py`.
VELDEN = {
	"Project": [
		{"fieldname": "xyz_klantreferentie", "label": "Referentie van de klant", "fieldtype": "Data", "insert_after": "customer"},
		{"fieldname": "xyz_projectleider", "label": "Projectleider", "fieldtype": "Link", "options": "Employee", "insert_after": "company", "ignore_user_permissions": 1, "in_list_view": 1},
		{"fieldname": "xyz_projectleider_bedrijf", "label": "Bedrijf van de projectleider", "fieldtype": "Link", "options": "Company", "insert_after": "xyz_projectleider"},
		{"fieldname": "xyz_adres", "label": "Adres", "fieldtype": "Link", "options": "Address", "insert_after": "column_break_14"},
	],
	"Task": [
		{"fieldname": "xyz_facturering", "label": "Facturering", "fieldtype": "Select", "options": "Fixed Price\nTimesheet based\nMilestone based\nProgress based", "insert_after": "is_template"},
		{"fieldname": "xyz_projectleider", "label": "Projectleider", "fieldtype": "Link", "options": "Employee", "insert_after": "closing_date", "fetch_from": "project.xyz_projectleider", "ignore_user_permissions": 1},
	],
	"Timesheet Detail": [
		{"fieldname": "xyz_onderwerp", "label": "Onderwerp", "fieldtype": "Data", "insert_after": "task", "fetch_from": "task.subject", "fetch_if_empty": 1, "read_only": 1},
		{"fieldname": "xyz_projectleider", "label": "Projectleider", "fieldtype": "Link", "options": "Employee", "insert_after": "xyz_onderwerp", "fetch_from": "project.xyz_projectleider", "ignore_user_permissions": 1},
		{"fieldname": "xyz_projectleider_bedrijf", "label": "Bedrijf van de projectleider", "fieldtype": "Link", "options": "Company", "insert_after": "xyz_projectleider", "fetch_from": "project.xyz_projectleider_bedrijf"},
		# Al op een (concept)factuur gezet. Geen standaard: ERPNext vult `sales_invoice` pas bij het indienen.
		{"fieldname": "xyz_gefactureerd", "label": "Gefactureerd", "fieldtype": "Check", "default": "0", "insert_after": "is_billable", "read_only": 1, "allow_on_submit": 1},
	],
	"Sales Invoice": [
		{"fieldname": "xyz_betaaldatum", "label": "Betaald op", "fieldtype": "Date", "insert_after": "due_date", "hidden": 1, "allow_on_submit": 1},
	],
	"Quotation": [
		{"fieldname": "xyz_omschrijving", "label": "Omschrijving", "fieldtype": "Data", "insert_after": "customer_section", "allow_on_submit": 1},
	],
	"Sales Order": [
		{"fieldname": "xyz_omschrijving", "label": "Omschrijving", "fieldtype": "Data", "insert_after": "column_break0", "allow_on_submit": 1},
	],
	"Company": [
		{"fieldname": "xyz_inactief", "label": "Inactief", "fieldtype": "Check", "default": "0", "insert_after": "abbr", "in_standard_filter": 1, "description": "Niet meer te kiezen in de lijsten van Y. Wat er al geboekt is, blijft."},
	],
	"Travel Request": [
		{"fieldname": "xyz_van", "label": "Van", "fieldtype": "Date", "insert_after": "details_of_sponsor", "read_only": 1},
		{"fieldname": "xyz_tot", "label": "Tot", "fieldtype": "Date", "insert_after": "xyz_van", "read_only": 1},
		{"fieldname": "xyz_afstand_totaal", "label": "Afstand in totaal", "fieldtype": "Float", "insert_after": "itinerary", "read_only": 1},
	],
	"Travel Itinerary": [
		{"fieldname": "xyz_afstand", "label": "Afstand", "fieldtype": "Float", "insert_after": "advance_amount", "in_list_view": 1},
		{"fieldname": "xyz_soort_reis", "label": "Soort reis", "fieldtype": "Select", "options": "Private\nBusiness", "default": "Business", "insert_after": "xyz_afstand", "in_list_view": 1},
		{"fieldname": "xyz_reiskosten", "label": "Reiskosten", "fieldtype": "Currency", "insert_after": "xyz_soort_reis", "in_list_view": 1},
		{"fieldname": "xyz_soort_rit", "label": "Enkel of retour", "fieldtype": "Select", "options": "One way\nReturn", "default": "Return", "insert_after": "xyz_reiskosten"},
	],
	"Communication": [
		{"fieldname": "xyz_koppeling_doctype", "label": "Koppeling van het concept (soort)", "fieldtype": "Link", "options": "DocType", "insert_after": "reference_owner", "read_only": 1,
			"description": "Een concept of geplande mail van Y bewaart zijn koppeling hier, zodat hij niet in een tijdlijn staat. Bij versturen gaat de koppeling naar Reference."},
		{"fieldname": "xyz_koppeling_naam", "label": "Koppeling van het concept", "fieldtype": "Dynamic Link", "options": "xyz_koppeling_doctype", "insert_after": "xyz_koppeling_doctype", "read_only": 1},
	],
}

ONKOSTENSOORTEN = ("Reiskosten", "Parkeren", "Materiaal", "Verblijf", "Overig")
KM_TARIEF = "0.23"  # euro per kilometer, onbelast (2026); de beheerder past het aan in Instelling `km-tarief`


def na_migratie() -> None:
	"""De velden en de stamgegevens die het scherm verwacht. Wat er al staat, blijft zoals de beheerder het zette."""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({dt: velden for dt, velden in VELDEN.items() if frappe.db.exists("DocType", dt)}, update=True)
	for soort in ONKOSTENSOORTEN:
		if not frappe.db.exists("Onkostensoort", soort):
			frappe.get_doc({"doctype": "Onkostensoort", "soort_naam": soort, "actief": 1}).insert(ignore_permissions=True)
	if not frappe.db.exists("Instelling", "km-tarief"):
		frappe.get_doc({"doctype": "Instelling", "setting_key": "km-tarief", "setting_value": KM_TARIEF}).insert(ignore_permissions=True)


def referentie_van_het_project(doc, method=None):
	"""Een verkoopfactuur bij een project krijgt de referentie van de klant mee in `po_no`, als die nog leeg is."""
	if not doc.po_no and doc.project:
		doc.po_no = frappe.db.get_value("Project", doc.project, "xyz_klantreferentie")
