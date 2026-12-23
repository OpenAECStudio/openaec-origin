"""De doctypes van Y gaan op in het model (0.12): eigen namen zonder voorvoegsel, in de module van Origin.

Draait vóór het synchroniseren van de doctypes, zodat de tabel van het oude doctype de tabel van het nieuwe wordt: er
wordt geen rij gekopieerd. `rename_doc` hernoemt de tabel en zet alle verwijzingen om (koppelvelden, kindtabellen,
de tijdlijn, versies). Per doctype telt de patch de rijen voor en na; klopt dat niet, dan stopt de migratie.

Op een site zonder Y doet hij niets: daar maakt het synchroniseren de doctypes gewoon aan. Wie Origin op een site met Y
installeert (`install-app`), krijgt de patch niet als patch maar na de installatie (`na_installatie`): dan staan de
nieuwe doctypes er al, leeg, en maken ze plaats voor de oude.
"""

import frappe

from openaec_bouw.scherm_y import NAMEN

MODULE = "OpenAEC Bouw"


def _rijen(doctype: str) -> int:
	if frappe.db.get_value("DocType", doctype, "issingle"):
		return frappe.db.count("Singles", {"doctype": doctype})
	return frappe.db.count(doctype)


def _hernoem(oud: str, nieuw: str) -> None:
	"""Een standaard-doctype hernoemen mag in Frappe alleen in een patch of in de ontwikkelmodus. Na een installatie
	(`install-app` op een site met Y) loopt dit niet als patch, dus de vlag staat hier zelf."""
	was = frappe.flags.in_patch
	frappe.flags.in_patch = True
	try:
		frappe.rename_doc("DocType", oud, nieuw, force=True)
	finally:
		frappe.flags.in_patch = was


def execute(namen: dict | None = None):
	for oud, nieuw in (namen or NAMEN).items():
		if not frappe.db.exists("DocType", oud):
			continue
		if oud != nieuw:
			if frappe.db.exists("DocType", nieuw):
				# Een eerdere migratie maakte het nieuwe doctype al leeg aan; het oude heeft de gegevens.
				if _rijen(nieuw):
					frappe.throw(f"{oud} en {nieuw} hebben allebei gegevens; zet ze eerst met de hand samen")
				frappe.delete_doc("DocType", nieuw, force=True, ignore_permissions=True)
				frappe.db.sql_ddl(f"drop table if exists `tab{nieuw}`")
			voor = _rijen(oud)
			_hernoem(oud, nieuw)
			na = _rijen(nieuw)
			if voor != na:
				frappe.throw(f"{oud} → {nieuw}: {voor} rijen voor, {na} na")
		if not frappe.db.get_value("DocType", nieuw, "custom"):
			frappe.db.set_value("DocType", nieuw, "module", MODULE, update_modified=False)
	frappe.db.commit()
