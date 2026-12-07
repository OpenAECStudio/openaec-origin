import collections

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.tests import IntegrationTestCase

from openaec_bouw import laag, z_naar_model as z


def _veld(doctype: str, naam: str, soort: str = "Data", **meer) -> None:
	create_custom_fields({doctype: [{"fieldname": naam, "label": naam, "fieldtype": soort, **meer}]})


class TestZNaarHetModel(IntegrationTestCase):
	def tearDown(self):
		for doctype, veld in (("Project", "zapp_categorie"), ("Project", "zapp_opleverdatum"), ("Project", "xyz_opleverdatum"), ("Customer", "zapp_kvk"),
			("Customer", "zapp_vervaltijd"), ("Project", "zapp_projectleider")):
			laag.weg(doctype, veld)

	def test_elk_veld_in_de_laag_heeft_het_voorvoegsel_en_een_eigen_naam(self):
		namen = [(dt, v["fieldname"]) for dt, rijen in z.velden().items() for v in rijen]
		self.assertTrue(all(n.startswith("xyz_") for _dt, n in namen))
		self.assertEqual([k for k, c in collections.Counter(namen).items() if c > 1], [])
		anders = {(dt, v["fieldname"]) for dt, rijen in laag.velden().items() for v in rijen} - set(namen)
		self.assertFalse(anders & set(namen))

	def test_een_veld_dat_ergens_anders_heen_gaat_komt_niet_in_de_laag(self):
		self.assertIsNone(z.nieuwe_naam("Project", "zapp_categorie"))  # wordt het projecttype
		self.assertIsNone(z.nieuwe_naam("Customer", "zapp_lead"))  # lead_name
		self.assertIsNone(z.nieuwe_naam("Project", "custom_bouw7_key"))  # klantmodule
		self.assertIsNone(z.nieuwe_naam("Zapp Planitem", "zapp_behoefte"))  # verhuist in 0.15 met het doctype
		self.assertEqual(z.nieuwe_naam("Project", "zapp_opleverdatum"), "xyz_opleverdatum")
		self.assertEqual(z.nieuwe_naam("Quotation", "zapp_filiaal"), "xyz_vestiging")

	def test_hernoemen_houdt_de_waarde(self):
		_veld("Project", "zapp_opleverdatum", "Date")
		project = frappe.get_doc({"doctype": "Project", "project_name": "Proef Z " + frappe.generate_hash(length=5), "zapp_opleverdatum": "2027-03-01"}).insert()
		z.zet_om()
		self.assertEqual(str(frappe.db.get_value("Project", project.name, "xyz_opleverdatum")), "2027-03-01")
		self.assertFalse(frappe.db.has_column("Project", "zapp_opleverdatum"))

	def test_categorie_wordt_het_projecttype(self):
		_veld("Project", "zapp_categorie")
		soort = "Proefsoort " + frappe.generate_hash(length=4)
		project = frappe.get_doc({"doctype": "Project", "project_name": "Proef Z " + frappe.generate_hash(length=5), "zapp_categorie": soort}).insert()
		z.zet_om()
		self.assertEqual(frappe.db.get_value("Project", project.name, "project_type"), soort)
		self.assertFalse(frappe.db.has_column("Project", "zapp_categorie"))

	def test_kvk_en_vervaltijd_van_de_klant(self):
		_veld("Customer", "zapp_kvk")
		_veld("Customer", "zapp_vervaltijd", "Int")
		klant = frappe.get_doc({"doctype": "Customer", "customer_name": "Proefklant Z " + frappe.generate_hash(length=5), "zapp_kvk": "87654321", "zapp_vervaltijd": 21}).insert()
		z.zet_om()
		self.assertEqual(frappe.db.get_value("Customer", klant.name, ["xyz_kvk_nummer", "payment_terms"]), ("87654321", "21 dagen"))
		self.assertFalse(frappe.db.has_column("Customer", "zapp_kvk"))

	def test_projectleider_van_gebruiker_naar_medewerker(self):
		mw = frappe.get_all("Employee", filters={"user_id": ("is", "set")}, fields=["name", "user_id"], limit=1)
		if not mw:
			self.skipTest("geen medewerker met een gebruiker")
		_veld("Project", "zapp_projectleider", "Link", options="User")
		project = frappe.get_doc({"doctype": "Project", "project_name": "Proef Z " + frappe.generate_hash(length=5), "zapp_projectleider": mw[0].user_id}).insert()
		z.zet_om()
		self.assertEqual(frappe.db.get_value("Project", project.name, "xyz_projectleider"), mw[0].name)
