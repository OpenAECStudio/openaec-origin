"""Keuringen: de einddatum uit de soort, de stand op het element, vervangen door een nieuwere, en de meldingen."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, today

from openaec_bouw import keuringen


class TestKeuringen(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		for naam, maanden, meting in (("Proefkeuring", 12, 0), ("Proefmeting", 0, 1)):
			if not frappe.db.exists("Keuringsoort", naam):
				frappe.get_doc({"doctype": "Keuringsoort", "soortnaam": naam, "interval_maanden": maanden, "conditiemeting": meting}).insert()
		plek = frappe.get_doc({"doctype": "Location", "location_name": "Proefruimte " + frappe.generate_hash(length=5)}).insert().name
		self.element = frappe.get_doc({"doctype": "Gebouwelement", "naam": "Proefketel " + frappe.generate_hash(length=5), "soort": "Ketel", "locatie": plek}).insert().name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _keuring(self, **velden):
		return frappe.get_doc({"doctype": "Keuring", "element": self.element, "soort": "Proefkeuring", "datum": today(), **velden}).insert()

	def _element(self):
		return frappe.db.get_value("Gebouwelement", self.element, ["keuring_status", "keuring_tot", "conditie", "conditie_datum"], as_dict=True)

	def test_einddatum_en_stand_op_het_element(self):
		k = self._keuring(datum=add_days(today(), -30))
		self.assertEqual(str(k.geldig_tot), str(add_days(add_months(add_days(today(), -30), 12), -1)))
		self.assertEqual(k.status, "Geldig")
		e = self._element()
		self.assertEqual(e.keuring_status, "Geldig")
		self.assertEqual(str(e.keuring_tot), str(k.geldig_tot))

	def test_standen(self):
		self.assertEqual(keuringen.status("Goedgekeurd", add_days(today(), 400)), "Geldig")
		self.assertEqual(keuringen.status("Goedgekeurd", add_days(today(), 20)), "Verloopt binnenkort")
		self.assertEqual(keuringen.status("Goedgekeurd met opmerkingen", add_days(today(), -1)), "Verlopen")
		self.assertEqual(keuringen.status("Afgekeurd", add_days(today(), 400)), "Afgekeurd")
		self.assertEqual(keuringen.status("Goedgekeurd", None), "Geldig")

	def test_nieuwere_keuring_vervangt_de_vorige(self):
		oud = self._keuring(datum=add_days(today(), -400))
		self.assertEqual(oud.status, "Verlopen")
		self.assertEqual(self._element().keuring_status, "Verlopen")
		nieuw = self._keuring()
		self.assertEqual(frappe.db.get_value("Keuring", oud.name, "status"), "Vervangen")
		self.assertEqual(self._element().keuring_status, "Geldig")
		self.assertEqual([r["keuring"] for r in keuringen.bij_element(self.element)], [nieuw.name])
		# De nieuwe weghalen: de oude telt weer.
		nieuw.delete()
		self.assertEqual(self._element().keuring_status, "Verlopen")

	def test_afgekeurd_vraagt_uitleg_en_kleurt_het_element(self):
		self.assertRaises(frappe.ValidationError, self._keuring, uitslag="Afgekeurd")
		self._keuring(uitslag="Afgekeurd", herstel="Brander vervangen")
		self.assertEqual(self._element().keuring_status, "Afgekeurd")
		self.assertIn(self.element, [r.element for r in keuringen.binnenkort()])

	def test_conditiemeting_zet_de_score_op_het_element(self):
		self.assertRaises(frappe.ValidationError, self._keuring, soort="Proefmeting")
		self._keuring(soort="Proefmeting", conditie="4 - Matig", datum=add_days(today(), -10))
		e = self._element()
		self.assertEqual(e.conditie, "4 - Matig")
		self.assertEqual(str(e.conditie_datum), str(add_days(today(), -10)))
		# Een meting zonder einddatum verloopt niet.
		self.assertEqual(e.keuring_status, "Geldig")
		self.assertIsNone(e.keuring_tot)

	def test_dagelijks_schuift_de_stand_en_meldt(self):
		k = self._keuring()
		with patch.object(keuringen, "_beheerders", return_value=["Administrator"]):
			uit = keuringen.bijwerken(add_days(k.geldig_tot, -30))
		self.assertEqual(self._element().keuring_status, "Verloopt binnenkort")
		self.assertGreaterEqual(uit["gemeld"], 1)
		self.assertTrue(frappe.db.exists("Notification Log", {"document_type": "Keuring", "document_name": k.name}))

	def test_soorten_alleen_op_een_lege_omgeving(self):
		aantal = frappe.db.count("Keuringsoort")
		keuringen.na_migratie()
		self.assertEqual(frappe.db.count("Keuringsoort"), aantal)
