"""Vastgoed en beheer: IFC lezen naar plekken en gebouwelementen, bijwerken op GlobalId, en wat ERPNext weet blijft."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import demo_vastgoed, ifc, vastgoed

LOCATIE = {
	"sleutel": "proef", "naam": "Proeflocatie", "bedrijf": "holding", "vestiging": None, "adres": ("Proefstraat 1", "8000 AA", "Zwolle"),
	"breedte": 52.5126, "lengte": 6.0936, "perceel": ("Zwolle", "ZZ", "1", 100),
}
GEBOUW = {
	"sleutel": "pand", "naam": "Proefpand", "b": 12.0, "d": 10.0, "bouwjaar": 2015, "functie": "Kantoor", "label": "A", "plek": (0, 0),
	"extra": [("Techniek", "warmtepomp"), ("dak", "pv")],
	"lagen": [
		{"naam": "00 Begane grond", "hoogte": 3.0, "voor": [demo_vastgoed.R("Kantoor", "Kantoor", 8, "Zone A"), demo_vastgoed.R("Techniek", "Technische ruimte", 4)],
		 "achter": [demo_vastgoed.R("Vergaderen", "Vergaderruimte", 6, "Zone A"), demo_vastgoed.R("Toilet", "Toiletruimte", 6)]},
	],
}


class TestIfc(IntegrationTestCase):
	def test_regel_ontleden(self):
		uit = ifc.ontleed("'1abc',#5,'Wand ''A''; (x)',$,IFCLABEL('caf\\X2\\00E9\\X0\\'),(#1,(1.5,-2E3)),.ELEMENT.,.T.,*,()")
		self.assertEqual(uit, ["1abc", 5, "Wand 'A'; (x)", None, "café", [1, [1.5, -2000.0]], "ELEMENT", True, None, []])
		self.assertIsInstance(uit[1], ifc.Ref)
		self.assertIsInstance(uit[6], ifc.Keuze)

	def test_rd_en_wgs(self):
		self.assertEqual(ifc.wgs_naar_rd(52.15517440, 5.38720621), (155000.0, 463000.0))
		breedte, lengte = ifc.rd_naar_wgs(*ifc.wgs_naar_rd(52.5126, 6.0936))
		self.assertAlmostEqual(breedte, 52.5126, places=4)
		self.assertAlmostEqual(lengte, 6.0936, places=4)

	def test_globalid(self):
		self.assertEqual(ifc.globalid("x"), ifc.globalid("x"))
		self.assertNotEqual(ifc.globalid("x"), ifc.globalid("y"))
		self.assertEqual(len(ifc.globalid()), 22)

	def test_model_lezen(self):
		model = ifc.lees(demo_vastgoed.schrijf_model(LOCATIE, GEBOUW))
		self.assertEqual(model["schema"], "IFC4")
		self.assertEqual([d["klasse"] for d in model["ruimtelijk"]][:3], ["IFCSITE", "IFCBUILDING", "IFCBUILDINGSTOREY"])
		self.assertEqual(len([d for d in model["ruimtelijk"] if d["klasse"] == "IFCSPACE"]), 5)
		self.assertEqual(model["ruimtelijk"][0]["adres"]["plaats"], "Zwolle")
		self.assertIn("28992", model["kaart"]["crs"])
		klassen = {e["klasse"] for e in model["elementen"]}
		self.assertIn("IFCLIGHTFIXTURE", klassen)
		self.assertNotIn("IFCWALL", klassen)
		self.assertIn("IFCWALL", {e["klasse"] for e in ifc.lees(demo_vastgoed.schrijf_model(LOCATIE, GEBOUW), schil=True)["elementen"]})
		pomp = next(e for e in model["elementen"] if e["objecttype"] == "Warmtepomp")
		self.assertEqual(ifc.eigenschap(pomp, "Pset_ManufacturerTypeInformation", "Manufacturer"), "Klimaro")
		self.assertEqual(pomp["classificatie"][0]["code"], "56.1")

	def test_geen_ifc(self):
		with self.assertRaises(ValueError):
			ifc.lees("dit is geen model")


class TestVastgoed(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		vastgoed.na_migratie()
		self.onder = frappe.get_doc({"doctype": "Location", "location_name": f"Proeflocatie {frappe.generate_hash(length=6)}", "is_group": 1, "xyz_soort_locatie": "Locatie"}).insert().name
		self.tekst = demo_vastgoed.schrijf_model(LOCATIE, GEBOUW)
		self.uit = vastgoed.lees_model(self.tekst, onder=self.onder)
		self.gebouw = self.uit["gebouwen"][0]

	def tearDown(self):
		frappe.db.rollback()

	def test_boom_en_velden(self):
		self.assertEqual((self.uit["locaties_nieuw"], self.uit["locaties_bijgewerkt"]), (7, 0))
		gebouw = frappe.get_doc("Location", self.gebouw)
		self.assertEqual((gebouw.xyz_soort_locatie, gebouw.parent_location, gebouw.xyz_bouwjaar, gebouw.xyz_bvo), ("Gebouw", self.onder, 2015, 120.0))
		self.assertEqual(gebouw.xyz_plaats, "Zwolle")
		self.assertAlmostEqual(gebouw.latitude, 52.5126, places=3)
		self.assertTrue(gebouw.xyz_rd_x and gebouw.xyz_rd_y)
		# De locatie bestond al; het model vult alleen de ligging aan.
		self.assertAlmostEqual(frappe.db.get_value("Location", self.onder, "longitude"), 6.0936, places=3)
		ruimte = frappe.get_doc("Location", {"xyz_ifc_klasse": "IfcSpace", "xyz_locatiecode": "0.01", "xyz_ifc_project": gebouw.xyz_ifc_project})
		self.assertEqual((ruimte.xyz_soort_locatie, ruimte.xyz_korte_naam, ruimte.xyz_ruimtefunctie, ruimte.xyz_zone), ("Ruimte", "0.01 Kantoor", "Kantoor", "Zone A"))
		self.assertEqual(ruimte.xyz_gewenste_temperatuur, 21.0)
		self.assertGreater(ruimte.xyz_nvo, 30)
		self.assertTrue(ruimte.name.startswith(self.gebouw))
		self.assertTrue(any(r.groep == "Qto_SpaceBaseQuantities" for r in ruimte.xyz_ifc_eigenschappen))

	def test_elementen_met_gegevens_uit_het_model(self):
		pomp = frappe.get_doc("Gebouwelement", {"gebouw": self.gebouw, "soort": "Warmtepomp"})
		self.assertEqual((pomp.merk, pomp.type_aanduiding, pomp.nlsfb, pomp.levensduur, pomp.ifc_klasse), ("Klimaro", "AW 32 Pro", "56.1", 15, "IfcUnitaryEquipment"))
		self.assertTrue(pomp.serienummer and pomp.installatiedatum and pomp.garantie_tot)
		self.assertEqual(pomp.vervangen_in, frappe.utils.getdate(pomp.installatiedatum).year + 15)
		self.assertEqual(frappe.db.get_value("Location", pomp.locatie, "xyz_korte_naam"), "0.02 Techniek")
		self.assertTrue(any(r.naam == "Koudemiddel" and r.waarde == "R290" for r in pomp.eigenschappen))
		# Het dak staat in geen ruimte: het hangt aan de bouwlaag.
		pv = frappe.get_doc("Gebouwelement", {"gebouw": self.gebouw, "ifc_klasse": "IfcSolarDevice"})
		self.assertEqual(frappe.db.get_value("Location", pv.locatie, "xyz_soort_locatie"), "Bouwlaag")
		self.assertFalse(frappe.db.exists("Gebouwelement", {"gebouw": self.gebouw, "ifc_klasse": "IfcWall"}))

	def test_opnieuw_lezen_houdt_wat_erpnext_weet(self):
		pomp = frappe.get_doc("Gebouwelement", {"gebouw": self.gebouw, "soort": "Warmtepomp"})
		pomp.update({"merk": "Eigen merk", "conditie": "4 - Matig", "opmerking": "Maakt lawaai"})
		pomp.save()
		frappe.db.set_value("Location", self.gebouw, {"xyz_bvo": 131.5, "xyz_oppervlakte_gemeten_op": "2026-05-01"})
		aantal = frappe.db.count("Gebouwelement", {"gebouw": self.gebouw})

		uit = vastgoed.lees_model(self.tekst, onder=self.onder)
		self.assertEqual((uit["locaties_nieuw"], uit["elementen_nieuw"], uit["niet_meer_in_model"]), (0, 0, 0))
		self.assertEqual(uit["elementen_bijgewerkt"], aantal)
		pomp.reload()
		self.assertEqual((pomp.merk, pomp.conditie, pomp.opmerking), ("Eigen merk", "4 - Matig", "Maakt lawaai"))
		self.assertEqual(frappe.db.get_value("Location", self.gebouw, "xyz_bvo"), 131.5)

	def test_verdwenen_uit_het_model_blijft_staan(self):
		pomp = frappe.db.get_value("Gebouwelement", {"gebouw": self.gebouw, "soort": "Warmtepomp"}, "name")
		uit = vastgoed.lees_model(demo_vastgoed.schrijf_model(LOCATIE, GEBOUW, zonder=("warmtepomp",)), onder=self.onder)
		self.assertEqual(uit["niet_meer_in_model"], 1)
		self.assertEqual(frappe.db.get_value("Gebouwelement", pomp, ["status", "niet_in_model_sinds"]), ("Niet meer in het model", frappe.utils.getdate()))
		# Staat het ding er later weer in, dan is het weer in gebruik.
		uit = vastgoed.lees_model(self.tekst, onder=self.onder)
		self.assertEqual(uit["terug_in_model"], 1)
		self.assertEqual(frappe.db.get_value("Gebouwelement", pomp, "status"), "In gebruik")

	def test_zonder_plek_wordt_de_site_een_locatie(self):
		gebouw = dict(GEBOUW, sleutel="los", naam="Los pand")
		uit = vastgoed.lees_model(demo_vastgoed.schrijf_model(dict(LOCATIE, sleutel="los", naam="Losse locatie"), gebouw))
		site = frappe.db.get_value("Location", uit["gebouwen"][0], "parent_location")
		self.assertEqual(frappe.db.get_value("Location", site, ["xyz_soort_locatie", "xyz_ifc_klasse"]), ("Locatie", "IfcSite"))

	def test_overzicht(self):
		o = vastgoed.overzicht(self.onder)
		self.assertEqual(o["plekken"], {"Gebouw": 1, "Bouwlaag": 1, "Ruimte": 5})
		self.assertIn("Warmtepomp", dict(o["elementen"]))

	def test_groot_model_op_de_achtergrond(self):
		bestand = frappe.get_doc({"doctype": "File", "file_name": "proefpand.ifc", "is_private": 1, "content": self.tekst.encode()}).insert()
		# De achtergrondtaak legt zelf vast; in de test blijft alles binnen de transactie die `tearDown` terugdraait.
		with patch.object(frappe.db, "commit"), patch.object(frappe.db, "rollback"):
			vastgoed.lees_op_achtergrond(bestand.file_url, self.onder, None, 0, "Administrator")
		melding = frappe.get_last_doc("Notification Log", {"for_user": "Administrator"})
		self.assertIn("Model ingelezen", melding.subject)
		self.assertEqual(melding.document_name, self.gebouw)
		self.assertEqual(frappe.db.get_value("Location", self.gebouw, "xyz_model"), bestand.file_url)
