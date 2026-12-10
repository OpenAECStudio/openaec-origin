"""Voorraad en magazijn: product en artikel, pakken en terugleggen met de scanner, en een magazijn bij een project."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt

from openaec_bouw import profiel, voorraad

TIMMERMAN = "timmerman@voorbeeld.test"
KLANT = "geenmagazijn@voorbeeld.test"


def _code(volgnummer: int) -> str:
	"""Een geldige EAN-13 uit een eigen reeks, zodat de tests niet botsen met wat er op de site al staat."""
	kern = f"2999999{volgnummer:05d}"
	som = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(kern)))
	return kern + str((10 - som % 10) % 10)


EAN, EAN_2, EAN_3, EAN_4, EAN_5 = (_code(n) for n in range(1, 6))


class TestVoorraad(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		voorraad.na_migratie()
		for doctype, veld in (("Voorraadproduct", "ean"), ("Item Barcode", "barcode")):
			frappe.db.delete(doctype, {veld: ("like", "2999999%")})
		self.aan = patch.object(voorraad, "aan", return_value=True)
		self.aan.start()
		# Een bedrijf dat voorraad kan boeken: met een voorraadrekening.
		self.bedrijf = frappe.db.get_value("Company", {"default_inventory_account": ("is", "set"), "stock_adjustment_account": ("is", "set")}, "name")
		self.assertTrue(self.bedrijf, "geen bedrijf met een voorraadrekening op deze site")
		voorraad.zet_bedrijf(self.bedrijf, 1)
		self.werf = self._magazijn("Werf")
		self.artikel = self._artikel("Spaanplaatschroef 4x40 RVS")
		self.product = frappe.get_doc(
			{"doctype": "Voorraadproduct", "productnaam": "Spax 4x40 A2 doos 200", "artikel": self.artikel, "ean": EAN, "aantal_per_verpakking": 200, "merk": "Spax"}
		).insert()
		self._ontvang(self.artikel, self.werf, 1000, 0.02)
		for email, rollen in ((TIMMERMAN, [voorraad.ROL]), (KLANT, [])):
			if not frappe.db.exists("User", email):
				frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0, "roles": [{"role": r} for r in rollen]}).insert(
					ignore_permissions=True
				)

	def tearDown(self):
		self.aan.stop()
		frappe.set_user("Administrator")
		profiel.draai_terug()

	def _magazijn(self, naam):
		return frappe.get_doc(
			{"doctype": "Warehouse", "warehouse_name": f"{naam} {frappe.generate_hash(length=6)}", "company": self.bedrijf, "parent_warehouse": voorraad._wortelmagazijn(self.bedrijf)}
		).insert().name

	def _artikel(self, naam):
		return voorraad._nieuw_artikel(f"{naam} {frappe.generate_hash(length=6)}", None)

	def _ontvang(self, artikel, magazijn, aantal, prijs):
		frappe.get_doc(
			{
				"doctype": "Stock Entry",
				"stock_entry_type": "Material Receipt",
				"purpose": "Material Receipt",
				"company": self.bedrijf,
				"items": [{"item_code": artikel, "qty": aantal, "t_warehouse": magazijn, "basic_rate": prijs}],
			}
		).insert().submit()

	def _project(self):
		return frappe.get_doc({"doctype": "Project", "project_name": f"Woningen {frappe.generate_hash(length=6)}", "company": self.bedrijf}).insert().name

	# --- artikel en product ---

	def test_controlecijfer(self):
		self.assertTrue(voorraad.ean_klopt(EAN))
		self.assertTrue(voorraad.ean_klopt("96385074"))  # EAN-8
		self.assertTrue(voorraad.ean_klopt("4003530000010"))
		self.assertFalse(voorraad.ean_klopt("4003530000011"))
		self.assertFalse(voorraad.ean_klopt("ABC"))
		self.assertEqual(voorraad.schoon(" 4003 5300 00010 "), "4003530000010")

	def test_de_code_van_het_product_staat_ook_op_het_artikel(self):
		self.assertEqual(frappe.db.get_value("Item Barcode", {"barcode": EAN}, "parent"), self.artikel)
		# Een tweede product bij hetzelfde artikel, en dezelfde code kan maar bij één product horen.
		frappe.get_doc({"doctype": "Voorraadproduct", "productnaam": "Huismerk 4x40 doos 500", "artikel": self.artikel, "ean": EAN_2, "aantal_per_verpakking": 500}).insert()
		with self.assertRaises(frappe.UniqueValidationError):
			frappe.get_doc({"doctype": "Voorraadproduct", "productnaam": "Dubbel", "artikel": self.artikel, "ean": EAN, "aantal_per_verpakking": 1}).insert()

	def test_zoeken_op_product_streepjescode_en_artikelcode(self):
		frappe.set_user(TIMMERMAN)
		gevonden = voorraad.zoek(EAN, self.werf)
		self.assertEqual((gevonden["gevonden"], gevonden["artikel"]["code"], gevonden["per_verpakking"], gevonden["ligt"]), (True, self.artikel, 200.0, 1000.0))
		self.assertEqual(gevonden["product"]["productnaam"], "Spax 4x40 A2 doos 200")
		op_artikel = voorraad.zoek(self.artikel)
		self.assertEqual((op_artikel["gevonden"], op_artikel["product"], op_artikel["per_verpakking"], op_artikel["ligt"]), (True, None, 1.0, None))
		self.assertFalse(voorraad.zoek("0000000000000")["gevonden"])

	# --- de scanner ---

	def test_pakken_boekt_de_verpakking_af_op_het_project(self):
		project = self._project()
		frappe.set_user(TIMMERMAN)
		uit = voorraad.pak(EAN, 3, self.werf, project)
		self.assertEqual((uit["geboekt"], uit["aantal"], uit["ligt"], uit["terug"]), (True, 600.0, 400.0, False))
		se = frappe.get_doc("Stock Entry", uit["boeking"])
		self.assertEqual((se.docstatus, se.purpose, se.project, se.xyz_uit_scanner, se.owner), (1, "Material Issue", project, 1, TIMMERMAN))
		self.assertEqual((se.items[0].s_warehouse, se.items[0].project, flt(se.items[0].qty)), (self.werf, project, 600.0))

	def test_los_pakken_telt_in_de_eenheid_van_het_artikel(self):
		frappe.set_user(TIMMERMAN)
		self.assertEqual(voorraad.pak(EAN, 25, self.werf, los=1)["ligt"], 975.0)

	def test_terugleggen_komt_erbij_tegen_de_waarde_van_het_magazijn(self):
		frappe.set_user(TIMMERMAN)
		voorraad.pak(EAN, 2, self.werf)
		uit = voorraad.pak(EAN, 1, self.werf, terug=1)
		self.assertEqual((uit["geboekt"], uit["ligt"], uit["terug"]), (True, 800.0, True))
		se = frappe.get_doc("Stock Entry", uit["boeking"])
		self.assertEqual((se.purpose, se.items[0].t_warehouse), ("Material Receipt", self.werf))
		self.assertAlmostEqual(flt(se.items[0].basic_rate), 0.02)

	def test_te_veel_pakken_houdt_niemand_tegen_maar_wordt_niet_geboekt(self):
		frappe.set_user(TIMMERMAN)
		uit = voorraad.pak(EAN, 6, self.werf)  # 1200 van de 1000
		self.assertEqual((uit["geboekt"], uit["ligt"]), (False, 1000.0))
		self.assertTrue(uit["melding"])
		self.assertEqual(frappe.db.get_value("Stock Entry", uit["boeking"], ["docstatus", "xyz_scanner_melding"]), (0, uit["melding"]))
		frappe.set_user("Administrator")
		self.assertIn(uit["boeking"], [w.name for w in voorraad.overzicht()["wacht"]])

	def test_fouten_in_de_invoer(self):
		frappe.set_user(TIMMERMAN)
		for args in ((EAN, 0, self.werf), (EAN, 1, None), ("0000000000000", 1, self.werf), (EAN, 1, self.werf, "Bestaat niet")):
			with self.subTest(args=args), self.assertRaises(frappe.ValidationError):
				voorraad.pak(*args)

	def test_onbekende_code_wordt_een_product_bij_een_nieuw_of_bestaand_artikel(self):
		frappe.set_user(TIMMERMAN)
		nieuw = voorraad.nieuw_product(EAN_3, "Kit transparant koker 310 ml", nieuw_artikel="Siliconenkit transparant", aantal_per_verpakking=1)
		self.assertEqual(frappe.db.get_value("Item", nieuw["artikel"], ["item_name", "is_stock_item"]), ("Siliconenkit transparant", 1))
		self.assertEqual(voorraad.zoek(EAN_3)["artikel"]["code"], nieuw["artikel"])
		bij = voorraad.nieuw_product(EAN_4, "Kit transparant doos 12", artikel=nieuw["artikel"], aantal_per_verpakking=12)
		self.assertEqual((bij["artikel"], voorraad.zoek(EAN_4)["per_verpakking"]), (nieuw["artikel"], 12.0))
		self.assertIn(nieuw["artikel"], [a["code"] for a in voorraad.zoek_artikel("siliconenkit")])
		with self.assertRaises(frappe.ValidationError):
			voorraad.nieuw_product(EAN, "Bestaat al", artikel=self.artikel)
		with self.assertRaises(frappe.ValidationError):
			voorraad.nieuw_product(EAN_5, "Zonder artikel")

	# --- wie en wanneer ---

	def test_alleen_met_de_rol_en_alleen_als_de_module_aan_staat(self):
		frappe.set_user(KLANT)
		self.assertEqual(voorraad.start(), {"aan": True, "mag": False})
		for functie, args in ((voorraad.zoek, (EAN,)), (voorraad.pak, (EAN, 1, self.werf)), (voorraad.overzicht, ()), (voorraad.projectmagazijn, (self._project_als_beheerder(),))):
			with self.subTest(functie=functie.__name__), self.assertRaises(frappe.PermissionError):
				functie(*args)
		frappe.set_user(TIMMERMAN)
		begin = voorraad.start()
		self.assertTrue(begin["aan"] and begin["mag"])
		self.assertIn(self.werf, [m["name"] for m in begin["magazijnen"]])
		with self.assertRaises(frappe.PermissionError):
			voorraad.overzicht()  # de scanner is geen kantoor
		self.aan.stop()
		try:
			profiel._bewaar_aan(set(profiel.ingeschakeld() or []) - {voorraad.MODULE})  # ook als de site hem aan heeft
			self.assertFalse(voorraad.aan())
			self.assertEqual(voorraad.start(), {"aan": False, "mag": True})
			with self.assertRaises(frappe.ValidationError):
				voorraad.pak(EAN, 1, self.werf)
			frappe.set_user("Administrator")
			self.assertEqual(voorraad.overzicht(), {"aan": False, "mag_aanzetten": True})
			self.assertEqual(voorraad.bij_project(self._project()), {"aan": False})
			profiel.zet_module("voorraad", 1)
			self.assertTrue(voorraad.aan())
		finally:
			self.aan.start()

	def _project_als_beheerder(self):
		gebruiker = frappe.session.user
		frappe.set_user("Administrator")
		try:
			return self._project()
		finally:
			frappe.set_user(gebruiker)

	# --- een magazijn bij een project ---

	def test_container_bij_een_project_met_standaardvoorraad(self):
		project = self._project()
		kit = self._artikel("Montagekit")
		self._ontvang(kit, self.werf, 10, 4.5)
		sjabloon = frappe.get_doc(
			{
				"doctype": "Standaardvoorraad",
				"titel": f"Container woningbouw {frappe.generate_hash(length=6)}",
				"regels": [{"artikel": self.artikel, "aantal": 400}, {"artikel": kit, "aantal": 6}],
			}
		).insert()
		uit = voorraad.projectmagazijn(project, standaardvoorraad=sjabloon.name, uit_magazijn=self.werf, boek=1)
		self.assertEqual((uit["geboekt"], uit["tekort"]), (True, []))
		self.assertEqual(frappe.db.get_value("Warehouse", uit["magazijn"], ["xyz_project", "xyz_standaardvoorraad", "company"]), (project, sjabloon.name, self.bedrijf))
		self.assertEqual((voorraad._ligt(self.artikel, uit["magazijn"]), voorraad._ligt(kit, uit["magazijn"]), voorraad._ligt(self.artikel, self.werf)), (400.0, 6.0, 600.0))
		# Nog een keer: hetzelfde magazijn, geen tweede.
		self.assertEqual(voorraad.projectmagazijn(project)["magazijn"], uit["magazijn"])
		bij = voorraad.bij_project(project)
		self.assertEqual([(m["name"], m["artikelen"]) for m in bij["magazijnen"]], [(uit["magazijn"], 2)])
		self.assertAlmostEqual(bij["magazijnen"][0]["waarde"], 400 * 0.02 + 6 * 4.5)
		# De scanner zet een magazijn bij een project vooraan.
		self.assertEqual(voorraad._magazijnen()[0]["project"] is not None, True)

	def test_standaardvoorraad_met_tekort_blijft_als_concept_staan(self):
		project = self._project()
		sjabloon = frappe.get_doc({"doctype": "Standaardvoorraad", "titel": f"Te veel {frappe.generate_hash(length=6)}", "regels": [{"artikel": self.artikel, "aantal": 5000}]}).insert()
		uit = voorraad.projectmagazijn(project, standaardvoorraad=sjabloon.name, uit_magazijn=self.werf, boek=1)
		self.assertEqual((uit["geboekt"], uit["tekort"]), (False, [{"artikel": self.artikel, "nodig": 5000.0, "ligt": 1000.0}]))
		self.assertEqual(frappe.db.get_value("Stock Entry", uit["boeking"], "docstatus"), 0)
		with self.assertRaises(frappe.ValidationError):
			voorraad.projectmagazijn(project, standaardvoorraad=sjabloon.name)  # zonder magazijn om uit te vullen

	def test_bedrijf_zonder_voorraadrekening_krijgt_uitleg(self):
		kaal = frappe.get_doc({"doctype": "Company", "company_name": f"Kaal {frappe.generate_hash(length=5)}", "default_currency": "EUR", "country": "Netherlands"})
		kaal.flags.ignore_permissions = True
		kaal.insert()
		frappe.db.set_value("Company", kaal.name, {"enable_perpetual_inventory": 1, "default_inventory_account": None})
		self.assertNotIn(kaal.name, voorraad.niet_ingericht())  # houdt geen voorraad bij: dan is er ook niets in te richten
		voorraad.zet_bedrijf(kaal.name, 1)
		for rekening in frappe.get_all("Account", filters={"company": kaal.name, "account_type": "Stock"}, pluck="name"):
			frappe.db.set_value("Account", rekening, "account_type", "")
		self.assertIn(kaal.name, voorraad.niet_ingericht())
		self.assertNotIn(self.bedrijf, voorraad.niet_ingericht())
		magazijn = frappe.db.get_value("Warehouse", {"company": kaal.name, "is_group": 0}, "name")
		with self.assertRaises(frappe.ValidationError) as fout:
			voorraad.pak(EAN, 1, magazijn)
		self.assertIn("voorraadrekening", str(fout.exception))
		project = frappe.get_doc({"doctype": "Project", "project_name": f"Kaal project {frappe.generate_hash(length=5)}", "company": kaal.name}).insert().name
		with self.assertRaises(frappe.ValidationError) as fout:
			voorraad.projectmagazijn(project)
		self.assertIn("voorraadrekening", str(fout.exception))

	def test_een_bedrijf_dat_geen_voorraad_bijhoudt_doet_niet_mee(self):
		project = self._project()
		self.assertTrue(voorraad.bij_project(project)["aan"])
		self.assertEqual(voorraad.zet_bedrijf(self.bedrijf, 0), {"bedrijf": self.bedrijf, "aan": False})
		self.assertNotIn(self.bedrijf, voorraad.bedrijven())
		self.assertNotIn(self.werf, [m["name"] for m in voorraad._magazijnen()])
		self.assertEqual(voorraad.bij_project(project), {"aan": False})
		self.assertIn({"naam": self.bedrijf, "aan": False}, voorraad.overzicht()["bedrijven"])
		for functie, args in ((voorraad.pak, (EAN, 1, self.werf)), (voorraad.projectmagazijn, (project,))):
			with self.subTest(functie=functie.__name__), self.assertRaises(frappe.ValidationError) as fout:
				functie(*args)
			self.assertIn("houdt geen voorraad bij", str(fout.exception))
		# De voorraad zelf blijft staan; weer aanzetten en alles doet weer mee.
		self.assertEqual(voorraad._ligt(self.artikel, self.werf), 1000.0)
		voorraad.zet_bedrijf(self.bedrijf, 1)
		self.assertIn(self.werf, [m["name"] for m in voorraad._magazijnen()])
		frappe.set_user(TIMMERMAN)
		with self.assertRaises(frappe.PermissionError):
			voorraad.zet_bedrijf(self.bedrijf, 0)

	def test_overzicht_per_magazijn(self):
		alles = voorraad.overzicht(self.werf)
		rij = next(m for m in alles["magazijnen"] if m["name"] == self.werf)
		self.assertEqual((rij["artikelen"], rij["negatief"]), (1, 0))
		self.assertAlmostEqual(rij["waarde"], 20.0)
		self.assertEqual([(r.artikel, flt(r.aantal)) for r in alles["regels"]], [(self.artikel, 1000.0)])
		self.assertGreaterEqual(alles["producten"], 1)


class TestDemoMagazijn(IntegrationTestCase):
	"""Het demonstratiebedrijf: de aannemer met een werf en containers, en bedrijven die geen voorraad bijhouden."""

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		from openaec_bouw import demo

		frappe.set_user("Administrator")
		self.bouw = next(b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "bouw")
		if not frappe.db.exists("Company", self.bouw):
			self.skipTest("het demonstratiebedrijf staat niet op deze site")

	def tearDown(self):
		frappe.set_user("Administrator")
		profiel.draai_terug()

	def test_werf_containers_en_verbruik_geboekt(self):
		from openaec_bouw import demo, demo_magazijn

		# Opnieuw beginnen: eerdere demonstratiemutaties van het magazijn tellen niet mee in deze test.
		frappe.db.delete("Stock Entry", {"company": self.bouw, "remarks": ("like", f"%{demo.MERK}%"), "docstatus": 0})
		if frappe.db.exists("Stock Entry", {"company": self.bouw, "remarks": ("like", f"%{demo.MERK}%"), "docstatus": 1}):
			self.skipTest("het magazijn van het demonstratiebedrijf is hier al geboekt")
		uit = demo_magazijn.maak(boek=1)
		self.assertEqual(uit["geboekt"], uit["mutaties"])
		self.assertGreater(uit["gepakt"], 100)
		self.assertGreater(uit["waarde"], 5000)
		# Wie voorraad bijhoudt en wie niet.
		self.assertIn(self.bouw, voorraad.bedrijven())
		holding = next(b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "holding")
		self.assertNotIn(holding, voorraad.bedrijven())
		# De werf en de containers, elk bij een project, en nergens een negatieve voorraad.
		eigen = [m for m in voorraad.overzicht()["magazijnen"] if m["bedrijf"] == self.bouw and m["artikelen"]]
		self.assertEqual(len(eigen), uit["magazijnen"])
		self.assertEqual(sum(1 for m in eigen if m["project"]), uit["magazijnen"] - 1)
		self.assertEqual(sum(m["negatief"] for m in eigen), 0)
		self.assertAlmostEqual(sum(m["waarde"] for m in eigen), uit["waarde"], places=1)
		# Een product uit de container is te scannen, en het verbruik staat op het project.
		container = next(m for m in eigen if m["project"])
		gevonden = voorraad.zoek(demo_magazijn._ean(1), container["name"])
		self.assertEqual((gevonden["artikel"]["code"], gevonden["per_verpakking"]), ("BM-SP440", 200.0))
		self.assertTrue(frappe.db.exists("Stock Entry", {"project": container["project"], "purpose": "Material Issue", "xyz_uit_scanner": 1, "docstatus": 1}))
		# Nog een keer draaien maakt niets dubbel.
		self.assertEqual(demo_magazijn.maak(boek=1)["mutaties"], "bestond al")

	def test_code_uit_de_reeks_29_met_een_juist_controlecijfer(self):
		from openaec_bouw import demo_magazijn

		codes = [demo_magazijn._ean(n) for n in range(1, 40)]
		self.assertTrue(all(voorraad.ean_klopt(c) and c.startswith("29") for c in codes))
		self.assertEqual(len(set(codes)), len(codes))
