"""Onderaanneming: het dossier van een onderaannemer, de waarschuwing op de factuur en het mandagenregister."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, getdate, today

from openaec_bouw import onderaanneming


def _maandag(dagen: int = 0):
	d = getdate(add_days(today(), dagen))
	return add_days(d, -d.weekday())


class TestOnderaanneming(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		onderaanneming.na_migratie()
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		self.leverancier = frappe.get_doc(
			{"doctype": "Supplier", "supplier_name": "Proef Onderaannemer " + frappe.generate_hash(length=5), "supplier_group": frappe.get_all("Supplier Group", pluck="name", limit=1)[0], "xyz_onderaannemer": 1}
		).insert().name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _vul(self, **velden):
		frappe.db.set_value("Supplier", self.leverancier, velden)

	def test_leeg_dossier_noemt_wat_ontbreekt(self):
		d = onderaanneming.dossier(self.leverancier)
		self.assertFalse(d["compleet"])
		self.assertEqual(len(d["ontbreekt"]), 4)
		self.assertIsNone(d["verklaring_tot"])

	def test_compleet_dossier(self):
		self._vul(xyz_verklaring_betalingsgedrag=add_days(today(), -10), xyz_g_rekening_iban="NL91ABNA0417164300", xyz_g_percentage=40, xyz_kvk_nummer="12345678", xyz_loonheffingennummer="123456789L01")
		d = onderaanneming.dossier(self.leverancier)
		self.assertTrue(d["compleet"], d["ontbreekt"])
		self.assertEqual(d["verklaring_tot"], str(add_days(add_months(add_days(today(), -10), 3), -1)))

	def test_verklaring_verloopt_na_drie_maanden(self):
		self._vul(xyz_verklaring_betalingsgedrag=add_days(today(), -100), xyz_g_rekening_iban="NL91ABNA0417164300", xyz_g_percentage=40, xyz_kvk_nummer="12345678", xyz_loonheffingennummer="123456789L01")
		d = onderaanneming.dossier(self.leverancier)
		self.assertEqual(len(d["ontbreekt"]), 1)
		self.assertIn("verlopen", d["ontbreekt"][0])
		# Op de datum van een oude factuur gold ze nog.
		self.assertTrue(onderaanneming.dossier(self.leverancier, add_days(today(), -60))["compleet"])

	def test_factuur_waarschuwt_en_blokkeert_niet(self):
		factuur = frappe._dict(supplier=self.leverancier, posting_date=today())
		frappe.clear_messages()
		onderaanneming.inkoopfactuur(factuur)
		self.assertTrue(any("aansprakelijk" in str(m) for m in frappe.get_message_log()))
		# Een gewone leverancier: geen melding.
		frappe.clear_messages()
		self._vul(xyz_onderaannemer=0)
		onderaanneming.inkoopfactuur(factuur)
		self.assertEqual(frappe.get_message_log(), [])

	def test_melding_voordat_de_verklaring_verloopt(self):
		self._vul(xyz_verklaring_betalingsgedrag=today())
		tot = onderaanneming.verklaring_tot(today())
		with patch.object(onderaanneming, "_administratie", return_value=["Administrator"]):
			self.assertGreaterEqual(onderaanneming.meldingen(add_days(tot, -7)), 1)
		self.assertTrue(frappe.db.exists("Notification Log", {"document_type": "Supplier", "document_name": self.leverancier}))

	def test_mandagenregister(self):
		project = frappe.get_doc({"doctype": "Project", "project_name": "Proef mandagen " + frappe.generate_hash(length=5), "company": self.bedrijf}).insert().name
		week = _maandag(-14)
		r = frappe.get_doc(
			{
				"doctype": "Mandagenregister",
				"project": project,
				"leverancier": self.leverancier,
				"week_van": week,
				"regels": [{"datum": week, "naam": "Proef Persoon", "uren": 8, "document": "Paspoort", "document_gezien": 1}, {"datum": add_days(week, 1), "naam": "Proef Persoon", "uren": 4}],
			}
		).insert()
		self.assertEqual(r.uren, 12)
		self.assertEqual(r.mandagen, 1.5)
		self.assertEqual(r.bedrijf, self.bedrijf)
		uit = onderaanneming.mandagen(project)
		self.assertEqual(uit["onderaannemers"], [{"leverancier": self.leverancier, "uren": 12.0, "mandagen": 1.5, "weken": 1}])

	def test_register_bewaakt_de_week(self):
		project = frappe.get_doc({"doctype": "Project", "project_name": "Proef week " + frappe.generate_hash(length=5), "company": self.bedrijf}).insert().name
		week = _maandag(-14)
		basis = {"doctype": "Mandagenregister", "project": project, "leverancier": self.leverancier}
		self.assertRaises(frappe.ValidationError, frappe.get_doc({**basis, "week_van": add_days(week, 1), "regels": [{"datum": add_days(week, 1), "naam": "X", "uren": 8}]}).insert)
		self.assertRaises(frappe.ValidationError, frappe.get_doc({**basis, "week_van": week, "regels": [{"datum": add_days(week, 8), "naam": "X", "uren": 8}]}).insert)
		self.assertRaises(frappe.ValidationError, frappe.get_doc({**basis, "week_van": week, "regels": []}).insert)
