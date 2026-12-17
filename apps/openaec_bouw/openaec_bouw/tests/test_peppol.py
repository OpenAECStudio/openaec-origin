"""Peppol: het ID, klaarzetten, wat er ontbreekt zonder toegangspunt, versturen en ontvangen."""

import base64
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import bedrijfsinstellingen, boekhouding, peppol, profiel, ubl
from openaec_bouw.tests import test_bank


class TestPeppol(IntegrationTestCase):
	_bedrijf, _artikel, _verkoop, _leverancier = test_bank.TestBank._bedrijf, test_bank.TestBank._artikel, test_bank.TestBank._verkoop, test_bank.TestBank._leverancier

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		boekhouding.zorg_voor_velden()
		peppol.na_migratie()
		self.bedrijf = self._bedrijf()
		frappe.db.set_value("Customer", "Bouwprofiel test Customer", {"xyz_peppol_id": None, "tax_id": None}) if frappe.db.exists("Customer", "Bouwprofiel test Customer") else None

	def tearDown(self):
		frappe.set_user("Administrator")
		profiel.draai_terug()

	def _richt_in(self, dienst="https://toegangspunt.voorbeeld.test/api"):
		inst = bedrijfsinstellingen.voor(self.bedrijf.name)
		inst.update({"peppol_id": "0106:12345678", "peppol_dienst": dienst, "peppol_sleutel": "geheim-van-de-proef"})
		inst.save()

	def test_id(self):
		for goed in ("0106:12345678", "9944:NL123456789B01", " 0106 : 12345678 ", "0190:00000001234567890000", "0007:5567321707"):
			self.assertTrue(peppol.id_klopt(goed), goed)
		for fout in ("12345678", "0106:1234", "9944:123456789", "kvk:12345678", "", None):
			self.assertFalse(peppol.id_klopt(fout), fout)

	def test_klaarzetten_en_wat_ontbreekt(self):
		factuur = self._verkoop(self.bedrijf)
		self.assertRaises(frappe.ValidationError, peppol.zet_klaar, factuur.name)  # de klant heeft geen ID en geen btw-nummer
		frappe.db.set_value("Customer", factuur.customer, "xyz_peppol_id", "0106:87654321")
		naam = peppol.zet_klaar(factuur.name)
		bericht = frappe.get_doc("Peppolbericht", naam)
		self.assertEqual((bericht.status, bericht.tegenpartij, bericht.richting), ("Klaar", "0106:87654321", "Uitgaand"))
		self.assertTrue(bericht.bestand)
		self.assertEqual(peppol.zet_klaar(factuur.name), naam)
		stand = peppol.stand(self.bedrijf.name)
		self.assertFalse(stand["klaar"])
		self.assertEqual(len(stand["ontbreekt"]), 2)
		self.assertRaises(frappe.ValidationError, peppol.verstuur, naam)
		self.assertEqual(frappe.db.get_value("Peppolbericht", naam, "status"), "Klaar")

	def test_versturen_via_het_toegangspunt(self):
		self._richt_in()
		factuur = self._verkoop(self.bedrijf)
		frappe.db.set_value("Customer", factuur.customer, "xyz_peppol_id", "0106:87654321")
		naam = peppol.zet_klaar(factuur.name)
		antwoord = MagicMock()
		antwoord.json.return_value = {"id": "AP-123"}
		with patch("requests.post", return_value=antwoord) as post:
			self.assertEqual(peppol.verstuur(naam), "Verzonden")
		adres, opties = post.call_args[0][0], post.call_args[1]
		self.assertEqual(adres, "https://toegangspunt.voorbeeld.test/api/verzenden")
		self.assertEqual((opties["json"]["afzender"], opties["json"]["ontvanger"], opties["json"]["kenmerk"]), ("0106:12345678", "0106:87654321", factuur.name))
		self.assertIn(b"<cbc:ID>" + factuur.name.encode(), base64.b64decode(opties["json"]["document"]))
		self.assertEqual(opties["headers"]["Authorization"], "Bearer geheim-van-de-proef")
		self.assertEqual(frappe.db.get_value("Peppolbericht", naam, ["status", "kenmerk"]), ("Verzonden", "AP-123"))
		self.assertRaises(frappe.ValidationError, peppol.verstuur, naam)

	def test_mislukt_blijft_te_versturen(self):
		self._richt_in()
		factuur = self._verkoop(self.bedrijf)
		frappe.db.set_value("Customer", factuur.customer, "xyz_peppol_id", "0106:87654321")
		naam = peppol.zet_klaar(factuur.name)
		with patch("requests.post", side_effect=RuntimeError("geen verbinding")):
			self.assertEqual(peppol.verstuur(naam), "Mislukt")
		self.assertIn("geen verbinding", frappe.db.get_value("Peppolbericht", naam, "melding"))

	def test_http_wordt_niet_gebruikt(self):
		self._richt_in("http://toegangspunt.voorbeeld.test")
		self.assertFalse(peppol.stand(self.bedrijf.name)["klaar"])

	def test_ontvangen(self):
		self._richt_in()
		verkoper = self._bedrijf()
		document = base64.b64encode(ubl.maak(self._verkoop(verkoper).name)).decode()
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, peppol.ontvang, "0106:12345678", document, sleutel="fout")
		self.assertRaises(frappe.PermissionError, peppol.ontvang, "0106:99999999", document, sleutel="geheim-van-de-proef")
		# De leverancier is nog niet bekend: het bericht blijft staan met de reden.
		uit = peppol.ontvang("0106:12345678", document, afzender="0106:11112222", sleutel="geheim-van-de-proef")
		self.assertEqual(frappe.session.user, "Guest")
		frappe.set_user("Administrator")
		bericht = frappe.get_doc("Peppolbericht", uit["bericht"])
		self.assertEqual((bericht.status, bericht.richting, bericht.bedrijf), ("Ontvangen", "Inkomend", self.bedrijf.name))
		self.assertIn("staat er nog niet in", bericht.melding)
		frappe.get_doc({"doctype": "Supplier", "supplier_name": verkoper.name, "tax_id": "NL123456789B01"}).insert()
		factuur = peppol.lees_opnieuw(bericht.name)
		self.assertEqual(frappe.db.get_value("Purchase Invoice", factuur, ["company", "docstatus"]), (self.bedrijf.name, 0))
		self.assertEqual(frappe.db.get_value("Peppolbericht", bericht.name, "status"), "Ingelezen")
