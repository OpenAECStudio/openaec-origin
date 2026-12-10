"""Kwaliteit en veiligheid: certificaten met een einddatum, werkplekinspecties met taken, incidenten met maatregelen."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import mogelijkheden, profiel, veiligheid


class TestVeiligheid(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		if not frappe.db.exists("Certificaatsoort", "Proefbewijs"):
			frappe.get_doc({"doctype": "Certificaatsoort", "soortnaam": "Proefbewijs", "geldig_jaren": 2}).insert()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _medewerker(self):
		return frappe.get_doc(
			{"doctype": "Employee", "first_name": "Proef", "last_name": frappe.generate_hash(length=5), "company": self.bedrijf, "gender": "Male", "date_of_birth": "1990-01-01", "date_of_joining": "2020-01-01"}
		).insert()

	def _project(self):
		return frappe.get_doc({"doctype": "Project", "project_name": "Proef veiligheid " + frappe.generate_hash(length=5), "company": self.bedrijf}).insert()

	def test_einddatum_volgt_uit_de_soort(self):
		c = frappe.get_doc({"doctype": "Certificaat", "medewerker": self._medewerker().name, "soort": "Proefbewijs", "afgegeven_op": add_days(today(), -30)}).insert()
		self.assertEqual(str(c.geldig_tot), str(add_days(frappe.utils.add_years(add_days(today(), -30), 2), -1)))
		self.assertEqual(c.status, "Geldig")
		self.assertTrue(veiligheid.mag_werken(c.medewerker, "Proefbewijs"))
		self.assertFalse(veiligheid.mag_werken(c.medewerker, "Bestaat niet"))

	def test_status_schuift_mee_en_meldt(self):
		self.assertEqual(veiligheid.status_certificaat(add_days(today(), 400)), "Geldig")
		self.assertEqual(veiligheid.status_certificaat(add_days(today(), 30)), "Verloopt binnenkort")
		self.assertEqual(veiligheid.status_certificaat(add_days(today(), -1)), "Verlopen")
		self.assertEqual(veiligheid.status_certificaat(None), "Geldig")
		c = frappe.get_doc({"doctype": "Certificaat", "medewerker": self._medewerker().name, "soort": "Proefbewijs", "geldig_tot": add_days(today(), 400)}).insert()
		# Op de dag dat het nog 30 dagen loopt: de status verschuift en HR krijgt een melding.
		with patch.object(veiligheid, "_hr", return_value=["Administrator"]):
			uit = veiligheid.certificaten_bijwerken(add_days(today(), 370))
		self.assertEqual(frappe.db.get_value("Certificaat", c.name, "status"), "Verloopt binnenkort")
		self.assertGreaterEqual(uit["gemeld"], 1)
		self.assertTrue(frappe.db.exists("Notification Log", {"document_type": "Certificaat", "document_name": c.name}))

	def test_einde_voor_afgifte_mag_niet(self):
		doc = frappe.get_doc({"doctype": "Certificaat", "medewerker": self._medewerker().name, "soort": "Proefbewijs", "afgegeven_op": today(), "geldig_tot": add_days(today(), -1)})
		self.assertRaises(frappe.ValidationError, doc.insert)

	def test_inspectie_begint_met_de_vaste_ronde(self):
		project = self._project()
		i = frappe.get_doc({"doctype": "Werkplekinspectie", "project": project.name}).insert()
		self.assertEqual([p.onderwerp for p in i.punten], list(veiligheid.PUNTEN))
		self.assertEqual(i.bedrijf, self.bedrijf)
		self.assertTrue(i.titel)
		# Afronden kan pas als elk punt een oordeel heeft.
		i.status = "Afgerond"
		self.assertRaises(frappe.ValidationError, i.save)

	def test_wat_niet_in_orde_is_wordt_een_taak(self):
		project = self._project()
		i = frappe.get_doc({"doctype": "Werkplekinspectie", "project": project.name}).insert()
		for p in i.punten:
			p.oordeel = "In orde"
		i.punten[1].oordeel, i.punten[1].opmerking, i.punten[1].wie = "Niet in orde", "Geen helm op", "Administrator"
		i.status = "Afgerond"
		i.save()
		self.assertEqual(i.niet_in_orde, 1)
		self.assertEqual(veiligheid.maak_taken("Werkplekinspectie", i.name), {"gemaakt": 1})
		i.reload()
		taak = frappe.get_doc("Task", i.punten[1].taak)
		self.assertEqual(taak.project, project.name)
		self.assertIn("Geen helm op", taak.subject)
		# Een tweede keer maakt niets dubbel.
		self.assertEqual(veiligheid.maak_taken("Werkplekinspectie", i.name), {"gemaakt": 0})

	def test_incident_met_maatregel(self):
		project = self._project()
		inc = frappe.get_doc(
			{"doctype": "Incident", "titel": "Proef", "soort": "Bijna-ongeval", "project": project.name, "omschrijving": "Proef", "verzuim_dagen": 3, "maatregelen": [{"omschrijving": "Afzetten"}]}
		).insert()
		self.assertEqual(inc.bedrijf, self.bedrijf)
		self.assertEqual(inc.verzuim_dagen, 0)  # alleen bij een ongeval met verzuim
		inc.status = "Afgehandeld"
		self.assertRaises(frappe.ValidationError, inc.save)
		inc.reload()
		self.assertEqual(veiligheid.maak_taken("Incident", inc.name), {"gemaakt": 1})
		inc.reload()
		# De taak afronden zet de maatregel op gereed; dan kan het incident dicht.
		taak = frappe.get_doc("Task", inc.maatregelen[0].taak)
		taak.status = "Completed"
		taak.save()
		inc.reload()
		self.assertEqual(inc.maatregelen[0].gereed, 1)
		inc.status = "Afgehandeld"
		inc.save()

	def test_bedrijf_dat_het_uit_heeft_legt_niets_vast(self):
		with patch.object(profiel, "ingeschakeld", return_value=["basis", "veiligheid"]):
			mogelijkheden.zet_bij_bedrijf(self.bedrijf, veiligheid.PAD, 0)
			doc = frappe.get_doc({"doctype": "Incident", "titel": "Proef", "soort": "Schade", "bedrijf": self.bedrijf, "omschrijving": "Proef"})
			self.assertRaises(frappe.ValidationError, doc.insert)
			self.assertIn("Incident", mogelijkheden.verborgen_menu(self.bedrijf))

	def test_alleen_wat_taken_heeft(self):
		self.assertRaises(frappe.ValidationError, veiligheid.maak_taken, "Certificaat", "x")
