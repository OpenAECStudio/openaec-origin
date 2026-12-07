import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.tests import IntegrationTestCase

from openaec_bouw import bedrijfsinstellingen, laag


def _veld(doctype: str, naam: str, soort: str = "Data") -> None:
	create_custom_fields({doctype: [{"fieldname": naam, "label": naam, "fieldtype": soort}]})


class TestLaag(IntegrationTestCase):
	def tearDown(self):
		for doctype, naam in (("ToDo", "proef_oud"), ("ToDo", "xyz_proef_nieuw"), ("ToDo", "proef_ref"), ("Company", "custom_trade_name")):
			laag.weg(doctype, naam)

	def test_alles_met_voorvoegsel(self):
		self.assertEqual(laag.zonder_voorvoegsel(), [])

	def test_json_gelijk_aan_de_code(self):
		with open(laag.JSON, encoding="utf-8") as f:
			self.assertEqual(f.read(), laag.als_json(), "Draai laag.schrijf_json() na een wijziging van de velden")

	def test_op_de_omgeving_geen_oude_velden(self):
		oud = [(dt, o) for dt, o, _n in laag.HERNOEMD] + [(dt, o) for dt, o, _s in laag.NAAR_STANDAARD]
		over = [f"{dt}.{o}" for dt, o in oud if frappe.db.exists("Custom Field", {"dt": dt, "fieldname": o})]
		self.assertEqual(over, [])
		self.assertFalse(frappe.db.exists("Custom Field", {"dt": "Location", "fieldname": "soort_locatie"}))
		self.assertTrue(frappe.db.exists("Custom Field", {"dt": "Location", "fieldname": "xyz_soort_locatie"}))

	def test_hernoemen_houdt_de_gegevens(self):
		_veld("ToDo", "proef_oud")
		todo = frappe.get_doc({"doctype": "ToDo", "description": "Proef laag", "proef_oud": "bewaard"}).insert()
		self.assertTrue(laag.hernoem("ToDo", "proef_oud", "xyz_proef_nieuw"))
		self.assertEqual(frappe.db.get_value("ToDo", todo.name, "xyz_proef_nieuw"), "bewaard")
		self.assertFalse(frappe.db.has_column("ToDo", "proef_oud"))
		self.assertTrue(frappe.db.exists("Custom Field", "ToDo-xyz_proef_nieuw"))
		self.assertFalse(laag.hernoem("ToDo", "proef_oud", "xyz_proef_nieuw"), "Tweede keer: niets meer te doen")

	def test_naar_het_standaardveld_overschrijft_niets(self):
		_veld("ToDo", "proef_ref")
		leeg = frappe.get_doc({"doctype": "ToDo", "description": "Proef leeg", "proef_ref": "PO-1"}).insert()
		vol = frappe.get_doc({"doctype": "ToDo", "description": "Proef vol", "proef_ref": "PO-2", "assigned_by_full_name": "AL"}).insert()
		self.assertTrue(laag.naar_standaard("ToDo", "proef_ref", "assigned_by_full_name"))
		self.assertEqual(frappe.db.get_value("ToDo", leeg.name, "assigned_by_full_name"), "PO-1")
		self.assertEqual(frappe.db.get_value("ToDo", vol.name, "assigned_by_full_name"), "AL")
		self.assertFalse(frappe.db.has_column("ToDo", "proef_ref"))

	def test_handtekening_naar_bedrijfsinstellingen(self):
		bedrijf = frappe.get_all("Company", pluck="name", limit=1)[0]
		_veld("Company", "custom_trade_name")
		frappe.db.set_value("Company", bedrijf, "custom_trade_name", "Proef Handelsnaam")
		frappe.db.set_value("Bedrijfsinstellingen", bedrijf, "handelsnaam", None)
		laag.naar_bedrijfsinstellingen()
		self.assertEqual(bedrijfsinstellingen.voor(bedrijf).handelsnaam, "Proef Handelsnaam")
		self.assertFalse(frappe.db.has_column("Company", "custom_trade_name"))
