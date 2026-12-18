"""KAM, de rest van het managementsysteem: CO2, V&G-plan, TRA en LMRA, auditplanning, directiebeoordeling,
leveranciers, klanten, de registers, gevaarlijke stoffen en het noodplan."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_years, today

from openaec_bouw import kam, kam_systeem


class TestKamSysteem(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _project(self):
		return frappe.get_doc({"doctype": "Project", "project_name": "Proef KAM " + frappe.generate_hash(length=5), "company": self.bedrijf}).insert()

	def _procedure(self):
		return frappe.get_doc({"doctype": "Quality Procedure", "quality_procedure_name": "Proefprocedure " + frappe.generate_hash(length=5), "xyz_bedrijf": self.bedrijf}).insert()

	def _leverancier(self):
		groep = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")
		return frappe.get_doc({"doctype": "Supplier", "supplier_name": "Proefleverancier " + frappe.generate_hash(length=5), "supplier_group": groep}).insert().name

	def test_co2_per_scope(self):
		voor = kam_systeem.footprint(self.bedrijf, today(), today())["scope"]
		diesel = frappe.get_doc({"doctype": "CO2 Emissie", "bedrijf": self.bedrijf, "bron": "Diesel", "hoeveelheid": 1000}).insert()
		self.assertEqual((diesel.scope, diesel.eenheid, diesel.factor, diesel.kg_co2), ("1", "liter", 3.256, 3256.0))
		# Een eigen factor blijft staan; wisselt de bron, dan komt de standaard van die bron.
		stroom = frappe.get_doc({"doctype": "CO2 Emissie", "bedrijf": self.bedrijf, "bron": "Elektriciteit (grijs)", "hoeveelheid": 2000, "factor": 0.4}).insert()
		self.assertEqual((stroom.scope, stroom.kg_co2), ("2", 800.0))
		stroom.bron = "Aardgas"
		stroom.save()
		self.assertEqual((stroom.scope, stroom.eenheid, stroom.factor), ("1", "m³", 2.134))
		self.assertRaises(frappe.ValidationError, frappe.get_doc({"doctype": "CO2 Emissie", "bedrijf": self.bedrijf, "bron": "Diesel", "hoeveelheid": 0}).insert)
		self.assertRaises(frappe.ValidationError, frappe.get_doc({"doctype": "CO2 Emissie", "bedrijf": self.bedrijf, "bron": "Overig", "hoeveelheid": 5, "factor": 1}).insert)
		na = kam_systeem.footprint(self.bedrijf, today(), today())
		self.assertAlmostEqual(na["scope"]["1"] - voor["1"], 7.5, places=1)  # 3,256 + 4,268 ton
		self.assertIsNotNone(kam.meet(self.bedrijf, today(), today())["waarden"]["CO2-uitstoot (ton)"])
		self.assertTrue(kam.gehaald("CO2-uitstoot (ton)", 40, "50"))  # minder is beter

	def test_vg_plan_en_kennisgeving(self):
		project = self._project()
		plan = frappe.get_doc(
			{
				"doctype": "VG Plan",
				"project": project.name,
				"mandagen": 501,
				"risicos": [{"onderwerp": "Hijsen", "waarschijnlijkheid": "1", "blootstelling": "3", "effect": "40"}],
			}
		).insert()
		self.assertEqual(plan.bedrijf, self.bedrijf)
		self.assertTrue(plan.kennisgeving_nodig)
		self.assertEqual((plan.risicos[0].score, plan.risicos[0].klasse), (120, "Maatregelen vereist"))
		self.assertIn(project.project_name, plan.titel)

		def vast(**velden):
			plan.reload()
			plan.update({"status": "Vastgesteld", **velden})
			plan.save()

		self.assertRaises(frappe.ValidationError, vast)  # geen coördinator
		self.assertRaises(frappe.ValidationError, vast, coordinator="Administrator")  # geen kennisgeving
		self.assertRaises(frappe.ValidationError, vast, coordinator="Administrator", kennisgeving_op=today())  # geen maatregel
		plan.reload()
		plan.risicos[0].maatregel = "Hijsplan"
		plan.update({"status": "Vastgesteld", "coordinator": "Administrator", "kennisgeving_op": today()})
		plan.save()
		# Een klein werk hoeft niet gemeld.
		klein = frappe.get_doc({"doctype": "VG Plan", "project": project.name, "fase": "Ontwerp", "mandagen": 80, "werkdagen": 40, "max_personen": 6}).insert()
		self.assertFalse(klein.kennisgeving_nodig)
		groot = frappe.get_doc({"doctype": "VG Plan", "project": project.name, "werkdagen": 31, "max_personen": 21}).insert()
		self.assertTrue(groot.kennisgeving_nodig)

	def test_tra_en_lmra(self):
		lmra = frappe.get_doc({"doctype": "Taakrisicoanalyse", "soort": "LMRA", "werkzaamheid": "Dakrand afwerken", "bedrijf": self.bedrijf, "lmra_begrepen": 1, "lmra_risicos": 1}).insert()
		self.assertEqual(lmra.status, "Niet starten")
		lmra.update({"lmra_maatregelen": 1, "lmra_pbm": 1, "lmra_veilig": 1})
		lmra.save()
		self.assertEqual(lmra.status, "Akkoord")
		tra = frappe.get_doc(
			{
				"doctype": "Taakrisicoanalyse",
				"werkzaamheid": "Werken in een besloten ruimte",
				"bedrijf": self.bedrijf,
				"risicos": [{"onderwerp": "Zuurstoftekort", "waarschijnlijkheid": "3", "blootstelling": "6", "effect": "40"}],
			}
		).insert()
		self.assertEqual(tra.risicos[0].klasse, "Werk stoppen")
		tra.status = "Akkoord"
		self.assertRaises(frappe.ValidationError, tra.save)  # geen maatregel
		tra.reload()
		tra.risicos[0].maatregel = "Meten en ventileren"
		tra.status = "Akkoord"
		self.assertRaises(frappe.ValidationError, tra.save)  # het risico is nog te hoog
		tra.reload()
		tra.risicos[0].update({"maatregel": "Meten en ventileren", "waarschijnlijkheid": "0.5", "blootstelling": "2"})
		tra.status = "Akkoord"
		tra.save()
		self.assertEqual(tra.risicos[0].klasse, "Aandacht vereist")

	def test_interne_audit(self):
		certificaat = frappe.get_doc({"doctype": "Bedrijfscertificaat", "bedrijf": self.bedrijf, "norm": "Proefnorm " + frappe.generate_hash(length=5), "geldig_tot": add_days(today(), 400)}).insert()
		procedure = self._procedure()
		audit = frappe.get_doc({"doctype": "Interne Audit", "onderwerp": "Inkoop", "bedrijf": self.bedrijf, "datum": add_days(today(), -3), "bedrijfscertificaat": certificaat.name, "auditor": "Proefauditor"}).insert()
		self.assertEqual(audit.status, "Gepland")
		self.assertTrue(any(a["name"] == audit.name and a["te_laat"] for a in kam.meet(self.bedrijf)["audits"]))
		# Een afwijking hoort bij een procedure.
		self.assertRaises(frappe.ValidationError, kam_systeem.afwijking_uit_audit, audit.name, "Geen beoordeling van de leverancier")
		audit.reload()
		audit.procedure = procedure.name
		audit.save()
		nc = frappe.get_doc("Non Conformance", kam_systeem.afwijking_uit_audit(audit.name, "Geen beoordeling van de leverancier"))
		self.assertEqual((nc.xyz_bron_type, nc.xyz_bron, nc.xyz_bedrijf, nc.procedure, nc.xyz_soort), ("Interne Audit", audit.name, self.bedrijf, procedure.name, "Afwijking"))
		audit.reload()
		self.assertEqual(audit.afwijkingen, 1)
		audit.status = "Uitgevoerd"
		self.assertRaises(frappe.ValidationError, audit.save)  # geen bevindingen
		audit.reload()
		audit.update({"status": "Uitgevoerd", "bevindingen": "<p>Eén afwijking, verder in orde.</p>"})
		audit.save()
		audit.save()  # nog eens bewaren zet hem niet dubbel op het certificaat
		certificaat.reload()
		self.assertEqual([(a.soort, a.auditor, a.afwijkingen, a.uitkomst) for a in certificaat.audits], [("Intern", "Proefauditor", 1, "Kleine afwijkingen")])
		toekomst = frappe.get_doc({"doctype": "Interne Audit", "onderwerp": "Magazijn", "bedrijf": self.bedrijf, "datum": add_days(today(), 30), "status": "Uitgevoerd", "bevindingen": "x"})
		self.assertRaises(frappe.ValidationError, toekomst.insert)
		self.assertGreaterEqual(kam.meet(self.bedrijf)["waarden"]["Interne audits"], 1)

	def test_directiebeoordeling(self):
		jaar = frappe.utils.getdate(today()).year
		naam = kam_systeem.directiebeoordeling(self.bedrijf, jaar)
		doc = frappe.get_doc("Quality Meeting", naam)
		self.assertEqual((doc.xyz_bedrijf, doc.xyz_soort, doc.xyz_jaar, doc.status), (self.bedrijf, "Directiebeoordeling", jaar, "Open"))
		self.assertEqual(len(doc.agenda), len(kam_systeem.agenda()))
		self.assertIn("LTIF", doc.xyz_cijfers)
		self.assertIn("Open maatregelen", doc.xyz_cijfers)
		# Eén per bedrijf en jaar.
		self.assertEqual(kam_systeem.directiebeoordeling(self.bedrijf, jaar), naam)
		self.assertNotEqual(kam_systeem.directiebeoordeling(self.bedrijf, jaar - 1), naam)

	def test_leveranciersbeoordeling(self):
		leverancier = self._leverancier()
		goed = frappe.get_doc({"doctype": "Leveranciersbeoordeling", "leverancier": leverancier, "bedrijf": self.bedrijf, "datum": add_days(today(), -40), "kwaliteit": "4", "levertijd": "5", "veiligheid": "4"}).insert()
		self.assertEqual((goed.cijfer, goed.oordeel), (4.3, "Goedgekeurd"))
		self.assertEqual(frappe.db.get_value("Supplier", leverancier, "xyz_oordeel"), "Goedgekeurd")
		slecht = {"doctype": "Leveranciersbeoordeling", "leverancier": leverancier, "bedrijf": self.bedrijf, "kwaliteit": "2", "veiligheid": "1", "afspraken": "2"}
		self.assertRaises(frappe.ValidationError, frappe.get_doc(slecht).insert)  # zonder toelichting
		self.assertRaises(frappe.ValidationError, frappe.get_doc({"doctype": "Leveranciersbeoordeling", "leverancier": leverancier, "bedrijf": self.bedrijf}).insert)  # geen cijfer
		laatste = frappe.get_doc({**slecht, "toelichting": "Werkte zonder valbeveiliging"}).insert()
		self.assertEqual((laatste.cijfer, laatste.oordeel), (1.7, "Afgekeurd"))
		# De laatste beoordeling telt, ook in het overzicht.
		self.assertEqual(frappe.db.get_value("Supplier", leverancier, ["xyz_oordeel", "xyz_beoordeeld_op"]), ("Afgekeurd", frappe.utils.getdate(today())))
		self.assertIn(leverancier, [r.leverancier for r in kam.meet(self.bedrijf)["leveranciers"]])
		laatste.delete()
		self.assertEqual(frappe.db.get_value("Supplier", leverancier, "xyz_oordeel"), "Goedgekeurd")
		self.assertNotIn(leverancier, [r.leverancier for r in kam.meet(self.bedrijf)["leveranciers"]])
		self.assertEqual([kam_systeem.oordeel(c) for c in (3.5, 3.4, 2.5, 2.4)], ["Goedgekeurd", "Voorwaardelijk", "Voorwaardelijk", "Afgekeurd"])

	def test_klanttevredenheid_en_klacht(self):
		voor = kam.meet(self.bedrijf)
		sjabloon = frappe.get_doc({"doctype": "Quality Feedback Template", "template": "Proef oplevering " + frappe.generate_hash(length=5), "parameters": [{"parameter": "Kwaliteit"}, {"parameter": "Communicatie"}, {"parameter": "Planning"}]}).insert()
		project = self._project()
		fb = frappe.get_doc(
			{
				"doctype": "Quality Feedback",
				"template": sjabloon.name,
				"document_type": "User",
				"document_name": "Administrator",
				"xyz_project": project.name,
				"parameters": [{"parameter": "Kwaliteit", "rating": "5"}, {"parameter": "Communicatie", "rating": "3"}, {"parameter": "Planning"}],
			}
		).insert()
		self.assertEqual((fb.xyz_bedrijf, fb.xyz_cijfer), (self.bedrijf, 4.0))  # wat niet is ingevuld, telt niet mee
		klacht = frappe.get_doc({"doctype": "Non Conformance", "subject": "Lekkage na oplevering", "procedure": self._procedure().name, "status": "Open", "xyz_bedrijf": self.bedrijf, "xyz_soort": "Klacht"}).insert()
		na = kam.meet(self.bedrijf)
		self.assertEqual(na["feedback"], voor["feedback"] + 1)
		self.assertEqual(na["waarden"]["Klachten"], voor["waarden"]["Klachten"] + 1)
		self.assertTrue(1 <= na["waarden"]["Klanttevredenheid (1-5)"] <= 5)
		# Een klacht is een open afwijking: hij staat bij de maatregelen tot hij is opgelost.
		self.assertIn(klacht.name, [m["naam"] for m in na["maatregelen"]])
		klacht.status = "Resolved"
		klacht.save()
		self.assertNotIn(klacht.name, [m["naam"] for m in kam.meet(self.bedrijf)["maatregelen"]])

	def test_registers(self):
		eis = frappe.get_doc({"doctype": "Wettelijke Eis", "bedrijf": self.bedrijf, "onderwerp": "Proefeis " + frappe.generate_hash(length=5), "thema": "Arbo", "bron": "Arbobesluit 3.16", "getoetst_op": add_days(today(), -500)}).insert()
		self.assertEqual((eis.status, str(eis.volgende_toets)), ("Aandacht", str(add_years(add_days(today(), -500), 1))))
		self.assertIn(eis.name, [e.name for e in kam.meet(self.bedrijf)["eisen"]])
		eis.status = "Voldoet"
		self.assertRaises(frappe.ValidationError, eis.save)  # hoe dan?
		eis.reload()
		eis.update({"status": "Voldoet", "hoe_voldaan": "Randbeveiliging op elk werk", "volgende_toets": add_days(today(), 200)})
		eis.save()
		self.assertNotIn(eis.name, [e.name for e in kam.meet(self.bedrijf)["eisen"]])
		# Voldoet, maar de toets is verlopen: weer in de lijst.
		eis.volgende_toets = add_days(today(), -1)
		eis.save()
		self.assertIn(eis.name, [e.name for e in kam.meet(self.bedrijf)["eisen"]])

		aspect = frappe.get_doc({"doctype": "Milieuaspect", "bedrijf": self.bedrijf, "activiteit": "Zagen", "aspect": "Houtstof", "ernst": "2", "frequentie": "5"}).insert()
		self.assertEqual((aspect.score, aspect.significant), (10, 0))
		aspect.ernst = "3"
		self.assertRaises(frappe.ValidationError, aspect.save)  # significant zonder beheersmaatregel
		aspect.reload()
		aspect.update({"ernst": "3", "beheersmaatregel": "Afzuiging"})
		aspect.save()
		self.assertEqual((aspect.score, aspect.significant), (15, 1))

	def test_gevaarlijke_stof(self):
		stof = frappe.get_doc({"doctype": "Gevaarlijke Stof", "bedrijf": self.bedrijf, "stof": "Proefverdunner"}).insert()
		self.assertTrue(stof.vib_verouderd)  # geen blad
		self.assertIn(stof.name, [s["name"] for s in kam.meet(self.bedrijf)["stoffen"]["verouderd"]])
		stof.vib_datum = add_days(today(), -100)
		stof.save()
		self.assertFalse(stof.vib_verouderd)
		self.assertTrue(kam_systeem.vib_verouderd(add_years(today(), -6)))
		self.assertFalse(kam_systeem.vib_verouderd(add_years(today(), -4)))
		# Het blad veroudert vanzelf.
		frappe.db.set_value("Gevaarlijke Stof", stof.name, "vib_datum", add_years(today(), -6))
		kam_systeem.dagelijks()
		self.assertEqual(frappe.db.get_value("Gevaarlijke Stof", stof.name, "vib_verouderd"), 1)
		stof.reload()
		stof.status = "Uitgefaseerd"
		stof.save()
		self.assertFalse(stof.vib_verouderd)
		self.assertRaises(frappe.ValidationError, frappe.get_doc({"doctype": "Gevaarlijke Stof", "bedrijf": self.bedrijf, "stof": "Proefkit", "cmr": 1}).insert)

	def test_noodplan_en_oefening(self):
		voor = kam.meet(self.bedrijf)
		plan = frappe.get_doc({"doctype": "Noodplan", "bedrijf": self.bedrijf, "plek": "Werkplaats"}).insert()
		self.assertEqual((plan.titel, str(plan.herzien_op)), ("Noodplan Werkplaats", str(add_years(today(), 1))))
		plan.status = "Vastgesteld"
		self.assertRaises(frappe.ValidationError, plan.save)
		plan.reload()
		plan.update({"status": "Vastgesteld", "verzamelplaats": "Parkeerplaats", "noodnummers": "112"})
		plan.save()
		self.assertTrue(kam.meet(self.bedrijf)["noodplan"])
		oefening = frappe.get_doc({"doctype": "Noodoefening", "soort": "Ontruiming", "datum": today(), "noodplan": plan.name}).insert()
		self.assertEqual(oefening.bedrijf, self.bedrijf)
		oefening.status = "Gehouden"
		self.assertRaises(frappe.ValidationError, oefening.save)  # hoe ging het?
		oefening.reload()
		oefening.update({"status": "Gehouden", "bevindingen": "Iedereen binnen vier minuten buiten", "deelnemers": 12, "minuten": 4})
		oefening.save()
		self.assertEqual(kam.meet(self.bedrijf)["waarden"]["Noodoefeningen"], voor["waarden"]["Noodoefeningen"] + 1)
		# Een BHV'er met een geldig certificaat telt mee op het noodplan.
		if not frappe.db.exists("Certificaatsoort", "BHV"):
			frappe.get_doc({"doctype": "Certificaatsoort", "soortnaam": "BHV", "geldig_jaren": 1}).insert()
		medewerker = frappe.get_doc({"doctype": "Employee", "first_name": "Proef", "last_name": frappe.generate_hash(length=5), "company": self.bedrijf, "gender": "Male", "date_of_birth": "1990-01-01", "date_of_joining": "2020-01-01"}).insert()
		frappe.get_doc({"doctype": "Certificaat", "medewerker": medewerker.name, "soort": "BHV", "afgegeven_op": add_days(today(), -30)}).insert()
		plan.save()
		self.assertEqual(plan.bhvers, voor["bhvers"] + 1)
