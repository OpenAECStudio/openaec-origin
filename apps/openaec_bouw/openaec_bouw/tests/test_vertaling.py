"""De Engelse vertaling is compleet: elke tekst van de app staat in `translations/en.csv`, met dezelfde invulplekken."""

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import mogelijkheden, vertaling


class TestVertaling(IntegrationTestCase):
	def tearDown(self):
		frappe.local.lang = "en"
		frappe.set_user("Administrator")

	def test_alles_is_vertaald(self):
		self.assertEqual(vertaling.ontbreekt(), [])

	def test_invulplekken_kloppen(self):
		for bron, engels in vertaling.vertaald().items():
			self.assertTrue(engels.strip(), bron)
			self.assertEqual(vertaling.invulplekken(bron), vertaling.invulplekken(engels), bron)

	def test_geen_resten(self):
		"""Wat niet meer in de app staat, hoort ook niet meer in het bestand."""
		self.assertEqual(sorted(set(vertaling.vertaald()) - set(vertaling.teksten())), [])

	def test_boom_volgt_de_taal(self):
		frappe.set_user("Administrator")
		frappe.local.lang = "nl"
		nl = mogelijkheden.overzicht()["takken"][0]
		frappe.local.lang = "en"
		en = mogelijkheden.overzicht()["takken"][0]
		self.assertEqual(nl["titel"], mogelijkheden.boom()[0]["titel"])
		self.assertEqual(en["titel"], vertaling.vertaald()[nl["titel"]])
		self.assertNotEqual(en["onderdelen"][0]["omschrijving"], nl["onderdelen"][0]["omschrijving"])
