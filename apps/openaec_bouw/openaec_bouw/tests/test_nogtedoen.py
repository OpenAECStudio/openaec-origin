"""Eén lijst nog te doen: punten uit de bronnen, het dringendste bovenaan, en een bron die faalt breekt de lijst niet."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import nogtedoen


class TestNogTeDoen(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _todo(self, tekst, datum):
		return frappe.get_doc({"doctype": "ToDo", "description": tekst, "allocated_to": "Administrator", "date": datum}).insert()

	def _groep(self, uit, sleutel):
		return next((g for g in uit["groepen"] if g["sleutel"] == sleutel), None)

	def test_toegewezen_met_het_dringendste_bovenaan(self):
		self._todo("Proef later", add_days(today(), 20))
		self._todo("Proef te laat", add_days(today(), -2))
		self._todo("Proef vandaag", today())
		uit = nogtedoen.lijst()
		punten = [p for p in self._groep(uit, "toegewezen")["punten"] if p["titel"].startswith("Proef")]
		self.assertEqual([p["titel"] for p in punten], ["Proef te laat", "Proef vandaag", "Proef later"])
		self.assertEqual([p["dringend"] for p in punten], ["te-laat", "vandaag", ""])
		self.assertGreaterEqual(uit["te_laat"], 1)
		self.assertGreaterEqual(uit["aantal"], 3)

	def test_toewijzing_op_een_document_wijst_naar_dat_document(self):
		taak = frappe.get_doc({"doctype": "ToDo", "description": "Proef met verwijzing", "allocated_to": "Administrator", "reference_type": "User", "reference_name": "Administrator"}).insert()
		punt = next(p for p in self._groep(nogtedoen.lijst(), "toegewezen")["punten"] if p["titel"] == "Proef met verwijzing")
		self.assertEqual(punt["route"], "/desk/user/Administrator")
		taak.db_set("status", "Closed")
		self.assertFalse([p for g in nogtedoen.lijst()["groepen"] for p in g["punten"] if p["titel"] == "Proef met verwijzing"])

	def test_wijziging_die_op_een_prijs_wacht(self):
		if not frappe.db.exists("DocType", "Wijziging"):
			self.skipTest("geen kopersbegeleiding")
		naam = frappe.generate_hash(length=8)
		frappe.db.sql("insert into `tabWijziging` (name, titel, soort, status, creation, modified) values (%s, %s, 'Koperswens', 'Wacht op prijs', now(), now())", (naam, "Proefwens"))
		groep = self._groep(nogtedoen.lijst(), "wijzigingen")
		self.assertIn("Proefwens", [p["titel"] for p in groep["punten"]])

	def test_een_bron_die_faalt_breekt_de_lijst_niet(self):
		self._todo("Proef blijft staan", today())

		def stuk(w):
			raise RuntimeError("stuk")

		oud = nogtedoen.BRONNEN
		nogtedoen.BRONNEN = (("weekstaten", ("ToDo",), stuk), *[b for b in oud if b[0] == "toegewezen"])
		try:
			uit = nogtedoen.lijst()
		finally:
			nogtedoen.BRONNEN = oud
		self.assertEqual([g["sleutel"] for g in uit["groepen"]], ["toegewezen"])

	def test_gast_krijgt_niets(self):
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, nogtedoen.mijn)
