"""Afdelingen: de soort uit de naam, de afdeling van het hoofd en het dashboard per soort."""

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import afdelingen


class TestAfdelingen(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		afdelingen.na_migratie()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _afdeling(self, naam, soort=None):
		return frappe.get_doc({"doctype": "Department", "department_name": naam + " " + frappe.generate_hash(length=4), "company": self.bedrijf, "parent_department": "All Departments", "xyz_soort": soort}).insert()

	def test_soort_uit_de_naam(self):
		self.assertEqual(afdelingen.soort(frappe._dict(department_name="Human Resources", xyz_soort=None)), "Personeelszaken")
		self.assertEqual(afdelingen.soort(frappe._dict(department_name="Calculatie", xyz_soort=None)), "Calculatie")
		self.assertEqual(afdelingen.soort(frappe._dict(department_name="Iets", xyz_soort="KAM")), "KAM")

	def test_hoofd_opent_zijn_eigen_afdeling(self):
		gebruiker = frappe.get_doc({"doctype": "User", "email": f"hoofd-{frappe.generate_hash(length=6)}@example.com", "first_name": "Hoofd", "send_welcome_email": 0}).insert()
		afdeling = self._afdeling("Verkoop", "Verkoop")
		medewerker = frappe.get_doc({"doctype": "Employee", "first_name": "Hoofd", "gender": "Male", "date_of_birth": "1980-01-01", "date_of_joining": "2015-01-01", "company": self.bedrijf, "user_id": gebruiker.name}).insert()
		afdeling.xyz_hoofd = medewerker.name
		afdeling.save()
		self.assertEqual(afdelingen.mijn_afdeling(gebruiker.name), afdeling.name)

	def test_dashboard_per_soort(self):
		for soort in afdelingen.SOORTEN:
			afdeling = self._afdeling("Proef", soort)
			uit = afdelingen.dashboard(afdeling.name)
			self.assertEqual(uit["soort"], soort)
			self.assertIn(self.bedrijf, uit["bedrijven"])
			for k in uit["kpis"]:
				self.assertTrue(k["label"])
			for g in uit["grafieken"]:
				self.assertEqual(len(g["labels"]), len(g["reeksen"][0]["values"]))
		verkoop = afdelingen.dashboard(self._afdeling("Verkoop", "Verkoop").name)
		self.assertIn("Nieuwe leads", [k["label"] for k in verkoop["kpis"]])
