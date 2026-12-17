"""Concern: de groep, de interne relaties, de tegenfactuur, de onderlinge posities en de consolidatie."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import bedrijfsinstellingen, boekhouding, concern, profiel
from openaec_bouw.tests import test_bank


class TestConcern(IntegrationTestCase):
	_bedrijf, _artikel = test_bank.TestBank._bedrijf, test_bank.TestBank._artikel

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		boekhouding.zorg_voor_velden()
		self.holding, self.dochter = self._bedrijf(), self._bedrijf()
		frappe.db.set_value("Company", self.dochter.name, "parent_company", self.holding.name)
		frappe.db.set_value("Company", self.holding.name, "is_group", 1)
		concern.richt_in(self.holding.name)

	def tearDown(self):
		profiel.draai_terug()

	def _verkoop(self, bedrag=1000, boek=True):
		sjabloon = f"BTW 21% - {self.holding.abbr}"
		doc = frappe.get_doc(
			{
				"doctype": "Sales Invoice",
				"company": self.holding.name,
				"customer": concern._interne("Customer", self.dochter.name),
				"posting_date": today(),
				"due_date": add_days(today(), 30),
				"currency": "EUR",
				"conversion_rate": 1,
				"taxes_and_charges": sjabloon,
				"taxes": [{k: v for k, v in r.items() if k != "name"} for r in frappe.get_doc("Sales Taxes and Charges Template", sjabloon).as_dict()["taxes"]],
				"items": [{"item_code": self._artikel(), "qty": 1, "rate": bedrag}],
			}
		).insert()
		if boek:
			doc.submit()
		return doc

	def test_groep_en_interne_relaties(self):
		self.assertEqual(concern.groep(self.dochter.name), [self.holding.name, self.dochter.name])
		self.assertEqual(concern.moeder(self.dochter.name), self.holding.name)
		self.assertIn(self.holding.name, [g["moeder"] for g in concern.groepen()])
		for lid in (self.holding.name, self.dochter.name):
			self.assertTrue(concern._interne("Customer", lid))
			self.assertTrue(concern._interne("Supplier", lid))
		# Nog een keer inrichten maakt niets dubbel.
		self.assertEqual(concern.richt_in(self.dochter.name)["gemaakt"], 0)

	def test_tegenfactuur_staat_klaar_bij_het_boeken(self):
		verkoop = self._verkoop()
		tegen = frappe.get_doc("Purchase Invoice", {"inter_company_invoice_reference": verkoop.name})
		self.assertEqual((tegen.company, tegen.docstatus, tegen.bill_no), (self.dochter.name, 0, verkoop.name))
		self.assertEqual(tegen.supplier, concern._interne("Supplier", self.holding.name))
		self.assertEqual((tegen.net_total, tegen.grand_total), (1000, 1210))
		# Nog een keer vragen geeft dezelfde.
		self.assertEqual(concern.tegenfactuur(verkoop.name), tegen.name)

	def test_uitgezet_bij_het_bedrijf(self):
		bedrijfsinstellingen.voor(self.holding.name)
		frappe.db.set_value("Bedrijfsinstellingen", self.holding.name, "concern_tegenfactuur", 0)
		verkoop = self._verkoop()
		self.assertFalse(frappe.db.exists("Purchase Invoice", {"inter_company_invoice_reference": verkoop.name}))
		self.assertTrue(concern.tegenfactuur(verkoop.name))

	def test_onderlinge_posities_en_consolidatie(self):
		verkoop = self._verkoop()
		uit = concern.onderling(self.holding.name)
		paar = uit["paren"][0]
		self.assertEqual((paar.van, paar.aan, paar.gefactureerd, paar.geboekt, paar.verschil), (self.holding.name, self.dochter.name, 1000, 0, 1000))
		self.assertEqual([o["factuur"] for o in uit["ontbreekt"]], [verkoop.name])
		c = concern.consolidatie(self.holding.name)
		self.assertEqual(c["aansluitverschil"], 1000)
		self.assertEqual(c["som"]["omzet"], 1000)

		frappe.get_doc("Purchase Invoice", {"inter_company_invoice_reference": verkoop.name}).submit()
		uit = concern.onderling(self.holding.name)
		self.assertEqual((uit["paren"][0].verschil, uit["paren"][0].verschil_open, uit["ontbreekt"]), (0, 0, []))
		c = concern.consolidatie(self.holding.name)
		self.assertEqual(c["aansluitverschil"], 0)
		self.assertEqual((c["som"]["omzet"], c["som"]["kosten"]), (1000, 1000))
		# Wat onderling is, valt weg: de groep heeft aan zichzelf niets verdiend.
		self.assertEqual((c["geconsolideerd"]["omzet"], c["geconsolideerd"]["kosten"], c["geconsolideerd"]["resultaat"]), (0, 0, 0))
		self.assertEqual(c["eliminatie"]["activa"], -1210)
		self.assertEqual(c["eliminatie"]["schulden"], -1210)

	def test_gewone_klant_krijgt_geen_tegenfactuur(self):
		klant = frappe.get_doc({"doctype": "Customer", "customer_name": "Gewone klant " + frappe.generate_hash(length=5)}).insert()
		doc = frappe.get_doc({"doctype": "Sales Invoice", "company": self.holding.name, "customer": klant.name, "posting_date": today(), "due_date": add_days(today(), 30), "currency": "EUR", "conversion_rate": 1, "items": [{"item_code": self._artikel(), "qty": 1, "rate": 100}]}).insert()
		doc.submit()
		self.assertRaises(frappe.ValidationError, concern.tegenfactuur, doc.name)
