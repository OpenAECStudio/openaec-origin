"""Het demonstratiebedrijf, dagelijks werk: elk bedrijf een feestdagenlijst, zodat Frappe HR geen verlofaanvraag
weigert van wie geen cao heeft."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import demo_dagelijks


class TestDemoDagelijks(IntegrationTestCase):
	def setUp(self):
		if "hrms" not in frappe.get_installed_apps():
			self.skipTest("Frappe HR staat niet op deze site")
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]

	def tearDown(self):
		frappe.db.rollback()

	def test_elk_bedrijf_een_feestdagenlijst(self):
		from hrms.utils.holiday_list import get_holiday_list_for_employee

		frappe.db.delete("Holiday List Assignment", {"assigned_to": self.bedrijf})
		medewerker = frappe.get_doc({"doctype": "Employee", "first_name": "Proef", "last_name": "Zonder cao " + frappe.generate_hash(length=4), "gender": "Female", "date_of_birth": "1985-01-01", "date_of_joining": "2020-01-01",
			"company": self.bedrijf}).insert().name
		self.assertIsNone(get_holiday_list_for_employee(medewerker, raise_exception=False, as_on="2027-03-01"))
		with patch.object(demo_dagelijks, "_bedrijven", return_value=[self.bedrijf]):
			self.assertEqual(demo_dagelijks._feestdagenlijsten((2027, 2028)), 2)
			# Een tweede keer maakt niets dubbel.
			self.assertEqual(demo_dagelijks._feestdagenlijsten((2027, 2028)), 0)
		lijst = get_holiday_list_for_employee(medewerker, as_on="2027-03-01")
		self.assertEqual(lijst, f"Feestdagen {self.bedrijf} 2027")
		self.assertEqual(get_holiday_list_for_employee(medewerker, as_on="2028-03-01"), f"Feestdagen {self.bedrijf} 2028")
		dagen = {str(d.holiday_date): d.description for d in frappe.get_doc("Holiday List", lijst).holidays}
		self.assertEqual(dagen.get("2027-04-27"), "Koningsdag")
		self.assertIn("2027-12-25", dagen)
		# Bevrijdingsdag alleen in een lustrumjaar.
		self.assertNotIn("2027-05-05", dagen)
