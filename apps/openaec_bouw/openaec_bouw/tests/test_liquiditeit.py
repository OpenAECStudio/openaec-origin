"""Liquiditeitsprognose: de weken en het saldo (zonder database), en de posten van een bedrijf uit de administratie."""

import datetime

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from openaec_bouw import boekhouding, liquiditeit
from openaec_bouw.tests import test_bank

MAANDAG = datetime.date(2026, 3, 2)


class TestPrognose(IntegrationTestCase):
	"""Het rekenwerk: `prognose` leest niets uit de database."""

	def test_weken_en_saldo(self):
		posten = [
			{"datum": "2026-03-04", "bedrag": 1000, "soort": "ontvangen"},
			{"datum": "2026-03-08", "bedrag": 250.555, "soort": "betalen"},
			{"datum": "2026-03-09", "bedrag": 400, "soort": "lonen"},
			{"datum": "2026-03-20", "bedrag": 100, "soort": "btw"},
		]
		rijen = liquiditeit.prognose(posten, beginsaldo=500, start="2026-03-05", weken=3)
		self.assertEqual([(r["van"], r["tot"]) for r in rijen], [(MAANDAG + datetime.timedelta(weeks=i), MAANDAG + datetime.timedelta(weeks=i, days=6)) for i in range(3)])
		self.assertEqual(rijen[0]["week"], "2026-10")
		self.assertEqual([(r["begin"], r["ontvangen"], r["betalen"], r["lonen"], r["btw"], r["eind"]) for r in rijen], [(500, 1000, 250.56, 0, 0, 1249.44), (1249.44, 0, 0, 400, 0, 849.44), (849.44, 0, 0, 0, 100, 749.44)])

	def test_over_de_vervaldatum_in_de_eerste_week(self):
		posten = [
			{"datum": "2025-11-01", "bedrag": 300, "soort": "ontvangen"},
			{"datum": "2026-02-27", "bedrag": 50, "soort": "betalen"},
			{"datum": "2026-03-16", "bedrag": 999, "soort": "ontvangen"},  # na de laatste week
		]
		rijen = liquiditeit.prognose(posten, start=MAANDAG, weken=2)
		self.assertEqual((rijen[0]["ontvangen"], rijen[0]["betalen"], rijen[0]["eind"]), (300, 50, 250))
		self.assertEqual((rijen[1]["ontvangen"], rijen[1]["eind"]), (0, 250))

	def test_negatief_bedrag_en_onbekende_soort(self):
		# Een creditnota bij de te ontvangen facturen en een teruggave van btw draaien de richting om.
		rijen = liquiditeit.prognose([{"datum": MAANDAG, "bedrag": -200, "soort": "ontvangen"}, {"datum": MAANDAG, "bedrag": -75, "soort": "btw"}], beginsaldo=1000, start=MAANDAG, weken=1)
		self.assertEqual(rijen[0]["eind"], 875)
		self.assertEqual(len(liquiditeit.prognose([], weken=0)), 1)
		self.assertEqual(len(liquiditeit.prognose([])), liquiditeit.WEKEN)
		self.assertRaises(ValueError, liquiditeit.prognose, [{"datum": MAANDAG, "bedrag": 1, "soort": "iets"}])

	def test_loondagen_en_btw_dagen(self):
		self.assertEqual(liquiditeit.loondagen("2026-12-21", "2027-03-21"), [datetime.date(2026, 12, 25), datetime.date(2027, 1, 25), datetime.date(2027, 2, 25)])
		# De 25e van de maand waarin de prognose begint is al voorbij.
		self.assertEqual(liquiditeit.loondagen("2026-12-28", "2027-01-24"), [])
		self.assertEqual(liquiditeit.btw_dagen("2026-12-21", "2027-05-01"), [datetime.date(2027, 1, 31), datetime.date(2027, 4, 30)])
		self.assertEqual(liquiditeit.btw_dagen("2026-02-01", "2026-04-29"), [])
		self.assertEqual(liquiditeit.maandag("2026-12-23"), datetime.date(2026, 12, 21))


class TestLiquiditeit(IntegrationTestCase):
	"""De posten van een bedrijf: een eigen bedrijf met het Nederlandse rekeningschema, zodat er verder niets openstaat."""

	_bedrijf, _artikel, _verkoop = test_bank.TestBank._bedrijf, test_bank.TestBank._artikel, test_bank.TestBank._verkoop

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		boekhouding.zorg_voor_velden()
		self.bedrijf = self._bedrijf()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _week(self, uit, datum):
		return next(r for r in uit["weken"] if r["van"] <= getdate(datum) <= r["tot"])

	def test_leeg_bedrijf(self):
		uit = liquiditeit.voor_bedrijf(self.bedrijf.name)
		self.assertEqual((len(uit["weken"]), uit["beginsaldo"], uit["laagste"]), (13, 0, 0))
		self.assertEqual(len(uit["opmerkingen"]), 2)  # niets op de bank, geen lonen
		self.assertEqual(uit["weken"][0]["van"], liquiditeit.maandag())

	def test_verkoopfactuur_op_de_vervaldatum_en_concepten(self):
		geboekt = self._verkoop(self.bedrijf, 1000)
		self.assertEqual((geboekt.docstatus, geboekt.outstanding_amount), (1, 1210))
		concept = frappe.copy_doc(geboekt)
		concept.docstatus = 0
		concept.insert()
		self.assertEqual((concept.docstatus, concept.base_grand_total), (0, 1210))
		uit = liquiditeit.voor_bedrijf(self.bedrijf.name)
		self.assertEqual(self._week(uit, add_days(today(), 30))["ontvangen"], geboekt.outstanding_amount)
		self.assertEqual(sum(r["ontvangen"] for r in uit["weken"]), geboekt.outstanding_amount)
		self.assertEqual(uit["weken"][-1]["eind"], geboekt.outstanding_amount)
		met = liquiditeit.voor_bedrijf(self.bedrijf.name, met_concepten=1)
		self.assertEqual(sum(r["ontvangen"] for r in met["weken"]), geboekt.outstanding_amount + concept.base_grand_total)
		# Over de vervaldatum: in de eerste week.
		frappe.db.set_value("Sales Invoice", geboekt.name, "due_date", add_days(today(), -40))
		self.assertEqual(liquiditeit.voor_bedrijf(self.bedrijf.name)["weken"][0]["ontvangen"], geboekt.outstanding_amount)

	def test_inkoopfactuur_te_betalen(self):
		# Rechtstreeks een geboekte rij: de prognose leest het openstaande bedrag en de vervaldatum.
		frappe.get_doc(
			{"doctype": "Purchase Invoice", "name": "LIQ-PROEF-" + frappe.generate_hash(length=6), "company": self.bedrijf.name, "posting_date": today(), "due_date": add_days(today(), 10),
			 "outstanding_amount": 800, "base_grand_total": 800, "conversion_rate": 1, "party_account_currency": "EUR", "docstatus": 1}
		).db_insert()
		uit = liquiditeit.voor_bedrijf(self.bedrijf.name, weken=4)
		self.assertEqual(len(uit["weken"]), 4)
		self.assertEqual(self._week(uit, add_days(today(), 10))["betalen"], 800)
		self.assertEqual((uit["weken"][-1]["eind"], uit["laagste"]), (-800, -800))

	def test_btw_alleen_voor_een_nederlands_bedrijf(self):
		frappe.get_doc({"doctype": "Btw-aangifte", "name": "LIQ-BTW-" + frappe.generate_hash(length=6), "bedrijf": self.bedrijf.name, "tijdvak": "Kwartaal", "van": "2026-07-01", "tot": "2026-09-30", "te_betalen": 4200, "docstatus": 0}).db_insert()
		start, eind = datetime.date(2026, 12, 21), datetime.date(2027, 3, 21)
		self.assertEqual(liquiditeit._btw(self.bedrijf.name, start, eind), [{"datum": datetime.date(2027, 1, 31), "bedrag": 4200, "soort": "btw"}])
		frappe.db.set_value("Company", self.bedrijf.name, "country", "Belgium")
		self.assertEqual(liquiditeit._btw(self.bedrijf.name, start, eind), [])

	def test_rapport(self):
		from openaec_bouw.openaec_bouw.report.liquiditeitsprognose import liquiditeitsprognose

		kolommen, rijen, melding, grafiek = liquiditeitsprognose.execute({"company": self.bedrijf.name, "weken": 6, "met_concepten": 1})
		self.assertEqual([k["fieldname"] for k in kolommen], ["week", "van", "tot", "begin", "ontvangen", "betalen", "lonen", "btw", "eind"])
		self.assertEqual(len(rijen), 6)
		self.assertEqual(len(grafiek["data"]["labels"]), 6)
		self.assertIn("beginsaldo is 0", melding)
		self.assertRaises(frappe.ValidationError, liquiditeitsprognose.execute, {})
