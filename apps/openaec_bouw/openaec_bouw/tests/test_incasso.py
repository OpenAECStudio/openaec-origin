"""Incasso: de machtiging bij de klant, de batch, het bestand voor de bank, de betalingen en een storno."""

from xml.etree import ElementTree as ET

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import bedrijfsinstellingen, boekhouding, incasso, profiel
from openaec_bouw.tests import test_bank

KLANT_IBAN = "NL44RABO0123456789"
P = {"p": incasso.NS}


class TestIncasso(IntegrationTestCase):
	_bedrijf, _artikel = test_bank.TestBank._bedrijf, test_bank.TestBank._artikel

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		boekhouding.zorg_voor_velden()
		incasso.na_migratie()
		self.bedrijf = self._bedrijf()
		bedrijfsinstellingen.voor(self.bedrijf.name)
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf.name, "incassant_id", "NL00ZZZ123456780000")

	def tearDown(self):
		profiel.draai_terug()

	def _klant(self, **extra):
		return frappe.get_doc(
			{"doctype": "Customer", "customer_name": "Incassoklant " + frappe.generate_hash(length=5), "xyz_incasso": 1, "xyz_incasso_iban": "nl44 rabo 0123 4567 89", "xyz_mandaat_datum": add_days(today(), -30), **extra}
		).insert()

	def _factuur(self, klant, bedrag=121):
		doc = frappe.get_doc(
			{"doctype": "Sales Invoice", "company": self.bedrijf.name, "customer": klant, "posting_date": today(), "due_date": add_days(today(), 14), "currency": "EUR", "conversion_rate": 1, "items": [{"item_code": self._artikel(), "qty": 1, "rate": bedrag}]}
		).insert()
		doc.submit()
		return doc

	def _batch(self):
		uit = incasso.maak_batch(self.bedrijf.name, self.bedrijf.bank, add_days(today(), 3))
		return frappe.get_doc("Incassobatch", uit["naam"])

	def test_machtiging_bij_de_klant(self):
		klant = self._klant()
		self.assertEqual(klant.xyz_incasso_iban, KLANT_IBAN)
		self.assertTrue(klant.xyz_mandaat.startswith("M"))
		self.assertRaises(frappe.ValidationError, self._klant, xyz_incasso_iban="NL00FOUT0000000000")
		self.assertRaises(frappe.ValidationError, self._klant, xyz_mandaat_datum=None)

	def test_batch_met_wat_er_te_innen_is(self):
		klant, zonder = self._klant(), frappe.get_doc({"doctype": "Customer", "customer_name": "Zonder machtiging " + frappe.generate_hash(length=5)}).insert()
		f1, f2 = self._factuur(klant.name), self._factuur(klant.name, 50)
		self._factuur(zonder.name)
		batch = self._batch()
		self.assertEqual(sorted(r.factuur for r in batch.regels), sorted([f1.name, f2.name]))
		self.assertEqual((batch.aantal, batch.totaal, batch.status), (2, 171, "Concept"))
		self.assertEqual(batch.regels[0].volgorde, "Eerste")
		self.assertEqual(frappe.db.get_value("Sales Invoice", f1.name, "xyz_incassobatch"), batch.name)
		# Wat in een batch zit, komt niet in een tweede.
		self.assertRaises(frappe.ValidationError, self._batch)
		# Een regel eruit halen maakt de factuur weer vrij.
		batch.remove(next(r for r in batch.regels if r.factuur == f2.name))
		batch.save()
		self.assertFalse(frappe.db.get_value("Sales Invoice", f2.name, "xyz_incassobatch"))

	def test_bestand_voor_de_bank(self):
		klant = self._klant()
		factuur = self._factuur(klant.name)
		batch = self._batch()
		uit = incasso.bestand(batch.name)
		wortel = ET.fromstring(uit["inhoud"].encode())
		self.assertEqual(wortel.findtext("p:CstmrDrctDbtInitn/p:GrpHdr/p:NbOfTxs", namespaces=P), "1")
		self.assertEqual(wortel.findtext("p:CstmrDrctDbtInitn/p:GrpHdr/p:CtrlSum", namespaces=P), "121.00")
		blok = wortel.find("p:CstmrDrctDbtInitn/p:PmtInf", P)
		self.assertEqual((blok.findtext("p:PmtMtd", namespaces=P), blok.findtext("p:PmtTpInf/p:LclInstrm/p:Cd", namespaces=P), blok.findtext("p:PmtTpInf/p:SeqTp", namespaces=P)), ("DD", "CORE", "FRST"))
		self.assertEqual(blok.findtext("p:CdtrSchmeId/p:Id/p:PrvtId/p:Othr/p:Id", namespaces=P), "NL00ZZZ123456780000")
		tx = blok.find("p:DrctDbtTxInf", P)
		self.assertEqual(tx.findtext("p:PmtId/p:EndToEndId", namespaces=P), factuur.name)
		self.assertEqual(tx.findtext("p:DrctDbtTx/p:MndtRltdInf/p:MndtId", namespaces=P), klant.xyz_mandaat)
		self.assertEqual(tx.findtext("p:DbtrAcct/p:Id/p:IBAN", namespaces=P), KLANT_IBAN)
		batch.reload()
		self.assertEqual(batch.status, "Aangeboden")
		# De volgende keer is het een vervolgincasso.
		self.assertEqual(frappe.db.get_value("Customer", klant.name, "xyz_mandaat_gebruikt"), 1)
		self.assertEqual(incasso._volgorde(frappe.get_doc("Customer", klant.name)), "Vervolg")

	def test_zonder_incassant_id_geen_bestand(self):
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf.name, "incassant_id", None)
		self._factuur(self._klant().name)
		self.assertRaises(frappe.ValidationError, incasso.bestand, self._batch().name)

	def test_verwerken_en_storneren(self):
		klant = self._klant()
		factuur = self._factuur(klant.name)
		batch = self._batch()
		self.assertRaises(frappe.ValidationError, incasso.verwerk, batch.name)
		incasso.bestand(batch.name)
		self.assertEqual(incasso.verwerk(batch.name)["geboekt"], 1)
		self.assertEqual(frappe.db.get_value("Sales Invoice", factuur.name, "outstanding_amount"), 0)
		batch.reload()
		self.assertEqual((batch.status, batch.regels[0].status), ("Verwerkt", "Geïnd"))
		incasso.storneer(batch.name, factuur.name, "Onvoldoende saldo")
		batch.reload()
		self.assertEqual((batch.regels[0].status, batch.totaal), ("Gestorneerd", 0))
		self.assertEqual(frappe.db.get_value("Sales Invoice", factuur.name, "outstanding_amount"), 121)
		# De factuur kan weer in een volgende batch.
		self.assertEqual([r.factuur for r in self._batch().regels], [factuur.name])

	def test_eenmalige_machtiging_geldt_voor_een_incasso(self):
		klant = self._klant(xyz_mandaat_soort="Eenmalig")
		self._factuur(klant.name)
		self._factuur(klant.name, 50)
		regels = incasso.te_innen(self.bedrijf.name)
		self.assertEqual((len(regels), regels[0].volgorde), (1, "Eenmalig"))

	def test_vervallen_maakt_de_facturen_vrij(self):
		factuur = self._factuur(self._klant().name)
		batch = self._batch()
		incasso.vervalt(batch.name)
		self.assertFalse(frappe.db.get_value("Sales Invoice", factuur.name, "xyz_incassobatch"))
		self.assertEqual(frappe.db.get_value("Incassobatch", batch.name, "status"), "Vervallen")
