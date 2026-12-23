"""De boom van mogelijkheden: de boom klopt met de app, en de stand volgt modules, apps en de routekaart."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import mogelijkheden, profiel


def _vind(overzicht: dict, pad: str) -> dict:
	tak, *rest = pad.split("/")
	onderdelen = next(t for t in overzicht["takken"] if t["id"] == tak)["onderdelen"]
	for stap in rest:
		onderdeel = next(o for o in onderdelen if o["id"] == stap)
		onderdelen = onderdeel["onderdelen"]
	return onderdeel


class TestMogelijkheden(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		profiel.draai_terug()

	def test_boom_klopt(self):
		takken = mogelijkheden.boom()
		self.assertEqual(len({t["id"] for t in takken}), len(takken))
		paden, gebruikt = set(), set()
		for tak in takken:
			self.assertTrue(tak["titel"] and tak["onderdelen"], tak["id"])
			for pad, onderdeel in mogelijkheden.loop(tak["onderdelen"], (tak["id"],)):
				self.assertNotIn(pad, paden, f"dubbel onderdeel {'/'.join(pad)}")
				paden.add(pad)
				self.assertTrue(onderdeel["titel"] and onderdeel["omschrijving"], "/".join(pad))
				bronnen = [b for b in mogelijkheden.BRONNEN if b in onderdeel]
				self.assertLessEqual(len(bronnen), 1, f"{'/'.join(pad)} heeft meer dan één bron")
				# Wat direct aan een tak hangt, zegt zelf waar het vandaan komt.
				if len(pad) == 2:
					self.assertTrue(bronnen, f"{'/'.join(pad)} heeft geen bron")
				if "module" in onderdeel:
					gebruikt.add(onderdeel["module"])
		# Elke module van de app hangt in de boom, en de boom noemt geen module die er niet is.
		self.assertEqual(gebruikt, set(profiel.modules()))

	def test_per_bedrijf_is_een_veld(self):
		velden = {f.fieldname for f in frappe.get_meta("Bedrijfsinstellingen").fields if f.fieldtype == "Check"}
		for tak in mogelijkheden.boom():
			for pad, onderdeel in mogelijkheden.loop(tak["onderdelen"], (tak["id"],)):
				if onderdeel.get("per_bedrijf"):
					self.assertIn(onderdeel["per_bedrijf"], velden, "/".join(pad))

	def test_stand_volgt_module(self):
		with patch.object(profiel, "ingeschakeld", return_value=["basis"]):
			uit = mogelijkheden.overzicht()
			self.assertEqual(_vind(uit, "bedrijf/basis")["stand"], "aan")
			magazijn = _vind(uit, "voorraad/magazijn")
			self.assertEqual(magazijn["stand"], "uit")
			self.assertTrue(magazijn["schakelbaar"])
			self.assertNotIn("open", magazijn)
			# Onderdelen zonder eigen bron volgen de ouder; wat nog komt, blijft "komt".
			self.assertEqual(_vind(uit, "voorraad/magazijn/scanner")["stand"], "uit")
			self.assertEqual(_vind(uit, "voorraad/magazijn/telronde")["stand"], "uit")
			self.assertEqual(_vind(uit, "website/eigen-app")["stand"], "komt")
			self.assertFalse(mogelijkheden.staat_aan("voorraad/magazijn/scanner"))
		with patch.object(profiel, "ingeschakeld", return_value=["basis", "voorraad"]):
			uit = mogelijkheden.overzicht()
			magazijn = _vind(uit, "voorraad/magazijn")
			self.assertEqual(magazijn["stand"], "aan")
			self.assertEqual(magazijn["open"], "/desk/magazijn")
			self.assertEqual({b["naam"] for b in magazijn["bedrijven"]}, set(frappe.get_all("Company", pluck="name")))
			self.assertEqual(_vind(uit, "voorraad/magazijn/scanner")["stand"], "aan")
			self.assertEqual(_vind(uit, "codes/streepjescodes")["stand"], "aan")
			self.assertTrue(mogelijkheden.staat_aan("voorraad/magazijn/scanner"))
			self.assertTrue(mogelijkheden.staat_aan("voorraad/magazijn/telronde"))
			self.assertFalse(mogelijkheden.staat_aan("website/eigen-app"))
			self.assertFalse(mogelijkheden.staat_aan("voorraad/bestaat-niet"))

	def test_stand_volgt_app(self):
		with patch.object(frappe, "get_installed_apps", return_value=["frappe", "erpnext", "hrms", "openaec_bouw"]):
			uit = mogelijkheden.overzicht()
			self.assertEqual(_vind(uit, "projecten/werkschermen")["stand"], "ontbreekt")
			self.assertEqual(_vind(uit, "projecten/aannemerij/calculatie")["stand"], "ontbreekt")
			self.assertEqual(_vind(uit, "communicatie/e-mail")["stand"], "altijd")
			self.assertEqual(_vind(uit, "communicatie/e-mail/post")["stand"], "ontbreekt")
			self.assertEqual(_vind(uit, "financien/btw/btw-aangifte")["stand"], "altijd")
			self.assertEqual(_vind(uit, "financien/btw/digipoort")["stand"], "komt")
		with patch.object(frappe, "get_installed_apps", return_value=["frappe", "erpnext", "hrms", "openaec_bouw", "y_next"]):
			self.assertEqual(_vind(mogelijkheden.overzicht(), "projecten/werkschermen")["stand"], "altijd")
		# Een module die op een app wacht, is niet te schakelen.
		with patch.object(frappe, "get_installed_apps", return_value=["frappe", "erpnext", "openaec_bouw"]):
			loon = _vind(mogelijkheden.overzicht(), "personeel/loon")
			self.assertEqual(loon["vereist"], ["hrms"])
			self.assertFalse(loon["schakelbaar"])

	def test_telling_telt_alles(self):
		uit = mogelijkheden.overzicht()
		aantal = sum(1 for tak in mogelijkheden.boom() for _ in mogelijkheden.loop(tak["onderdelen"]))
		self.assertEqual(sum(uit["telling"].values()), aantal)
		self.assertEqual(sum(sum(t["telling"].values()) for t in uit["takken"]), aantal)

	def test_alleen_beheerder_schakelt(self):
		gebruiker = "mogelijkheden-test@example.com"
		if not frappe.db.exists("User", gebruiker):
			frappe.get_doc({"doctype": "User", "email": gebruiker, "first_name": "Test", "send_welcome_email": 0, "roles": [{"role": "Projects User"}]}).insert(ignore_permissions=True)
		frappe.set_user(gebruiker)
		uit = mogelijkheden.overzicht()
		self.assertFalse(uit["beheerder"])
		self.assertFalse(_vind(uit, "voorraad/magazijn")["schakelbaar"])
		self.assertRaises(frappe.PermissionError, profiel.zet_module, "voorraad", 1)

	def test_portaalgebruiker_ziet_niets(self):
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, mogelijkheden.overzicht)


class TestMogelijkhedenPerBedrijf(IntegrationTestCase):
	"""Een bedrijf in een groep zet voor zichzelf uit wat het niet gebruikt; de omgeving en de andere bedrijven houden het."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		bestaand = frappe.get_all("Company", pluck="name", order_by="name")
		if not bestaand:
			# Eén keer en vastgelegd: elke test draait zijn eigen wijzigingen terug, en een bedrijf half terugdraaien kan niet.
			frappe.get_doc({"doctype": "Company", "company_name": "Proefbedrijf Mogelijkheden BV", "abbr": "PBM", "default_currency": "EUR", "country": "Netherlands"}).insert()
			frappe.db.commit()
		cls.bedrijf = bestaand[0] if bestaand else "Proefbedrijf Mogelijkheden BV"

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		profiel.draai_terug()

	def test_bedrijf_zet_een_module_voor_zichzelf_uit(self):
		with patch.object(profiel, "ingeschakeld", return_value=["basis", "projecten"]):
			self.assertTrue(mogelijkheden.staat_aan("projecten/projecten", self.bedrijf))
			mogelijkheden.zet_bij_bedrijf(self.bedrijf, "projecten/projecten", 0)
			self.assertEqual(mogelijkheden.uit_bij(self.bedrijf), {"projecten/projecten"})
			self.assertFalse(mogelijkheden.staat_aan("projecten/projecten", self.bedrijf))
			# De omgeving zelf heeft de module nog.
			self.assertTrue(mogelijkheden.staat_aan("projecten/projecten"))
			self.assertEqual(_vind(mogelijkheden.overzicht(), "projecten/projecten")["stand"], "aan")
			bij = _vind(mogelijkheden.overzicht(self.bedrijf), "projecten/projecten")
			self.assertEqual(bij["stand"], "uit")
			self.assertFalse(bij["bij_bedrijf"])
			self.assertTrue(bij["bedrijf_schakelbaar"])
			# De module zelf zet je bij de groep aan of uit, niet bij een bedrijf.
			self.assertFalse(bij["schakelbaar"])
			mogelijkheden.zet_bij_bedrijf(self.bedrijf, "projecten/projecten", 1)
			self.assertEqual(_vind(mogelijkheden.overzicht(self.bedrijf), "projecten/projecten")["stand"], "aan")
			self.assertEqual(mogelijkheden.uit_bij(self.bedrijf), set())

	def test_soort_bedrijf_zet_in_een_keer(self):
		mogelijkheden.kies_bedrijfstype(self.bedrijf, "Handel")
		self.assertEqual(mogelijkheden.uit_bij(self.bedrijf), set(mogelijkheden.uit_voor_type("Handel")))
		self.assertIn("projecten/uitvoering", mogelijkheden.uit_bij(self.bedrijf))
		self.assertEqual(frappe.db.get_value("Bedrijfsinstellingen", self.bedrijf, ["bedrijfstype", "voorraadbeheer"]), ("Handel", 1))
		self.assertEqual(mogelijkheden.overzicht(self.bedrijf)["bedrijfstype"], "Handel")
		# Een ander soort overschrijft wat eerder per onderdeel gekozen was.
		mogelijkheden.zet_bij_bedrijf(self.bedrijf, "projecten/uitvoering", 1)
		mogelijkheden.kies_bedrijfstype(self.bedrijf, "Aannemer")
		self.assertEqual(mogelijkheden.uit_bij(self.bedrijf), {"projecten/ontwerp"})
		with self.assertRaises(frappe.ValidationError):
			mogelijkheden.kies_bedrijfstype(self.bedrijf, "Bakker")

	def test_elk_soort_noemt_alleen_bestaande_onderdelen(self):
		paden = {"/".join(pad) for tak in mogelijkheden.boom() for pad, _ in mogelijkheden.loop(tak["onderdelen"], (tak["id"],))}
		for soort, regels in mogelijkheden.BEDRIJFSTYPEN.items():
			self.assertLessEqual(set(regels["uit"]), paden, soort)

	def test_ook_wat_altijd_aan_staat(self):
		mogelijkheden.zet_bij_bedrijf(self.bedrijf, "projecten/onderhanden-werk", 0)
		bij = _vind(mogelijkheden.overzicht(self.bedrijf), "projecten/onderhanden-werk")
		self.assertEqual(bij["stand"], "uit")
		self.assertNotIn("open", bij)
		self.assertEqual(_vind(mogelijkheden.overzicht(), "projecten/onderhanden-werk")["stand"], "altijd")

	def test_wat_eronder_hangt_volgt(self):
		with patch.object(profiel, "ingeschakeld", return_value=["basis", "voorraad"]):
			# Het magazijn heeft een eigen vinkje: uit tot het bedrijf het aanzet.
			mogelijkheden.zet_bij_bedrijf(self.bedrijf, "voorraad/magazijn", 1)
			self.assertEqual(frappe.db.get_value("Bedrijfsinstellingen", self.bedrijf, "voorraadbeheer"), 1)
			self.assertTrue(mogelijkheden.staat_aan("voorraad/magazijn/scanner", self.bedrijf))
			mogelijkheden.zet_bij_bedrijf(self.bedrijf, "voorraad/magazijn", 0)
			self.assertFalse(mogelijkheden.staat_aan("voorraad/magazijn/scanner", self.bedrijf))
			uit = mogelijkheden.overzicht(self.bedrijf)
			self.assertEqual(_vind(uit, "voorraad/magazijn/scanner")["stand"], "uit")
			self.assertRaises(frappe.ValidationError, mogelijkheden.zet_bij_bedrijf, self.bedrijf, "voorraad/magazijn/scanner", 1)

	def test_wat_op_de_omgeving_uit_staat_blijft_uit(self):
		with patch.object(profiel, "ingeschakeld", return_value=["basis"]):
			self.assertRaises(frappe.ValidationError, mogelijkheden.zet_bij_bedrijf, self.bedrijf, "voorraad/magazijn", 1)
			self.assertNotIn("bij_bedrijf", _vind(mogelijkheden.overzicht(self.bedrijf), "voorraad/magazijn"))
		self.assertRaises(frappe.ValidationError, mogelijkheden.zet_bij_bedrijf, self.bedrijf, "bestaat/niet", 0)

	def test_alleen_een_beheerder(self):
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, mogelijkheden.zet_bij_bedrijf, self.bedrijf, "projecten/projecten", 0)

	def test_menu_volgt_het_bedrijf(self):
		with patch.object(profiel, "ingeschakeld", return_value=["basis", "projecten"]):
			self.assertEqual(mogelijkheden.verborgen_menu(self.bedrijf), set())
			mogelijkheden.zet_bij_bedrijf(self.bedrijf, "projecten/projecten", 0)
			mogelijkheden.zet_bij_bedrijf(self.bedrijf, "klanten/verkoop", 0)
			weg = mogelijkheden.verborgen_menu(self.bedrijf)
			self.assertLessEqual({"Project", "Task", "Timesheet", "Customer", "Sales Invoice"}, weg)
			self.assertNotIn("Supplier", weg)
			# Voorraad staat op de omgeving uit: dat menu blijft zoals het was.
			self.assertNotIn("Warehouse", weg)
			regels = [
				{"type": "Link", "link_to": "Project", "child": 0},
				{"type": "Section Break", "label": "Verkoop", "child": 0},
				{"type": "Link", "link_to": "Customer", "child": 1},
				{"type": "Link", "link_to": "Sales Invoice", "child": 1},
				{"type": "Section Break", "label": "Inkoop", "child": 0},
				{"type": "Link", "link_to": "Supplier", "child": 1},
			]
			bootinfo = frappe._dict(module_sidebars={mogelijkheden.MENU: {"items": list(regels)}})
			with patch.object(mogelijkheden, "bedrijf_van_gebruiker", return_value=self.bedrijf):
				mogelijkheden.boot(bootinfo)
			# Het kopje Verkoop gaat mee weg: er staat niets meer onder.
			self.assertEqual([r.get("label") or r["link_to"] for r in bootinfo.module_sidebars[mogelijkheden.MENU]["items"]], ["Inkoop", "Supplier"])

	def test_overzicht_volgt_het_bedrijf(self):
		pagina = frappe.as_json({"name": mogelijkheden.MENU, "title": mogelijkheden.MENU, "public": 1})
		voor = mogelijkheden.werkruimte(pagina)
		self.assertIn("Projecten", [s["label"] for s in voor["shortcuts"]["items"]])
		mogelijkheden.zet_bij_bedrijf(self.bedrijf, "projecten/projecten", 0)
		with patch.object(mogelijkheden, "bedrijf_van_gebruiker", return_value=self.bedrijf):
			na = mogelijkheden.werkruimte(pagina)
		self.assertNotIn("Project", [s.get("link_to") for s in na["shortcuts"]["items"]])
		self.assertNotIn("Project Type", [k.get("link_to") for kaart in na["cards"]["items"] for k in kaart["links"]])

	def test_menuregels_bestaan(self):
		"""Elke `menu`-regel in de boom wijst naar iets dat in het menu of het overzicht Bouwbedrijf staat, en hoort bij
		één onderdeel."""
		import json
		from pathlib import Path

		app = Path(mogelijkheden.__file__).parent / "openaec_bouw"
		zijbalk = json.loads((app / "sidebar" / "bouwbedrijf" / "bouwbedrijf.json").read_text())
		werkruimte = json.loads((app / "workspace" / "bouwbedrijf" / "bouwbedrijf.json").read_text())
		bekend = {r.get("link_to") for r in [*zijbalk["items"], *werkruimte["shortcuts"], *werkruimte["links"]]}
		gezien = set()
		for tak in mogelijkheden.boom():
			for pad, onderdeel in mogelijkheden.loop(tak["onderdelen"], (tak["id"],)):
				for regel in onderdeel.get("menu") or []:
					self.assertIn(regel, bekend, "/".join(pad))
					self.assertNotIn(regel, gezien, f"{regel} staat bij meer dan één onderdeel")
					gezien.add(regel)

	def test_demo_noemt_alleen_bestaande_onderdelen(self):
		from openaec_bouw import demo, demo_mogelijkheden

		self.assertEqual(set(demo_mogelijkheden.UIT), {b["sleutel"] for b in demo.BEDRIJVEN})
		paden = {"/".join(pad) for tak in mogelijkheden.boom() for pad, _ in mogelijkheden.loop(tak["onderdelen"], (tak["id"],))}
		for sleutel, lijst in demo_mogelijkheden.UIT.items():
			self.assertLessEqual(set(lijst), paden, sleutel)


class TestLand(IntegrationTestCase):
	"""Een onderdeel van één land geldt alleen voor een bedrijf in dat land."""

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		self.land = frappe.db.get_value("Company", self.bedrijf, "country")

	def tearDown(self):
		frappe.db.rollback()

	def test_nederlands_onderdeel_bij_een_bedrijf_in_een_ander_land(self):
		frappe.db.set_value("Company", self.bedrijf, "country", "Netherlands")
		uit = mogelijkheden.overzicht(self.bedrijf)
		self.assertEqual(uit["land"], "NL")
		btw = _vind(uit, "financien/btw")
		self.assertEqual((btw["stand"], btw["land"]), ("altijd", ["NL"]))
		# Wat eronder hangt, is van hetzelfde land; de rest van de boom is van elk land.
		self.assertEqual(_vind(uit, "financien/btw/btw-aangifte")["land"], ["NL"])
		self.assertNotIn("land", _vind(uit, "projecten/projectbewaking"))
		self.assertTrue(mogelijkheden.staat_aan("projecten/onderaanneming", self.bedrijf))
		self.assertNotIn("Mandagenregister", mogelijkheden.verborgen_menu(self.bedrijf))

		frappe.db.set_value("Company", self.bedrijf, "country", "Germany")
		uit = mogelijkheden.overzicht(self.bedrijf)
		self.assertEqual(uit["land"], "DE")
		self.assertEqual(_vind(uit, "financien/btw")["stand"], "land")
		self.assertEqual(_vind(uit, "financien/btw/btw-aangifte")["stand"], "land")
		self.assertNotIn("open", _vind(uit, "projecten/onderaanneming"))
		self.assertEqual(_vind(uit, "projecten/projectbewaking")["stand"], "altijd")
		self.assertFalse(mogelijkheden.staat_aan("projecten/onderaanneming", self.bedrijf))
		self.assertTrue(mogelijkheden.staat_aan("projecten/projectbewaking", self.bedrijf))
		self.assertIn("Mandagenregister", mogelijkheden.verborgen_menu(self.bedrijf))
		self.assertNotIn("Projectbewaking", mogelijkheden.verborgen_menu(self.bedrijf))
		with self.assertRaises(frappe.ValidationError):
			mogelijkheden.zet_bij_bedrijf(self.bedrijf, "projecten/onderaanneming", 1)

	def test_een_bedrijf_zonder_land_telt_overal_mee(self):
		frappe.db.set_value("Company", self.bedrijf, "country", None)
		self.assertTrue(mogelijkheden.staat_aan("projecten/onderaanneming", self.bedrijf))
		self.assertEqual(_vind(mogelijkheden.overzicht(self.bedrijf), "financien/btw")["stand"], "altijd")

	def test_elk_land_in_de_boom_is_een_landcode(self):
		for tak in mogelijkheden.boom():
			for pad, onderdeel in mogelijkheden.loop(tak["onderdelen"], (tak["id"],)):
				for code in mogelijkheden._land(onderdeel):
					self.assertRegex(code, r"^[A-Z]{2}$", "/".join(pad))

	def test_stand_per_land(self):
		"""Nederland is compleet; een ander land heeft de basis en ziet wat er voor dat land nog niet is."""
		self.assertEqual(mogelijkheden.stand_van_land("NL"), "compleet")
		self.assertEqual(mogelijkheden.stand_van_land("DE"), "basis")
		for code in mogelijkheden.landen():
			self.assertRegex(code, r"^[A-Z]{2}$")

		frappe.db.set_value("Company", self.bedrijf, "country", "Netherlands")
		(nl,) = mogelijkheden.overzicht(self.bedrijf)["lokalisatie"]
		self.assertEqual((nl["land"], nl["stand"], nl["bedrijven"], nl["elders"]), ("NL", "compleet", [self.bedrijf], []))
		self.assertGreaterEqual(nl["eigen"], 10)

		frappe.db.set_value("Company", self.bedrijf, "country", "Germany")
		(de,) = mogelijkheden.overzicht(self.bedrijf)["lokalisatie"]
		self.assertEqual((de["land"], de["stand"], de["eigen"]), ("DE", "basis", 0))
		self.assertIn("Btw", de["elders"])
		self.assertEqual(len(de["elders"]), nl["eigen"])

		frappe.db.set_value("Company", self.bedrijf, "country", None)
		self.assertEqual(mogelijkheden.overzicht(self.bedrijf)["lokalisatie"], [])
