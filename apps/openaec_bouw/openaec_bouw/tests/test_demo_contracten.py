"""Het demonstratiebedrijf, contracten: elke actieve medewerker zonder contract krijgt er een, met de cao van zijn
bedrijf en een contractsoort die bij zijn functie en jaren in dienst past."""

import random
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from openaec_bouw import demo, demo_contracten


class TestDemoContracten(IntegrationTestCase):
	def setUp(self):
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		for functie in ("Verkoper", "Magazijnmedewerker", "Administratie", "Directeur", "Timmerman", "Werkvoorbereider"):
			if not frappe.db.exists("Designation", functie):
				frappe.get_doc({"doctype": "Designation", "designation_name": functie}).insert()

	def tearDown(self):
		frappe.db.rollback()

	def _medewerker(self, functie, begin="2015-03-01"):
		return frappe.get_doc({"doctype": "Employee", "first_name": "Proef", "last_name": f"{functie} {frappe.generate_hash(length=4)}", "gender": "Female", "date_of_birth": "1980-01-01",
			"date_of_joining": begin, "company": self.bedrijf, "designation": functie}).insert().name

	def test_iedereen_een_contract_met_cao_en_soort(self):
		frappe.db.delete("Arbeidscontract", {"bedrijf": self.bedrijf})
		frappe.db.set_value("Employee", {"company": self.bedrijf, "status": "Active"}, "status", "Inactive")
		verkoper1, verkoper2 = self._medewerker("Verkoper"), self._medewerker("Verkoper")
		magazijn = self._medewerker("Magazijnmedewerker")
		nieuw = self._medewerker("Administratie", begin=str(add_days(today(), -200)))
		directeur = self._medewerker("Directeur", begin="2005-01-01")
		al = self._medewerker("Administratie")
		bestaand = frappe.get_doc({"doctype": "Arbeidscontract", "medewerker": al, "soort": "Onbepaalde tijd", "van": "2015-03-01", "uren_per_week": 20}).insert().name
		with patch.object(demo, "BEDRIJVEN", [{"naam": self.bedrijf, "sleutel": "hout"}]):
			uit = demo_contracten.aanvullen()
			self.assertEqual(uit["contracten"], 5)
			self.assertEqual(uit["fout"], 0)
			# Een tweede keer maakt niets dubbel.
			self.assertEqual(demo_contracten.aanvullen()["contracten"], 0)
		c = lambda mw: frappe.get_doc("Arbeidscontract", {"medewerker": mw})  # noqa: E731
		self.assertEqual(c(verkoper1).soort, "Oproepcontract")
		self.assertEqual(c(verkoper2).soort, "Onbepaalde tijd")  # de oproepkracht is er één keer
		self.assertEqual(c(magazijn).soort, "Min-maxcontract")
		self.assertEqual((c(magazijn).min_uren, c(magazijn).max_uren), (16, 32))
		self.assertEqual(c(nieuw).soort, "Bepaalde tijd")
		self.assertGreater(getdate(c(nieuw).tot), getdate(today()))
		self.assertEqual(c(nieuw).status, "Lopend")
		self.assertEqual((c(verkoper2).cao, c(verkoper2).werknemersgroep), ("Houthandel", "Werknemers"))
		self.assertFalse(c(directeur).cao)  # de directie valt buiten de cao
		self.assertEqual(c(al).name, bestaand)
		self.assertEqual(c(al).uren_per_week, 20)
		self.assertEqual(frappe.db.get_value("Employee", verkoper2, "xyz_huidig_contract"), c(verkoper2).name)

	def test_bouwplaats_of_uta_en_lange_keten(self):
		bijzonder = set()
		timmerman = frappe._dict(name="x", designation="Timmerman", date_of_joining="2010-01-01")
		c = demo_contracten.contract_voor(random.Random(1), "bouw", timmerman, bijzonder)
		self.assertEqual((c.cao, c.werknemersgroep, c.soort), ("Bouw & Infra", "Bouwplaats", "Onbepaalde tijd"))
		voorbereider = frappe._dict(name="y", designation="Werkvoorbereider", date_of_joining=str(add_days(today(), -500)))
		c = demo_contracten.contract_voor(random.Random(2), "bouw", voorbereider, bijzonder)
		self.assertEqual((c.werknemersgroep, c.soort), ("UTA", "Bepaalde tijd"))
		# Een tijdelijk contract dat al voorbij zou zijn, is verlengd: het lopende jaar van de keten.
		self.assertLessEqual(getdate(c.van), getdate(today()))
		self.assertGreater(getdate(c.tot), getdate(today()))
		# Het materieelbedrijf heeft geen cao.
		c = demo_contracten.contract_voor(random.Random(3), "materieel", timmerman, bijzonder)
		self.assertIsNone(c.cao)
