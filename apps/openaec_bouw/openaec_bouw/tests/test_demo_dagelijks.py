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

	def test_tweede_keer_haalt_de_opbouw_in_en_maakt_aanvragen(self):
		"""Een site waar het startsaldo al staat en wie geen cao heeft nog niets opbouwde: de volgende keer komt de
		opbouw van de afgelopen maanden erbij, daarna de aanvragen, en de uitvoer telt beide."""
		import random

		from openaec_bouw import demo, personeel

		wettelijk = next((s for s in personeel.SOORTEN_IN_UREN if frappe.db.exists("Leave Type", s)), None)
		if not wettelijk or personeel.wettelijk_minimum(self.bedrijf) is None:
			self.skipTest("De verlofsoorten van de module loon staan niet op deze site")
		frappe.db.delete("Leave Application", {"company": self.bedrijf})
		mensen = []
		for nummer in range(4):
			naam = frappe.get_doc({"doctype": "Employee", "first_name": "Proef", "last_name": f"Zonder cao {nummer} " + frappe.generate_hash(length=4), "gender": "Female", "date_of_birth": "1985-01-01",
				"date_of_joining": "2020-01-01", "company": self.bedrijf}).insert().name
			frappe.get_doc({"doctype": "Arbeidscontract", "medewerker": naam, "soort": "Onbepaalde tijd", "van": "2026-01-01", "uren_per_week": 40}).insert()
			personeel.boek(naam, wettelijk, "Startsaldo", "2026-01-01", 200, opbouwjaar=2025, reden=demo.MERK)
			# De correctie van een eerdere versie gaat weg: anders telt het wettelijke recht dubbel.
			personeel.boek(naam, wettelijk, "Correctie", "2026-01-01", 160, opbouwjaar=2026, reden=f"Wettelijk recht 2026, geen cao ({demo.MERK})")
			mensen.append(frappe._dict(name=naam))
		opbouw = lambda: frappe.db.count("Verlofboeking", {"medewerker": ("in", [m.name for m in mensen]), "soort": "Opbouw", "verlofsoort": wettelijk})  # noqa: E731
		with (
			patch.object(demo_dagelijks, "_bedrijven", return_value=[self.bedrijf]),
			patch.object(demo_dagelijks, "_mensen", return_value=mensen),
			patch.object(demo_dagelijks, "today", return_value="2026-09-15"),
			patch.object(personeel, "today", return_value="2026-09-15"),
		):
			uit = demo_dagelijks._verlof(random.Random(1))
			self.assertTrue(uit["bestond_al"])
			self.assertEqual(uit["startsaldo"], 0)
			self.assertGreaterEqual(uit["ingehaald"], 32)  # vier mensen, januari tot en met augustus
			self.assertEqual(opbouw(), 32)
			self.assertFalse(frappe.db.exists("Verlofboeking", {"medewerker": mensen[0].name, "soort": "Correctie"}))
			self.assertGreaterEqual(uit["aanvragen"], 1)
			self.assertEqual(uit["aanvragen"], frappe.db.count("Leave Application", {"company": self.bedrijf, "description": ("like", f"%({demo.MERK})")}))
			# Nog een keer: niets dubbel.
			weer = demo_dagelijks._verlof(random.Random(2))
			self.assertEqual(weer["ingehaald"], 0)
			self.assertEqual(opbouw(), 32)
