"""KAM: toolboxen, de RI&E met plan van aanpak, afval, en doelstellingen die zichzelf meten."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import kam


class TestKam(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _medewerker(self):
		return frappe.get_doc(
			{"doctype": "Employee", "first_name": "Proef", "last_name": frappe.generate_hash(length=5), "company": self.bedrijf, "gender": "Male", "date_of_birth": "1990-01-01", "date_of_joining": "2020-01-01"}
		).insert()

	def _project(self):
		return frappe.get_doc({"doctype": "Project", "project_name": "Proef KAM " + frappe.generate_hash(length=5), "company": self.bedrijf}).insert()

	def test_fine_en_kinney(self):
		self.assertEqual(kam.klasse(18), "Aanvaardbaar")
		self.assertEqual(kam.klasse(20), "Aanvaardbaar")
		self.assertEqual(kam.klasse(54), "Aandacht vereist")
		self.assertEqual(kam.klasse(180), "Maatregelen vereist")
		self.assertEqual(kam.klasse(720), "Werk stoppen")

	def test_rie_met_plan_van_aanpak(self):
		rie = frappe.get_doc(
			{
				"doctype": "Risicoinventarisatie",
				"bedrijf": self.bedrijf,
				"risicos": [
					{"onderwerp": "Hoogte", "waarschijnlijkheid": "3", "blootstelling": "6", "effect": "40", "maatregel": "Randbeveiliging", "uiterlijk": add_days(today(), 30)},
					{"onderwerp": "Lawaai", "waarschijnlijkheid": "1", "blootstelling": "3", "effect": "3"},
				],
			}
		).insert()
		self.assertEqual(rie.risicos[0].score, 720)
		self.assertEqual(rie.risicos[0].klasse, "Werk stoppen")
		self.assertEqual(rie.risicos[1].klasse, "Aanvaardbaar")
		self.assertTrue(rie.herzien_op)
		# Zonder erkend instrument altijd toetsen: vaststellen vraagt de kerndeskundige.
		self.assertTrue(rie.toetsing_nodig)
		rie.status = "Vastgesteld"
		self.assertRaises(frappe.ValidationError, rie.save)
		rie.reload()
		rie.update({"status": "Vastgesteld", "getoetst_door": "Kerndeskundige"})
		rie.save()

		actie = frappe.get_doc("Quality Action", kam.plan_van_aanpak(rie.name))
		self.assertEqual(actie.corrective_preventive, "Preventive")
		self.assertEqual((actie.xyz_bron_type, actie.xyz_bron, actie.xyz_bedrijf), ("Risicoinventarisatie", rie.name, self.bedrijf))
		self.assertEqual(len(actie.resolutions), 1)  # alleen het risico boven Aanvaardbaar
		# Opnieuw maakt niets dubbel.
		self.assertEqual(kam.plan_van_aanpak(rie.name), actie.name)
		self.assertEqual(len(frappe.get_doc("Quality Action", actie.name).resolutions), 1)
		# De regel afronden rondt de maatregel in de RI&E af.
		actie.reload()
		actie.resolutions[0].status = "Completed"
		actie.save()
		rie.reload()
		self.assertTrue(rie.risicos[0].gereed)
		self.assertEqual(rie.open_maatregelen, 0)
		self.assertEqual(actie.status, "Completed")

	def test_toolbox_en_deelname(self):
		project, a, b = self._project(), self._medewerker(), self._medewerker()
		t = frappe.get_doc({"doctype": "Toolbox", "onderwerp": "Werken op hoogte", "project": project.name, "deelnemers": [{"medewerker": a.name}, {"medewerker": b.name}]}).insert()
		self.assertEqual(t.bedrijf, self.bedrijf)
		self.assertEqual(t.deelnemers[0].naam, a.employee_name)
		t.status = "Gehouden"
		self.assertRaises(frappe.ValidationError, t.save)  # niemand aangevinkt
		t.reload()
		t.status = "Gehouden"
		t.deelnemers[0].aanwezig = 1
		t.save()
		self.assertEqual(t.aanwezig, 1)
		cijfers = kam.meet(self.bedrijf)
		self.assertGreaterEqual(cijfers["waarden"]["Toolboxen"], 1)
		self.assertIsNotNone(cijfers["waarden"]["Toolboxdeelname (%)"])

	def test_afval_euralcode_en_gescheiden(self):
		project = self._project()
		puin = frappe.get_doc({"doctype": "Afvalafvoer", "project": project.name, "afvalstroom": "Puin (steen en beton)", "gewicht_kg": 3000}).insert()
		self.assertEqual((puin.euralcode, puin.gescheiden, puin.gevaarlijk, puin.bedrijf), ("17 01 07", 1, 0, self.bedrijf))
		gemengd = frappe.get_doc({"doctype": "Afvalafvoer", "project": project.name, "afvalstroom": "Bouw- en sloopafval gemengd", "gewicht_kg": 1000}).insert()
		self.assertEqual(gemengd.gescheiden, 0)
		# Asbest is gevaarlijk afval: zonder begeleidingsbrief gaat het niet weg.
		asbest = frappe.get_doc({"doctype": "Afvalafvoer", "project": project.name, "afvalstroom": "Asbest", "gewicht_kg": 200})
		self.assertRaises(frappe.ValidationError, asbest.insert)
		cijfers = kam.meet(self.bedrijf, add_days(today(), -1), today())
		self.assertEqual(cijfers["afval_totaal"], 4000)
		self.assertEqual(cijfers["waarden"]["Afval gescheiden (%)"], 75.0)

	def test_doelstelling_meet_zichzelf(self):
		project = self._project()
		frappe.get_doc({"doctype": "Afvalafvoer", "project": project.name, "afvalstroom": "Metaal", "gewicht_kg": 100}).insert()
		doel = frappe.get_doc(
			{
				"doctype": "Quality Goal",
				"goal": "Proef KAM " + frappe.generate_hash(length=5),
				"xyz_bedrijf": self.bedrijf,
				"objectives": [
					{"objective": "Afval scheiden", "xyz_meting": "Afval gescheiden (%)", "target": "70"},
					{"objective": "Weinig incidenten", "xyz_meting": "Incidenten", "target": "1000000"},
				],
			}
		).insert()
		review = frappe.get_doc("Quality Review", kam.beoordeel(doel.name))
		self.assertEqual(review.xyz_bedrijf, self.bedrijf)
		self.assertEqual([r.status for r in review.reviews], ["Passed", "Passed"])
		self.assertEqual(review.status, "Passed")
		self.assertTrue(kam.gehaald("LTIF", 3.2, "5"))
		self.assertFalse(kam.gehaald("Toolboxdeelname (%)", 80, "90%"))
		self.assertIsNone(kam.gehaald("LTIF", None, "5"))

	def test_overzicht(self):
		uit = kam.overzicht(self.bedrijf)
		self.assertEqual(uit["bedrijf"], self.bedrijf)
		for sleutel in ("waarden", "maatregelen", "doelen", "verlopen", "toolbox_achter", "afval", "certificeringen", "uren_geschat"):
			self.assertIn(sleutel, uit)

	def test_bedrijfscertificaat_status_en_audit(self):
		c = frappe.get_doc(
			{
				"doctype": "Bedrijfscertificaat",
				"bedrijf": self.bedrijf,
				"norm": "Proefnorm " + frappe.generate_hash(length=5),
				"afgegeven_op": add_days(today(), -400),
				"geldig_tot": add_days(today(), 30),
				"audits": [{"datum": add_days(today(), -200), "soort": "Tussentijds"}, {"datum": add_days(today(), -20), "soort": "Intern"}],
			}
		).insert()
		self.assertEqual(c.status, "Verloopt binnenkort")
		# De volgende audit: een jaar na de laatste externe, niet na de interne.
		self.assertEqual(str(c.volgende_audit), str(frappe.utils.add_years(add_days(today(), -200), 1)))
		with patch.object(kam, "_kwaliteitsmanagers", return_value=["Administrator"]):
			uit = kam.bedrijfscertificaten_bijwerken(add_days(today(), 31))
		self.assertEqual(frappe.db.get_value("Bedrijfscertificaat", c.name, "status"), "Verlopen")
		self.assertGreaterEqual(uit["gewijzigd"], 1)
		self.assertIn(c.name, [x.name for x in kam.overzicht(self.bedrijf)["certificeringen"]])
