"""Werkscherm Vastgoed: vormen uit het IFC-model, de kaart, het gebouw met zijn records, en de panden uit 3D BAG."""

import math

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import demo_vastgoed, ifc_vorm, vastgoed, vastgoed_scherm
from openaec_bouw.tests.test_vastgoed import GEBOUW, LOCATIE


class TestVorm(IntegrationTestCase):
	def test_veelhoek_in_driehoeken(self):
		# Een veelhoek met een inham: drie driehoeken, samen het hele oppervlak, geen ervan over de inham heen.
		p = [(0, 0), (4, 0), (4, 4), (2, 1), (0, 4)]
		hoeken = ifc_vorm.driehoeken(p)
		self.assertEqual(len(hoeken), 3)
		oppervlak = sum(abs((p[b][0] - p[a][0]) * (p[c][1] - p[a][1]) - (p[b][1] - p[a][1]) * (p[c][0] - p[a][0])) / 2 for a, b, c in hoeken)
		self.assertAlmostEqual(oppervlak, 10.0)
		self.assertEqual(ifc_vorm.vlak([(0, 0, 0), (0, 0, 2), (0, 3, 2), (0, 3, 0)]), [(0, 1, 2), (0, 2, 3)])

	def test_vormen_van_het_demomodel(self):
		v = ifc_vorm.vormen(demo_vastgoed.schrijf_model(LOCATIE, GEBOUW))
		self.assertEqual(v["niet_getekend"], 0)
		self.assertEqual([laag["naam"] for laag in v["lagen"]], ["00 Begane grond"])
		self.assertIn("28992", v["kaart"]["crs"])
		klassen = {d["klasse"] for d in v["dingen"]}
		self.assertTrue({"IFCWALL", "IFCSLAB", "IFCSPACE", "IFCLIGHTFIXTURE"} <= klassen)
		# Een blok is twaalf driehoeken; het gebouw van 12 bij 10 meter past in de doos, met de gevels eromheen.
		vloer = next(d for d in v["dingen"] if d["klasse"] == "IFCSLAB")
		self.assertEqual((len(vloer["i"]) // 3, vloer["laag"]), (12, v["lagen"][0]["id"]))
		self.assertEqual((min(vloer["p"][0::3]), max(vloer["p"][0::3]), max(vloer["p"][1::3])), (0.0, 12.0, 10.0))
		self.assertAlmostEqual(v["doos"][3] - v["doos"][0], 12.0 + 2 * demo_vastgoed.WAND)
		ruimte = next(d for d in v["dingen"] if d["klasse"] == "IFCSPACE")
		self.assertGreater(ruimte["doorzicht"], 0)

	def test_gedraaid_en_in_millimeters(self):
		# Een balk van 2000 x 1000 x 500 mm, een kwartslag gedraaid en verschoven, als uitgetrokken profiel.
		tekst = """ISO-10303-21;HEADER;FILE_SCHEMA(('IFC4'));ENDSEC;DATA;
#1=IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.);
#2=IFCCARTESIANPOINT((1000.,0.,0.));
#3=IFCDIRECTION((0.,0.,1.));
#4=IFCDIRECTION((0.,1.,0.));
#5=IFCAXIS2PLACEMENT3D(#2,#3,#4);
#6=IFCLOCALPLACEMENT($,#5);
#7=IFCCARTESIANPOINT((0.,0.));
#8=IFCCARTESIANPOINT((2000.,0.));
#9=IFCCARTESIANPOINT((2000.,1000.));
#10=IFCCARTESIANPOINT((0.,1000.));
#11=IFCPOLYLINE((#7,#8,#9,#10,#7));
#12=IFCARBITRARYCLOSEDPROFILEDEF(.AREA.,$,#11);
#13=IFCEXTRUDEDAREASOLID(#12,$,#3,500.);
#14=IFCSHAPEREPRESENTATION($,'Body','SweptSolid',(#13));
#15=IFCPRODUCTDEFINITIONSHAPE($,$,(#14));
#16=IFCBUILDINGSTOREY('laag',$,'Laag',$,$,$,$,$,.ELEMENT.,0.);
#17=IFCBEAM('balk',$,'Balk',$,$,#6,#15,$,$);
#18=IFCRELCONTAINEDINSPATIALSTRUCTURE('rel',$,$,$,(#17),#16);
ENDSEC;END-ISO-10303-21;"""
		v = ifc_vorm.vormen(tekst)
		self.assertEqual(len(v["dingen"]), 1)
		self.assertEqual(v["dingen"][0]["laag"], "laag")
		# De x-as van het ding wijst naar het noorden: 2 m langs y, 1 m terug langs x, vanaf x = 1.
		self.assertEqual(v["doos"], [0.0, 0.0, 0.0, 1.0, 2.0, 0.5])

	def test_geen_ifc(self):
		with self.assertRaises(ValueError):
			ifc_vorm.vormen("dit is geen model")


class TestScherm(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		vastgoed.na_migratie()
		self.locatie = frappe.get_doc({"doctype": "Location", "location_name": f"Proeflocatie {frappe.generate_hash(length=6)}", "is_group": 1, "xyz_soort_locatie": "Locatie", "latitude": 52.5126, "longitude": 6.0936}).insert().name
		tekst = demo_vastgoed.schrijf_model(LOCATIE, dict(GEBOUW, rd=(203000.0, 503000.0), hoek=30.0))
		bestand = frappe.get_doc({"doctype": "File", "file_name": "proefpand-scherm.ifc", "is_private": 1, "content": tekst.encode()}).insert()
		self.gebouw = vastgoed.lees_model(tekst, onder=self.locatie, bestand=bestand.file_url)["gebouwen"][0]

	def tearDown(self):
		frappe.db.rollback()

	def test_kaart(self):
		loc = next(l for l in vastgoed_scherm.kaart()["locaties"] if l["name"] == self.locatie)
		self.assertAlmostEqual(loc["latitude"], 52.5126, places=3)
		self.assertTrue(loc["rd_x"] and loc["rd_y"])
		self.assertEqual([(g["name"], g["elementen"] > 0) for g in loc["gebouwen"]], [(self.gebouw, True)])

	def test_gebouw_met_vorm_en_records(self):
		uit = vastgoed_scherm.gebouw(self.gebouw)
		self.assertEqual((uit["rd"]["x"], uit["rd"]["y"]), (203000.0, 503000.0))
		self.assertAlmostEqual(math.degrees(math.atan2(uit["rd"]["as_y"], uit["rd"]["as_x"])), 30.0, places=3)
		# Elk record vindt zijn vorm op GlobalId: de ruimten en alle elementen.
		getekend = {d["id"] for d in uit["vorm"]["dingen"]}
		self.assertEqual({p["soort_locatie"] for p in uit["plekken"]}, {"Bouwlaag", "Ruimte"})
		self.assertTrue(all(p["ifc_globalid"] in getekend for p in uit["plekken"] if p["soort_locatie"] == "Ruimte"))
		self.assertTrue(uit["elementen"] and all(e["ifc_globalid"] in getekend for e in uit["elementen"]))
		with self.assertRaises(frappe.ValidationError):
			vastgoed_scherm.gebouw(self.locatie)

	def test_waar(self):
		pomp = frappe.db.get_value("Gebouwelement", {"gebouw": self.gebouw, "soort": "Warmtepomp"}, ["name", "locatie"], as_dict=True)
		self.assertEqual(vastgoed_scherm.waar("Gebouwelement", pomp.name), {"locatie": self.locatie, "gebouw": self.gebouw, "plek": pomp.locatie, "element": pomp.name})
		self.assertEqual(vastgoed_scherm.waar("Location", self.gebouw), {"locatie": self.locatie, "gebouw": self.gebouw, "plek": None, "element": None})

	def test_panden_uit_3d_bag(self):
		# Een pand van 10 x 6 m en 4 m hoog, zoals 3D BAG het geeft: hele getallen met schaal en verschuiving, maaiveld op 2 m.
		hoek = [(0, 0), (10000, 0), (10000, 6000), (0, 6000)]
		punten = [[x, y, 2000] for x, y in hoek] + [[x, y, 6000] for x, y in hoek]
		vlakken = [[[3, 2, 1, 0]], [[4, 5, 6, 7]], [[0, 1, 5, 4]], [[1, 2, 6, 5]], [[2, 3, 7, 6]], [[3, 0, 4, 7]]]
		antwoord = {
			"metadata": {"transform": {"scale": [0.001, 0.001, 0.001], "translate": [203000.0, 503000.0, 0.0]}},
			"features": [{
				"id": "NL.IMBAG.Pand.0000100000000001", "vertices": punten,
				"CityObjects": {
					"NL.IMBAG.Pand.0000100000000001": {"type": "Building", "attributes": {"b3_h_maaiveld": 2.0, "oorspronkelijkbouwjaar": 1990}, "geometry": []},
					"NL.IMBAG.Pand.0000100000000001-0": {"type": "BuildingPart", "geometry": [{"type": "Solid", "lod": "2.2", "boundaries": []}, {"type": "Solid", "lod": "1.2", "boundaries": [vlakken]}]},
				},
			}],
		}
		panden = vastgoed_scherm.bag_panden(antwoord, 202990.0, 502990.0)
		self.assertEqual((len(panden), panden[0]["bouwjaar"], len(panden[0]["i"]) // 3), (1, 1990, 12))
		p = panden[0]["p"]
		self.assertEqual((min(p[0::3]), max(p[0::3]), min(p[1::3]), max(p[1::3]), min(p[2::3]), max(p[2::3])), (10.0, 20.0, 10.0, 16.0, 0.0, 4.0))
