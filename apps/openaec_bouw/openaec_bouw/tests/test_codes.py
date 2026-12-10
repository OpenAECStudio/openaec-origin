"""Codes en etiketten: het adres op een sticker, waar het heen gaat, en het vel met stickers."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import codes, voorraad


class TestCodes(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _magazijn(self):
		return frappe.get_all("Warehouse", filters={"is_group": 0, "disabled": 0}, pluck="name", limit=1)[0]

	def test_adres_en_doel(self):
		magazijn = self._magazijn()
		pad = codes.pad("m", magazijn)
		self.assertTrue(pad.startswith("/c/m/"))
		self.assertNotIn(" ", pad)
		self.assertTrue(codes.adres("m", magazijn).endswith(pad))
		self.assertTrue(codes.doel("m", magazijn).startswith("/magazijn?m="))
		self.assertEqual(codes.doel("m", "bestaat niet"), "")
		self.assertEqual(codes.doel("x", magazijn), "")
		self.assertRaises(frappe.ValidationError, codes.pad, "x", magazijn)

	def test_doel_van_een_plek(self):
		plek = frappe.get_doc({"doctype": "Location", "location_name": "Proefruimte 0.14"}).insert()
		self.assertEqual(codes.doel("r", plek.name), "/desk/location/Proefruimte%200.14")

	def test_qr_is_een_svg(self):
		svg = codes.qr_svg("https://voorbeeld.test/c/m/Proef")
		self.assertTrue(svg.startswith("<svg"))
		self.assertIn("viewBox", svg)

	def test_vel_met_magazijnen(self):
		magazijn = self._magazijn()
		with patch.object(voorraad, "aan", return_value=True):
			vel = codes.etiketten("m", namen=[magazijn])
		self.assertEqual([e["naam"] for e in vel], [magazijn])
		self.assertTrue(vel[0]["tekst"].endswith(codes.pad("m", magazijn)))
		self.assertTrue(vel[0]["qr"].startswith("<svg"))

	def test_artikel_krijgt_zijn_eigen_code(self):
		artikel = frappe.get_all("Item", filters={"is_stock_item": 1, "disabled": 0, "has_variants": 0}, pluck="name", limit=1)
		if not artikel:
			self.skipTest("Geen voorraadartikel op deze site")
		with patch.object(voorraad, "aan", return_value=True):
			vel = codes.etiketten("p", namen=artikel)
		self.assertEqual(vel[0]["tekst"], artikel[0])

	def test_module_uit_en_gast(self):
		with patch.object(voorraad, "aan", return_value=False):
			self.assertRaises(frappe.ValidationError, codes.etiketten, "m")
			# Stickers voor installaties hangen niet aan de module Voorraad.
			self.assertIsInstance(codes.etiketten("e"), list)
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, codes.etiketten, "e")
