"""De Nederlandse vertaling van ERPNext in `translations/nl.csv`: invulplekken kloppen en de vertaling gaat voor die
van ERPNext."""

import re

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import vertaling

# Invulplekken van Frappe ({0}, {}) en van Python (%s, %(naam)s).
_PLEK = re.compile(r"\{\d*\}|%\(\w+\)s|%s")


class TestVertalingErpnext(IntegrationTestCase):
	def test_invulplekken_kloppen(self):
		for bron, nl in vertaling.nl_vertaald().items():
			self.assertTrue(nl.strip(), bron)
			self.assertEqual(sorted(_PLEK.findall(bron)), sorted(_PLEK.findall(nl)), bron)

	def test_gaat_voor_erpnext(self):
		vertaald = vertaling.nl_vertaald()
		if not vertaald:
			self.skipTest("nog geen nl.csv")
		from frappe.translate import get_all_translations

		frappe.cache.delete_value("merged_translations")
		nl = get_all_translations("nl")
		for bron in ("Timesheet", "Quotation", "Asset"):
			if bron in vertaald:
				self.assertEqual(nl.get(bron), vertaald[bron])
