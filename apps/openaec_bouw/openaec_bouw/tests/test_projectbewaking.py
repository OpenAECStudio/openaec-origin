"""Projectbewaking: werkelijk en verplicht uit de administratie, de prognose einde werk en een vaste stand."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import projectbewaking


class TestProjectbewaking(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		self.project = frappe.get_doc({"doctype": "Project", "project_name": "Proef bewaking " + frappe.generate_hash(length=5), "company": self.bedrijf, "xyz_aanneemsom": 100000}).insert().name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _stand(self, **velden):
		return frappe.get_doc({"doctype": "Projectbewaking", "project": self.project, **velden}).insert()

	def test_alle_kostensoorten_en_de_opbrengst(self):
		s = self._stand(meerwerk=5000)
		self.assertEqual([r.kostensoort for r in s.regels], list(projectbewaking.SOORTEN))
		self.assertEqual(s.aanneemsom, 100000)
		self.assertEqual(s.opbrengst, 105000)
		self.assertEqual(s.bedrijf, self.bedrijf)

	def test_prognose_en_afwijking(self):
		s = self._stand(regels=[{"kostensoort": "Materiaal", "budget": 40000}, {"kostensoort": "Arbeid", "budget": 30000, "nog_te_besteden": 35000}])
		materiaal = next(r for r in s.regels if r.kostensoort == "Materiaal")
		arbeid = next(r for r in s.regels if r.kostensoort == "Arbeid")
		# Zonder invoer is nog te besteden wat er van het budget over is.
		self.assertEqual(materiaal.nog_te_besteden, 40000)
		self.assertEqual(materiaal.afwijking, 0)
		self.assertEqual(arbeid.prognose, 35000)
		self.assertEqual(arbeid.afwijking, -5000)
		self.assertEqual(s.budget_totaal, 70000)
		self.assertEqual(s.prognose_totaal, 75000)
		self.assertEqual(s.afwijking_totaal, -5000)
		self.assertEqual(s.resultaat_begroot, 30000)
		self.assertEqual(s.resultaat_prognose, 25000)

	def test_werkelijk_uit_de_inkoopfactuur(self):
		rekening = frappe.get_all("Account", filters={"company": self.bedrijf, "is_group": 0, "root_type": "Expense"}, fields=["name", "account_number"], limit=1)[0]
		soort = projectbewaking._soort(rekening.name, {rekening.name: rekening.account_number})
		frappe.db.sql("delete from `tabPurchase Invoice Item` where project = %s", self.project)
		# Rechtstreeks een regel: de test gaat over het optellen, niet over het boeken van een factuur.
		factuur = frappe.get_doc({"doctype": "Purchase Invoice", "name": "PBW-PROEF", "company": self.bedrijf, "posting_date": today(), "docstatus": 0})
		factuur.db_insert()
		frappe.get_doc(
			{"doctype": "Purchase Invoice Item", "parent": factuur.name, "parenttype": "Purchase Invoice", "parentfield": "items", "project": self.project, "expense_account": rekening.name, "base_net_amount": 1250, "idx": 1}
		).db_insert()
		c = projectbewaking.cijfers(self.project)
		self.assertEqual(c.werkelijk[soort], 1250)
		# Voor de factuurdatum telt hij nog niet.
		self.assertEqual(projectbewaking.cijfers(self.project, add_days(today(), -1)).werkelijk[soort], 0)

	def test_rekeningnummer_bepaalt_de_soort(self):
		nummers = {"a": "7010", "b": "7100", "c": "7200", "d": "7300", "e": "4210", "f": None}
		self.assertEqual([projectbewaking._soort(k, nummers) for k in "abcdef"], ["Materiaal", "Onderaanneming", "Inhuur", "Materieel", "Overig", "Overig"])

	def test_nieuwe_stand_neemt_het_budget_over(self):
		eerste = self._stand(peildatum=add_days(today(), -30), meerwerk=2000, regels=[{"kostensoort": "Materiaal", "budget": 40000}])
		naam = projectbewaking.nieuw(self.project)
		nieuw = frappe.get_doc("Projectbewaking", naam)
		self.assertNotEqual(naam, eerste.name)
		self.assertEqual(next(r.budget for r in nieuw.regels if r.kostensoort == "Materiaal"), 40000)
		self.assertEqual(nieuw.meerwerk, 2000)
		self.assertEqual(projectbewaking.stand(self.project)["name"], naam)

	def test_vastgesteld_verandert_niet_meer(self):
		s = self._stand()
		s.status = "Vastgesteld"
		s.save()
		s.toelichting = "Nog iets"
		self.assertRaises(frappe.ValidationError, s.save)

	def test_dubbele_kostensoort_mag_niet(self):
		self.assertRaises(frappe.ValidationError, self._stand, regels=[{"kostensoort": "Materiaal"}, {"kostensoort": "Materiaal"}])
