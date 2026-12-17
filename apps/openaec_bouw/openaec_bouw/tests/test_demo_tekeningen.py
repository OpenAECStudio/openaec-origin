"""De tekeningen van het demonstratiebedrijf: dezelfde naam geeft dezelfde set, als geldige SVG en DXF op schaal."""

from xml.etree import ElementTree as ET

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import demo_tekeningen as t
from openaec_bouw import vastgoed, vastgoed_scherm

KOP = {"project": "Proef & <project>", "code": "PRF-2601", "bedrijf": "Proefbedrijf", "opdrachtgever": "Opdrachtgever", "datum": "01-01-2026", "fase": "Uitvoering", "status": "Definitief"}


class TestDemoTekeningen(IntegrationTestCase):
	def test_set_per_vak(self):
		nummers = lambda vak: [b.nummer for b in t.set_voor("Nieuwbouw 12 woningen Hattem", vak, "Lindelaan", "Hattem")]  # noqa: E731
		self.assertEqual(nummers("bouw"), ["B-01", "B-02", "B-03", "B-04"])
		self.assertEqual(nummers("advies"), ["B-01", "B-02", "B-03", "B-04", "C-01"])
		self.assertEqual(nummers("installatie"), ["B-01", "I-01"])
		self.assertEqual(nummers("sonderingen"), ["S-01"])

	def test_gebouw_volgt_uit_de_naam(self):
		self.assertEqual(t.gebouw("Nieuwbouw 6 woningen Kampen")["woningen"], 6)
		self.assertEqual(t.gebouw("Nieuwbouw bedrijfshal Kampen")["soort"], "hal")
		self.assertEqual(t.gebouw("Uitbreiding basisschool Epe"), t.gebouw("Uitbreiding basisschool Epe"))

	def test_svg_en_dxf(self):
		for vak in ("bouw", "advies", "installatie", "sonderingen"):
			for naam in ("Nieuwbouw 12 woningen Hattem", "Nieuwbouw bedrijfshal Kampen", "Verbouw kantoorpand Kade Zwolle"):
				for blad in t.set_voor(naam, vak, "Kade", "Zwolle"):
					svg = t.als_svg(blad, KOP)
					wortel = ET.fromstring(svg)  # geldige XML, ook met tekens als & en < in de kop
					self.assertTrue(wortel.tag.endswith("svg"))
					self.assertIn("Proef &amp; &lt;project&gt;", svg)
					self.assertIn(blad.schaal(), t.SCHALEN)
					# Op de gekozen schaal past de tekening binnen het kader.
					x0, y0, x1, y1 = blad.omvang()
					self.assertLessEqual((x1 - x0) * 1000 / blad.schaal(), t.A3[0] - 2 * t.MARGE)
					dxf = t.als_dxf(blad).splitlines()
					self.assertEqual((dxf[0], dxf[1], dxf[-2], dxf[-1]), ("0", "SECTION", "0", "EOF"))
					self.assertEqual(dxf.count("LINE"), len(blad.lijnen))
					self.assertTrue(all(ord(c) < 128 for regel in dxf for c in regel))

	def test_plattegrond_op_ware_grootte(self):
		blad = t.plattegrond(t.gebouw("Nieuwbouw 4 woningen Olst"))
		x0, _y0, x1, _y1 = (min(l[0] for l in blad.lijnen if l[4] == "wand"), 0, max(l[2] for l in blad.lijnen if l[4] == "wand"), 0)
		self.assertAlmostEqual(x1 - x0, 4 * 5.4)
		self.assertIn("21600", [x[3] for x in blad.teksten])


class TestWerkenOpDeKaart(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		vastgoed.na_migratie()

	def tearDown(self):
		frappe.db.rollback()

	def test_lopend_werk_met_een_plek_staat_op_de_kaart(self):
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		plek = frappe.get_doc({"doctype": "Location", "location_name": "Proefwerk " + frappe.generate_hash(length=5), "latitude": 52.5, "longitude": 6.1, **vastgoed._p({"soort_locatie": "Werk", "plaats": "Zwolle"})}).insert()
		project = frappe.get_doc({"doctype": "Project", "project_name": "Proefproject kaart " + frappe.generate_hash(length=5), "company": frappe.get_all("Company", pluck="name", limit=1)[0], "xyz_locatie": plek.name}).insert()
		werk = next(w for w in vastgoed_scherm.werken() if w["project"] == project.name)
		self.assertEqual((werk["latitude"], werk["plaats"]), (52.5, "Zwolle"))
		# Een werk is geen vastgoed: het staat niet tussen de locaties.
		self.assertNotIn(plek.name, [l["name"] for l in vastgoed_scherm.kaart()["locaties"]])
		project.db_set("status", "Completed")
		self.assertFalse([w for w in vastgoed_scherm.werken() if w["project"] == project.name])
