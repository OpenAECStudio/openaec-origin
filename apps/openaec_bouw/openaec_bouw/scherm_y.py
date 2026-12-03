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

ONKOSTENSOORTEN = ("Reiskosten", "Parkeren", "Materiaal", "Verblijf", "Overig")
KM_TARIEF = "0.23"  # euro per kilometer, onbelast (2026); de beheerder past het aan in Instelling `km-tarief`


def na_migratie() -> None:
	"""De stamgegevens die het scherm verwacht. Wat er al staat, blijft zoals de beheerder het zette."""
	for soort in ONKOSTENSOORTEN:
		if not frappe.db.exists("Onkostensoort", soort):
			frappe.get_doc({"doctype": "Onkostensoort", "soort_naam": soort, "actief": 1}).insert(ignore_permissions=True)
	if not frappe.db.exists("Instelling", "km-tarief"):
		frappe.get_doc({"doctype": "Instelling", "setting_key": "km-tarief", "setting_value": KM_TARIEF}).insert(ignore_permissions=True)
