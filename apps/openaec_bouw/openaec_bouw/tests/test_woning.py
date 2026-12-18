"""De koper en zijn woning: wat het bedrijf toestaat, zelf kiezen, inrichten, de regellijst, delen en het model."""

import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import kopers, portaal, woning


class _Antwoord:
	def __init__(self, status, inhoud=None):
		self.status_code, self._inhoud = status, inhoud or {}

	def json(self):
		return self._inhoud


class TestWoning(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		kopers.na_migratie()
		woning.na_migratie()
		frappe.db.delete("Goedkeuringsregel")
		frappe.db.delete("Regelpunt")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		self.project = frappe.get_doc({"doctype": "Project", "project_name": "Proefrij " + frappe.generate_hash(length=5), "company": self.bedrijf, "xyz_koper_kiest": 1, "xyz_koper_richt_in": 1, "xyz_koper_regellijst": 1, "xyz_koper_deelt": 1}).insert().name
		self.type = frappe.get_doc(
			{
				"doctype": "Woningtype", "typenaam": "Rij", "project": self.project, "basisprijs": 300000, "model_repo": "bouw/proefrij", "model_pad": "modellen/rij.ifc",
				"ruimtes": [
					{"ruimte": "Woonkamer", "verdieping": "Begane grond", "soort": "Woonkamer", "breedte": 5, "diepte": 4, "hoogte": 2.5, "ramen": 1},
					{"ruimte": "Woonkamer", "verdieping": "Begane grond", "soort": "Woonkamer", "breedte": 5, "diepte": 6, "hoogte": 2.5, "ramen": 2, "optie_code": "A1"},
					{"ruimte": "Slaapkamer", "verdieping": "Verdieping", "soort": "Slaapkamer", "breedte": 3, "diepte": 4, "hoogte": 2.5, "ramen": 1},
					{"ruimte": "Tuin", "verdieping": "Buiten", "soort": "Tuin", "breedte": 5, "diepte": 8},
				],
			}
		).insert().name
		self.aanbouw = self._optie("Aanbouw", 20000, code="A1", categorie="Uitbouw", model_pad="opties/aanbouw.ifc")
		self.keuken = self._optie("Keuken comfort", 6000, code="K2", categorie="Keuken")
		self.bad = self._optie("Ligbad", 4000, code="B1", categorie="Badkamer", koper_kiest=0)
		self.klant, self.koper = self._koper("a")
		self.bn = frappe.get_doc({"doctype": "Bouwnummer", "nummer": "1", "project": self.project, "woningtype": self.type, "koper": self.klant}).insert().name
		self.vloer = frappe.get_doc({"doctype": "Afwerking", "titel": "Proefparket", "onderdeel": "Vloer", "kleur": "#c9a26b", "richtprijs": 50, "eenheid": "m²"}).insert().name
		self.wand = frappe.get_doc({"doctype": "Afwerking", "titel": "Proefsaus", "onderdeel": "Wand"}).insert().name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _optie(self, titel, prijs, **velden):
		return frappe.get_doc({"doctype": "Kopersoptie", "titel": titel, "woningtype": self.type, "prijs": prijs, **velden}).insert().name

	def _koper(self, letter):
		"""Een klant met een portaalgebruiker die toegang heeft tot het project."""
		email = f"koper-{letter}-{frappe.generate_hash(length=6)}@voorbeeld.test".lower()
		klant = frappe.get_doc({"doctype": "Customer", "customer_name": f"Proefkoper {letter} {frappe.generate_hash(length=5)}"}).insert().name
		frappe.get_doc({"doctype": "User", "email": email, "first_name": f"Koper {letter}", "user_type": "Website User", "send_welcome_email": 0}).insert()
		frappe.get_doc({"doctype": "Portaaltoegang", "project": self.project, "klant": klant, "rol": "Koper", "email": email, "actief": 1}).insert()
		return klant, email

	def test_alleen_de_eigen_koper_en_alleen_wat_aan_staat(self):
		_ander_klant, ander = self._koper("b")
		frappe.set_user(ander)
		with self.assertRaises(frappe.PermissionError):
			woning.scherm(self.bn)
		with self.assertRaises(frappe.PermissionError):
			woning.bewaar_inrichting(self.bn, [])
		frappe.set_user(self.koper)
		self.assertEqual(woning.scherm(self.bn).soort, "klant")
		frappe.set_user("Administrator")
		frappe.db.set_value("Project", self.project, {"xyz_koper_richt_in": 0, "xyz_koper_deelt": 0})
		frappe.set_user(self.koper)
		s = woning.scherm(self.bn)
		self.assertEqual((s.mag.kiest, s.mag.richt_in, s.afwerkingen, s.delingen), (True, False, [], []))
		with self.assertRaises(frappe.PermissionError):
			woning.bewaar_inrichting(self.bn, [])
		with self.assertRaises(frappe.PermissionError):
			woning.deel(self.bn, "Keukenzaak")

	def test_de_koper_kiest_zelf_en_dat_is_zijn_akkoord(self):
		frappe.get_doc({"doctype": "Goedkeuringsregel", "titel": "Optie", "soort": "Kopersoptie", "partijen": [{"partij": "Koper", "verplicht": 1}]}).insert()
		frappe.set_user(self.koper)
		uit = woning.portaal_kies(self.bn, self.aanbouw)
		self.assertEqual((uit["gekozen"], uit["status"]), (True, "Goedgekeurd"))
		self.assertEqual(frappe.db.get_value("Bouwnummer", self.bn, "totaal"), 320000)
		# Wat samen met de begeleider gaat, kiest de koper niet zelf; en wat definitief is, haalt hij niet meer weg.
		with self.assertRaises(frappe.ValidationError):
			woning.portaal_kies(self.bn, self.bad)
		with self.assertRaises(frappe.ValidationError):
			woning.portaal_kies(self.bn, self.aanbouw, 0)
		lijst = {o["name"]: o for o in woning.scherm(self.bn).opties}
		self.assertEqual((lijst[self.aanbouw]["status"], lijst[self.aanbouw]["weg_te_halen"], lijst[self.keuken]["te_kiezen"], lijst[self.bad]["te_kiezen"]), ("Goedgekeurd", False, True, False))

	def test_wacht_de_optie_op_een_ander_dan_kan_de_koper_haar_nog_weghalen(self):
		frappe.get_doc({"doctype": "Goedkeuringsregel", "titel": "Optie", "soort": "Kopersoptie", "partijen": [{"partij": "Koper", "verplicht": 1}, {"partij": "Projectleider", "verplicht": 1}]}).insert()
		frappe.set_user(self.koper)
		uit = woning.portaal_kies(self.bn, self.keuken)
		self.assertEqual(uit["status"], "In goedkeuring")
		rijen = {g.partij: g.status for g in frappe.get_doc("Wijziging", uit["wijziging"]).goedkeuringen}
		self.assertEqual(rijen, {"Koper": "Akkoord", "Projectleider": "Open"})
		self.assertFalse(woning.portaal_kies(self.bn, self.keuken, 0)["gekozen"])
		self.assertEqual(frappe.db.get_value("Wijziging", uit["wijziging"], "status"), "Vervallen")

	def test_een_optie_verandert_de_ruimtes(self):
		self.assertEqual([(r.ruimte, r.oppervlakte, r.ramen) for r in woning.ruimtes(self.bn)], [("Woonkamer", 20, 1), ("Slaapkamer", 12, 1), ("Tuin", 40, 0)])
		kopers.kies_optie(self.bn, self.aanbouw)
		kamer = woning.ruimtes(self.bn)[0]
		self.assertEqual((kamer.ruimte, kamer.oppervlakte, kamer.omtrek, kamer.wand, kamer.ramen), ("Woonkamer", 30, 22, 55, 2))
		self.assertEqual(len(woning.ruimtes(self.bn)), 3)

	def test_inrichting_blijft_bewaard(self):
		frappe.set_user(self.koper)
		uit = woning.bewaar_inrichting(self.bn, json.dumps([
			{"ruimte": "Woonkamer", "onderdeel": "Vloer", "afwerking": self.vloer, "notitie": "Bank links"},
			{"ruimte": "Woonkamer", "onderdeel": "Wand", "afwerking": self.wand},
			{"ruimte": "Kelder", "onderdeel": "Vloer", "afwerking": self.vloer},
			{"ruimte": "Slaapkamer", "onderdeel": "Dak", "afwerking": self.vloer},
		]))
		self.assertEqual(uit["keuzes"], 2)
		keuze = woning.scherm(self.bn).inrichting["Woonkamer"]
		self.assertEqual((keuze["Vloer"]["titel"], keuze["Vloer"]["kleur"], keuze["Vloer"]["notitie"], keuze["Wand"]["titel"]), ("Proefparket", "#c9a26b", "Bank links", "Proefsaus"))
		with self.assertRaises(frappe.ValidationError):
			woning.bewaar_inrichting(self.bn, [{"ruimte": "Woonkamer", "onderdeel": "Wand", "afwerking": self.vloer}])
		# Opnieuw bewaren vervangt; er komt geen tweede document.
		woning.bewaar_inrichting(self.bn, [{"ruimte": "Slaapkamer", "onderdeel": "Vloer", "afwerking": self.vloer}])
		self.assertEqual(list(woning.inrichting(self.bn)), ["Slaapkamer"])
		self.assertEqual(frappe.db.count("Woninginrichting", {"bouwnummer": self.bn}), 1)

	def test_regellijst_rekent_met_de_maten_en_de_keuzes(self):
		self.assertEqual(woning.standaardlijst(), len(woning.STANDAARD))
		self.assertEqual(woning.standaardlijst(), 0)
		woning.bewaar_inrichting(self.bn, [{"ruimte": "Woonkamer", "onderdeel": "Vloer", "afwerking": self.vloer}])
		lijst = {(r["titel"], r["ruimte"]): r for r in woning.regellijst(self.bn)}
		vloer = lijst[("Vloerbedekking", "Woonkamer")]
		# 20 m² met 8% snijverlies, en de richtprijs van de gekozen vloer.
		self.assertEqual((vloer["hoeveelheid"], vloer["eenheid"], vloer["keuze"], vloer["indicatie"]), (21.6, "m²", "Proefparket", 1080))
		self.assertEqual((lijst[("Plinten", "Woonkamer")]["hoeveelheid"], lijst[("Raambekleding", "Slaapkamer")]["hoeveelheid"], lijst[("Tuin aanleggen en erfafscheiding", "Tuin")]["hoeveelheid"]), (18.9, 1, 40))
		self.assertIn(("Keuken uitzoeken en laten plaatsen", ""), lijst)
		# Met de aanbouw is de woonkamer groter; met een keuken van het bedrijf vervalt het punt van de keuken.
		kopers.kies_optie(self.bn, self.aanbouw)
		kopers.kies_optie(self.bn, self.keuken)
		lijst = {(r["titel"], r["ruimte"]): r for r in woning.regellijst(self.bn)}
		self.assertEqual(lijst[("Vloerbedekking", "Woonkamer")]["hoeveelheid"], 32.4)
		self.assertNotIn(("Keuken uitzoeken en laten plaatsen", ""), lijst)
		frappe.set_user(self.koper)
		punt = lijst[("Vloerbedekking", "Woonkamer")]["regelpunt"]
		self.assertTrue(woning.vink(self.bn, punt, "Woonkamer")["klaar"])
		self.assertTrue(next(r for r in woning.regellijst(self.bn) if r["regelpunt"] == punt and r["ruimte"] == "Woonkamer")["klaar"])
		with self.assertRaises(frappe.ValidationError):
			woning.vink(self.bn, punt, "Kelder")

	def test_delen_met_een_leverancier(self):
		kopers.kies_optie(self.bn, self.aanbouw)
		frappe.set_user(self.koper)
		woning.bewaar_inrichting(self.bn, [{"ruimte": "Woonkamer", "onderdeel": "Vloer", "afwerking": self.vloer}])
		uit = woning.deel(self.bn, "Keukenzaak", "Keuken", toon_opties=0)
		sleutel = uit["url"].rsplit("/", 1)[1]
		frappe.set_user("Guest")
		g = woning.gedeeld(sleutel)
		self.assertEqual((g.nummer, g.opties, g.inrichting["Woonkamer"]["Vloer"]["titel"], g.ruimtes[0].oppervlakte), ("1", [], "Proefparket", 30))
		# Geen koper en geen prijzen in wat de leverancier krijgt.
		self.assertNotIn(self.klant, frappe.as_json(g))
		self.assertNotIn("koopsom", frappe.as_json(g))
		self.assertIsNone(woning.gedeeld("x" * 40))
		frappe.set_user(self.koper)
		woning.trek_deling_in(uit["naam"])
		frappe.set_user("Guest")
		self.assertIsNone(woning.gedeeld(sleutel))
		frappe.set_user("Administrator")
		frappe.db.set_value("Woningdeling", uit["naam"], {"ingetrokken": 0, "geldig_tot": add_days(today(), -1)})
		self.assertIsNone(woning.gedeeld(sleutel))

	def test_het_gesprek_is_per_klant(self):
		ander_klant, ander = self._koper("b")
		frappe.set_user(self.koper)
		portaal.bericht(self.project, "Vraag van koper a")
		frappe.set_user("Administrator")
		portaal.bericht(self.project, "Antwoord aan koper a", klant=self.klant)
		portaal.bericht(self.project, "Voor iedereen")
		frappe.set_user(ander)
		teksten = [b.tekst for b in portaal.gegevens(portaal.toegang(self.project)).berichten]
		self.assertEqual(teksten, ["Voor iedereen"])
		frappe.set_user(self.koper)
		self.assertEqual(len(portaal.gegevens(portaal.toegang(self.project)).berichten), 3)
		frappe.set_user("Administrator")
		self.assertEqual(len(portaal.gegevens(portaal.toegang(self.project)).berichten), 3)

	def test_model_als_ifcx_en_naar_de_git_server(self):
		kopers.kies_optie(self.bn, self.aanbouw)
		kopers.kies_optie(self.bn, self.keuken)
		woning.bewaar_inrichting(self.bn, [{"ruimte": "Woonkamer", "onderdeel": "Vloer", "afwerking": self.vloer}])
		model = woning.samenstelling(self.bn)
		self.assertEqual([i["uri"] for i in model["imports"]], ["modellen/rij.ifc", "opties/aanbouw.ifc"])
		self.assertEqual([o["code"] for o in model["data"][0]["attributes"]["oxyz::woning"]["opties"]], ["A1", "K2"])
		self.assertEqual(model["data"][1]["attributes"]["oxyz::inrichting"]["vloer"]["afwerking"], "Proefparket")
		# Zonder Git-server gebeurt er niets; met een Git-server komt het bestand in de repository van het type.
		with patch.object(woning, "_git", return_value=None):
			self.assertIn("overgeslagen", woning.naar_git(self.bn))
		verzoeken = []

		def schrijf(url, **kw):
			verzoeken.append((url, kw["json"]))
			return _Antwoord(201, {"commit": {"sha": "abc123"}})

		with patch.object(woning, "_git", return_value={"intern": "http://git:3000", "sleutel": "geheim"}), patch("requests.get", return_value=_Antwoord(404)), patch("requests.post", side_effect=schrijf):
			self.assertEqual(woning.naar_git(self.bn), {"versie": "abc123", "pad": "bouwnummers/1.ifcx"})
		self.assertEqual(verzoeken[0][0], "http://git:3000/api/v1/repos/bouw/proefrij/contents/bouwnummers/1.ifcx")
		self.assertEqual(frappe.db.get_value("Bouwnummer", self.bn, "model_versie"), "abc123")
		with patch.object(woning, "_git", return_value={"intern": "http://git:3000", "sleutel": "geheim"}), patch("requests.get", return_value=_Antwoord(500)):
			self.assertIn("fout", woning.naar_git(self.bn))
		self.assertIn("HTTP 500", frappe.db.get_value("Bouwnummer", self.bn, "model_melding"))

	def test_contract_met_de_koopsom_en_de_opties(self):
		kopers.kies_optie(self.bn, self.aanbouw)
		naam = woning.maak_contract(self.bn)
		contract = frappe.get_doc("Contract", naam)
		self.assertEqual((contract.party_name, contract.document_name), (self.klant, self.project))
		self.assertIn("Aanbouw", contract.contract_terms)
		self.assertEqual(woning.maak_contract(self.bn), naam)

	def test_repository_van_het_type_op_de_git_server(self):
		"""Ontbreekt de repository, dan komen de organisatie, de repository, het moedermodel en de lagen erbij; een tweede
		keer verandert er niets."""
		import base64

		moeder = frappe.get_doc({"doctype": "File", "file_name": "proef-rij.ifc", "content": b"ISO-10303-21; moeder", "is_private": 1}).insert().file_url
		laag = frappe.get_doc({"doctype": "File", "file_name": "proef-aanbouw.ifc", "content": b"ISO-10303-21; aanbouw", "is_private": 1}).insert().file_url
		frappe.db.set_value("Woningtype", self.type, "model", moeder)
		frappe.db.set_value("Kopersoptie", self.aanbouw, "model_laag", laag)
		server = {"orgs": set(), "repos": set(), "bestanden": {}}
		basis = "http://git:3000/api/v1/"

		def get(url, **kw):
			pad = url[len(basis):]
			if pad.startswith("orgs/"):
				return _Antwoord(200 if pad[5:] in server["orgs"] else 404)
			if pad.startswith("users/"):
				return _Antwoord(404)
			if "/contents/" in pad:
				inhoud = server["bestanden"].get(pad)
				return _Antwoord(200, {"content": base64.b64encode(inhoud).decode(), "sha": "s1"}) if inhoud is not None else _Antwoord(404)
			return _Antwoord(200 if pad[6:] in server["repos"] else 404)

		def post(url, **kw):
			pad, lichaam = url[len(basis):], kw["json"]
			if pad == "orgs":
				server["orgs"].add(lichaam["username"])
				return _Antwoord(201)
			if pad.endswith("/repos"):
				server["repos"].add(f"{pad.split('/')[1]}/{lichaam['name']}")
				return _Antwoord(201)
			server["bestanden"][pad] = base64.b64decode(lichaam["content"])
			return _Antwoord(201, {"commit": {"sha": "c1"}})

		k = {"intern": "http://git:3000", "sleutel": "geheim"}
		with patch.object(woning, "_git", return_value=k), patch("requests.get", side_effect=get), patch("requests.post", side_effect=post), patch("requests.put", side_effect=post):
			uit = woning.zorg_voor_repo(self.type)
			self.assertEqual((uit["repo"], uit["aangemaakt"], uit["bestanden"]), ("bouw/proefrij", True, {"modellen/rij.ifc": "nieuw", "opties/aanbouw.ifc": "nieuw"}))
			self.assertEqual(server["bestanden"]["repos/bouw/proefrij/contents/opties/aanbouw.ifc"], b"ISO-10303-21; aanbouw")
			opnieuw = woning.zorg_voor_repo(self.type)
			self.assertEqual((opnieuw["aangemaakt"], set(opnieuw["bestanden"].values())), (False, {"gelijk"}))
		with patch.object(woning, "_git", return_value=None):
			self.assertIn("overgeslagen", woning.zorg_voor_repo(self.type))
