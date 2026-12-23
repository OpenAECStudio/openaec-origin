"""Inhoudingen en bankgaranties: het voorstel op de verkoopfactuur tot het maximum, vrijgeven, de garantie die
verloopt met een melding vooraf, en het overzicht per project."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from openaec_bouw import inhoudingen, nogtedoen
from openaec_bouw.tests import test_bank


class TestInhoudingen(IntegrationTestCase):
	_artikel = test_bank.TestBank._artikel

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		inhoudingen.na_migratie()
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		self.klant = frappe.get_doc({"doctype": "Customer", "customer_name": "Proefopdrachtgever " + frappe.generate_hash(length=5)}).insert().name
		self.project = self._project(xyz_inhouding_percentage=5, xyz_inhouding_vrijval=add_days(today(), 20))

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _project(self, **velden):
		return frappe.get_doc({"doctype": "Project", "project_name": "Proef inhouding " + frappe.generate_hash(length=5), "company": self.bedrijf, **velden}).insert().name

	def _factuur(self, bedrag=10000, **velden):
		return frappe.get_doc(
			{"doctype": "Sales Invoice", "company": self.bedrijf, "customer": self.klant, "posting_date": today(), "due_date": add_days(today(), 30), "project": self.project,
			 "items": [{"item_code": self._artikel(), "qty": 1, "rate": bedrag}], **velden}
		).insert()

	def _inkoop(self, bedrag, **velden):
		# Rechtstreeks een rij: het overzicht telt de velden op de factuur, het boeken van een inkoopfactuur is hier niet aan de orde.
		doc = frappe.get_doc({"doctype": "Purchase Invoice", "name": "INH-PROEF-" + frappe.generate_hash(length=6), "company": self.bedrijf, "posting_date": today(), "project": self.project, "xyz_inhouding_bedrag": bedrag, "docstatus": 0, **velden})
		doc.db_insert()
		return doc

	def _garantie(self, **velden):
		return frappe.get_doc(
			{"doctype": "Bankgarantie", "bedrijf": self.bedrijf, "soort": "Bankgarantie", "richting": "Afgegeven aan opdrachtgever", "partij_soort": "Customer", "partij": self.klant, "project": self.project,
			 "garantienummer": "PROEF-" + frappe.generate_hash(length=6), "bedrag": 50000, "ingangsdatum": add_days(today(), -100), "einddatum": add_days(today(), 200), "status": "Lopend", **velden}
		).insert()

	def test_velden_staan_in_de_laag(self):
		for doctype, velden in inhoudingen.VELDEN.items():
			for veld in velden:
				self.assertTrue(frappe.get_meta(doctype).has_field(veld["fieldname"]), f"{doctype}.{veld['fieldname']}")
		self.assertTrue(frappe.get_meta("Sales Invoice").get_field("xyz_inhouding_vrijgegeven").allow_on_submit)

	def test_voorstel_uit_het_percentage(self):
		factuur = self._factuur(10000)
		self.assertEqual(factuur.xyz_inhouding_bedrag, flt2(factuur.net_total * 0.05))
		# Zonder percentage op het project geen voorstel; zonder project ook niet.
		self.project = self._project()
		self.assertFalse(self._factuur(10000).xyz_inhouding_bedrag)
		self.assertFalse(self._factuur(10000, project=None).xyz_inhouding_bedrag)

	def test_tot_het_maximum_van_het_project(self):
		frappe.db.set_value("Project", self.project, "xyz_inhouding_maximum", 700)
		self.assertEqual(self._factuur(10000).xyz_inhouding_bedrag, 500)
		self.assertEqual(self._factuur(10000).xyz_inhouding_bedrag, 200)
		self.assertEqual(self._factuur(10000).xyz_inhouding_bedrag, 0)

	def test_eigen_bedrag_blijft(self):
		factuur = self._factuur(10000, xyz_inhouding_bedrag=123.45)
		self.assertEqual(factuur.xyz_inhouding_bedrag, 123.45)
		# Wie het voorstel daarna op nul zet, houdt nul.
		factuur.xyz_inhouding_bedrag = 0
		factuur.save()
		self.assertEqual(factuur.xyz_inhouding_bedrag, 0)
		factuur.xyz_inhouding_bedrag = -1
		self.assertRaises(frappe.ValidationError, factuur.save)

	def test_vrijgeven_zet_de_datum(self):
		factuur = self._factuur(10000)
		factuur.xyz_inhouding_vrijgegeven = 1
		factuur.save()
		self.assertEqual(getdate(factuur.xyz_inhouding_vrijgegeven_op), getdate(today()))
		factuur.xyz_inhouding_vrijgegeven = 0
		factuur.save()
		self.assertIsNone(factuur.xyz_inhouding_vrijgegeven_op)
		# Niets ingehouden is niets vrij te geven.
		factuur.xyz_inhouding_bedrag = 0
		factuur.xyz_inhouding_vrijgegeven = 1
		self.assertRaises(frappe.ValidationError, factuur.save)

	def test_garantie_partij_en_kosten(self):
		g = self._garantie(provisie=1.5)
		self.assertEqual(g.partij_naam, frappe.db.get_value("Customer", self.klant, "customer_name"))
		# Een partij die geen klant of leverancier is, staat er met alleen haar naam.
		self.assertEqual(self._garantie(partij_soort=None, partij=None, partij_naam="Een gemeente").partij_naam, "Een gemeente")
		self.assertRaises(frappe.ValidationError, self._garantie, partij_soort=None, partij=None)
		self.assertEqual(g.kosten_per_jaar, 750)
		self.assertTrue(g.name.startswith("BG-"))
		self.assertRaises(frappe.ValidationError, self._garantie, einddatum=None)
		# Tot de oplevering hoeft er geen einddatum te zijn.
		self.assertFalse(self._garantie(einddatum=None, looptijd="Tot de oplevering").einddatum)
		self.assertRaises(frappe.ValidationError, self._garantie, bedrag=0)

	def test_dagelijks_verlopen_en_melding_vooraf(self):
		voorbij = self._garantie(ingangsdatum=add_days(today(), -400), einddatum=add_days(today(), -1))
		straks = self._garantie(einddatum=add_days(today(), 30))
		later = self._garantie(einddatum=add_days(today(), 31))
		open_einde = self._garantie(einddatum=None, looptijd="Tot het einde van de onderhoudstermijn")
		verwacht = self._garantie(einddatum=add_days(today(), -3), looptijd="Tot de oplevering")  # een verwachting, geen einde
		uit = inhoudingen.dagelijks()
		self.assertGreaterEqual(uit["verlopen"], 1)
		self.assertEqual(frappe.db.get_value("Bankgarantie", voorbij.name, "status"), "Verlopen")
		self.assertEqual([frappe.db.get_value("Bankgarantie", g.name, "status") for g in (straks, later, open_einde, verwacht)], ["Lopend"] * 4)
		self.assertTrue(frappe.db.exists("Notification Log", {"for_user": "Administrator", "document_type": "Bankgarantie", "document_name": straks.name}))
		self.assertFalse(frappe.db.exists("Notification Log", {"document_type": "Bankgarantie", "document_name": later.name}))
		# In de lijst nog te doen: de garantie die binnen 30 dagen afloopt, en de inhouding die vrijvalt.
		self._factuur(10000)
		groep = next(g for g in nogtedoen.lijst()["groepen"] if g["sleutel"] == "garanties")
		routes = [p["route"] for p in groep["punten"]]
		self.assertIn(f"/desk/bankgarantie/{straks.name}", routes)
		self.assertNotIn(f"/desk/bankgarantie/{later.name}", routes)
		self.assertNotIn(f"/desk/bankgarantie/{open_einde.name}", routes)
		self.assertIn(f"/desk/project/{self.project}", routes)

	def test_overzicht_per_project(self):
		open_ = self._factuur(10000)
		vrij = self._factuur(20000)
		vrij.xyz_inhouding_vrijgegeven = 1
		vrij.save()
		self._inkoop(300)
		self._inkoop(120, xyz_inhouding_vrijgegeven=1)
		garantie = self._garantie()
		self._garantie(status="Vrijgegeven")
		uit = inhoudingen.overzicht(project=self.project)
		self.assertEqual(len(uit["projecten"]), 1)
		p = uit["projecten"][0]
		self.assertEqual((p["te_ontvangen"], p["vrijgegeven_ontvangen"]), (open_.xyz_inhouding_bedrag, vrij.xyz_inhouding_bedrag))
		self.assertEqual((p["te_betalen"], p["vrijgegeven_betaald"]), (300, 120))
		self.assertEqual((p["percentage"], getdate(p["vrijval"])), (5, getdate(add_days(today(), 20))))
		self.assertEqual([g.name for g in p["garanties"]], [garantie.name])
		self.assertEqual(uit["totaal"]["garanties_afgegeven"], 50000)
		# Wat vervalt wanneer: de twee inhoudingen op de datum van vrijval, daarna de garantie.
		self.assertEqual([(getdate(r["datum"]), r["bedrag"]) for r in uit["vervalt"]], [(getdate(add_days(today(), 20)), open_.xyz_inhouding_bedrag), (getdate(add_days(today(), 20)), 300), (getdate(add_days(today(), 200)), 50000)])
		# Over het hele bedrijf zit het project erbij.
		self.assertIn(self.project, [r["project"] for r in inhoudingen.overzicht(bedrijf=self.bedrijf)["projecten"]])


def flt2(waarde) -> float:
	return frappe.utils.flt(waarde, 2)
