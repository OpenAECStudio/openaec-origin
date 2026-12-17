"""Koppeling met een boekhoudpakket: de dataset uit het grootboek, de zip, en verder waar de vorige export ophield."""

import io
import zipfile

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import boekhoudpakket, boekhouding, profiel
from openaec_bouw.tests import test_bank


class TestBoekhoudpakket(IntegrationTestCase):
	_bedrijf, _artikel, _verkoop = test_bank.TestBank._bedrijf, test_bank.TestBank._artikel, test_bank.TestBank._verkoop

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		boekhouding.zorg_voor_velden()
		self.bedrijf = self._bedrijf()
		self.factuur = self._verkoop(self.bedrijf)

	def tearDown(self):
		profiel.draai_terug()

	def test_dataset(self):
		d = boekhoudpakket.dataset(self.bedrijf.name, today(), today())
		self.assertEqual((d.debet, d.credit), (1210, 1210))
		regels = [r for r in d.boekingen if r["boekstuk"] == self.factuur.name]
		self.assertEqual({r["dagboek"] for r in regels}, {"VRK"})
		debiteur = next(r for r in regels if r["relatie"])
		self.assertEqual((debiteur["debet"], debiteur["relatie"]), (1210, self.factuur.customer))
		self.assertTrue(all(r["rekening"].isdigit() for r in regels))
		self.assertTrue(any(r["rgs"] for r in regels))
		self.assertEqual([r["code"] for r in d.relaties], [self.factuur.customer])

	def test_export_gaat_verder_waar_de_vorige_ophield(self):
		koppeling = frappe.get_doc({"doctype": "Boekhoudkoppeling", "bedrijf": self.bedrijf.name, "pakket": "Exact Online"}).insert()
		self.assertRaises(frappe.ValidationError, frappe.get_doc({"doctype": "Boekhoudkoppeling", "bedrijf": self.bedrijf.name, "pakket": "Twinfield"}).insert)
		uit = boekhoudpakket.exporteer(koppeling.name, tot=today())
		self.assertEqual((uit["relaties"], uit["debet"]), (1, 1210))
		inhoud = frappe.get_doc("File", {"file_url": uit["bestand"], "attached_to_name": koppeling.name}).get_content()
		with zipfile.ZipFile(io.BytesIO(inhoud)) as z:
			self.assertEqual(sorted(z.namelist()), ["boekingen.csv", "rekeningen.csv", "relaties.csv"])
			self.assertIn(self.factuur.name, z.read("boekingen.csv").decode("utf-8-sig"))
		koppeling.reload()
		self.assertEqual(str(koppeling.geexporteerd_tot), today())
		self.assertRaises(frappe.ValidationError, boekhoudpakket.exporteer, koppeling.name, today())
		self.assertRaises(frappe.ValidationError, boekhoudpakket.exporteer, koppeling.name, add_days(today(), 1))
