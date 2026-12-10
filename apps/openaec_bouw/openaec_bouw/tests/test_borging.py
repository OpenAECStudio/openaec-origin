"""Kwaliteitsborging (Wkb): Wkb-check, steekproef, bewijs, stoppunten, afwijkingen, de stand, de dossiers, het model en
de leeslink."""

import json
import uuid

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import borging, profiel

TITEL = "Testborging"


def weigert(test, doc) -> None:
	"""Opslaan moet mislukken; daarna staat het document weer gelijk met de database (een mislukte save zet de tijd)."""
	test.assertRaises(frappe.ValidationError, doc.save)
	doc.modified = frappe.db.get_value(doc.doctype, doc.name, "modified")


class TestRegels(IntegrationTestCase):
	def test_wkb_alleen_gevolgklasse_1(self):
		self.assertEqual(borging.wkb_check("1", "Woning")[0], 1)
		self.assertEqual(borging.wkb_check("2", "Woning")[0], 0)
		self.assertEqual(borging.wkb_check("1", "Woning", "Verbouw")[0], 0)

	def test_steekproef_eerste_laatste_elk_type_en_tien_procent(self):
		nummers = "\n".join(f"{i} {'A' if i <= 10 else 'B'}" for i in range(1, 31))
		gekozen = borging.steekproef(nummers, 10)
		self.assertIn("1", gekozen)
		self.assertIn("30", gekozen)
		self.assertIn("11", gekozen)  # de eerste van type B
		self.assertGreaterEqual(len(gekozen), 3)
		self.assertEqual(borging.steekproef("", 10), [])


class TestBorgingsplan(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		profiel.zet_module(borging.MODULE, 1)
		cls.bedrijf = frappe.db.get_value("Company", {}, "name")
		cls.project = frappe.db.get_value("Project", {"project_name": "Borgingtest"}, "name") or frappe.get_doc(
			{"doctype": "Project", "project_name": "Borgingtest", "company": cls.bedrijf, "expected_start_date": "2026-06-01"}).insert().name

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		for naam in frappe.get_all("Borgingsplan", filters={"titel": ("like", f"{TITEL}%")}, pluck="name"):
			frappe.delete_doc("Borgingsplan", naam, force=True)

	def _plan(self, **velden):
		return frappe.get_doc({"doctype": "Borgingsplan", "titel": TITEL, "project": self.project, **velden}).insert()

	def test_bibliotheek_en_dossieronderdelen(self):
		plan = self._plan(bouwnummers="1 A\n2 A\n3 B", steekproef=10)
		self.assertEqual(plan.referentiewoningen.split("\n"), ["1", "3"])
		self.assertEqual({(d.dossier, d.code) for d in plan.dossieronderdelen} >= {("Bevoegd gezag", "d"), ("Consument", "4")}, True)
		uit = borging.vul_uit_bibliotheek(plan.name)
		self.assertGreater(uit["risicos"], 5)
		# Fundering één keer voor het werk, de rest per referentiewoning.
		self.assertEqual(frappe.db.count("Borgingsmoment", {"plan": plan.name, "bouwdeel": "Fundering", "omschrijving": ("like", "Kalenderstaat%")}), 1)
		self.assertEqual(frappe.db.count("Borgingsmoment", {"plan": plan.name, "omschrijving": "Rookmelders geplaatst en getest"}), 2)
		self.assertEqual(borging.vul_uit_bibliotheek(plan.name), {"risicos": 0, "momenten": 0})
		plan.reload()
		self.assertEqual(plan.momenten, frappe.db.count("Borgingsmoment", {"plan": plan.name}))
		self.assertIn("de kwaliteitsborger en het instrument", plan.bouwmelding_ontbreekt)

	def _moment(self, plan, **velden):
		return frappe.get_doc({"doctype": "Borgingsmoment", "plan": plan.name, "omschrijving": "Wapening vloer", "bouwdeel": "Vloeren",
			"aspect": "Constructieve veiligheid", "bewijs": "Foto", "aantal_bewijs": 2, **velden}).insert()

	def test_bewijs_is_verplicht_en_moet_voldoen(self):
		plan = self._plan()
		m = self._moment(plan)
		m.status = "Uitgevoerd"
		m.append("waarnemingen", {"soort": "Foto", "omschrijving": "een"})
		weigert(self, m)
		m.append("waarnemingen", {"soort": "Foto", "omschrijving": "twee", "voldoet": "Nee"})
		weigert(self, m)
		m.waarnemingen[1].voldoet = "Ja"
		m.save()
		self.assertEqual(str(m.uitgevoerd), frappe.utils.today())

	def test_stoppunt_wacht_op_de_borger(self):
		plan = self._plan()
		m = self._moment(plan, stoppunt=1, aantal_bewijs=1)
		m.append("waarnemingen", {"soort": "Foto", "omschrijving": "wapening"})
		m.status = "Akkoord"
		weigert(self, m)
		m.akkoord_borger = 1
		m.save()
		self.assertEqual(m.status, "Akkoord")

	def test_afgekeurd_wordt_een_afwijking_en_de_stand_telt_mee(self):
		plan = self._plan()
		m = self._moment(plan, aantal_bewijs=1)
		m.status = "Afgekeurd"
		m.save()
		afwijking = frappe.get_doc("Borgingsafwijking", {"moment": m.name})
		plan.reload()
		self.assertEqual((plan.momenten, plan.gedaan, plan.afwijkingen_open, plan.klaar_voor_gereedmelding), (1, 0, 1, 0))
		# Gereed melden kan niet zolang er iets open staat.
		plan.status = "Gereed gemeld"
		weigert(self, plan)
		# Een afwijking van de borger sluit pas met herstel, bewijs en zijn akkoord.
		afwijking.update({"status": "Gesloten", "gemeld_door": "Kwaliteitsborger", "herstel": "Opnieuw gewapend"})
		weigert(self, afwijking)
		afwijking.update({"herstel_bewijs": "/files/herstel.jpg", "akkoord_borger": 1})
		afwijking.save()
		plan.reload()
		self.assertEqual(plan.afwijkingen_open, 0)

	def test_model_borgingslaag_dossiers_en_leeslink(self):
		plan = self._plan()
		borging.vul_uit_bibliotheek(plan.name)
		pad = str(uuid.uuid4())
		model = {"header": {"id": "test", "ifcxVersion": "ifcx_alpha"}, "imports": [], "schemas": {}, "data": [
			{"path": pad, "attributes": {"bsi::ifc::class": {"code": "IfcPile"}, "bsi::ifc::prop::Name": "Paal 1"}},
			{"path": pad, "attributes": {"openaec::ifc4": {"globalId": "0abcdefghijklmnopqrstu"}}},
		]}
		f = frappe.get_doc({"doctype": "File", "file_name": "testmodel.ifcx", "is_private": 1, "content": json.dumps(model)}).insert()
		frappe.db.set_value("Borgingsplan", plan.name, "model", f.file_url)
		uit = borging.uit_model(plan.name)
		self.assertEqual(uit["klassen"], {"IfcPile": 1})
		self.assertTrue(frappe.db.exists("Borgingsmoment", {"plan": plan.name, "ifc_globalids": "0abcdefghijklmnopqrstu"}))
		laag = borging.maak_borgingslaag(plan.name)
		inhoud = json.loads(frappe.get_doc("File", {"file_url": laag["bestand"]}).get_content())
		(knoop,) = inhoud["data"]
		self.assertEqual(knoop["path"], pad)  # de laag valt over het element van het model
		self.assertEqual(knoop["attributes"][borging.LAAG]["status"], "gepland")
		self.assertIn(borging.LAAG, inhoud["schemas"])
		dossiers = borging.maak_dossiers(plan.name)
		self.assertTrue(dossiers["zip"].endswith(".zip"))
		self.assertIn("Dossier bevoegd gezag", frappe.get_doc("File", {"file_url": dossiers["bevoegd_gezag"]}).get_content())
		link = borging.maak_borger_link(plan.name)
		sleutel = link["link"].rsplit("/", 1)[1]
		self.assertEqual(borging.plan_bij_sleutel(sleutel).name, plan.name)
		self.assertIsNone(borging.plan_bij_sleutel("niet-goed-maar-wel-lang-genoeg"))
		frappe.db.set_value("Borgingsplan", plan.name, "borger_link_tot", "2020-01-01 00:00:00")
		self.assertIsNone(borging.plan_bij_sleutel(sleutel))

	def test_per_woning_alleen_de_bouwdelen_van_die_woning(self):
		plan = self._plan(bouwnummers="1 A\n2 A", steekproef=100)
		borging.vul_uit_bibliotheek(plan.name)
		model = {"data": [{"path": str(uuid.uuid4()), "attributes": {"bsi::ifc::class": {"code": "IfcRailing"}, "bsi::ifc::prop::Name": f"Hekwerk woning {n}",
			"openaec::ifc4": {"globalId": f"0abcdefghijklmnopqrs{n:02d}"}}} for n in (1, 2)]}
		f = frappe.get_doc({"doctype": "File", "file_name": "woningen.ifcx", "is_private": 1, "content": json.dumps(model)}).insert()
		frappe.db.set_value("Borgingsplan", plan.name, "model", f.file_url)
		self.assertTrue(borging.uit_model(plan.name)["per_woning"])
		gid = frappe.db.get_value("Borgingsmoment", {"plan": plan.name, "omschrijving": "Hoogte hekwerken en openingen", "bouwnummer": "2"}, "ifc_globalids")
		self.assertEqual(gid, "0abcdefghijklmnopqrs02")

	def test_globalid_en_pad_horen_bij_elkaar(self):
		from openaec_bouw.ifc import globalid

		u = uuid.uuid4()
		self.assertEqual(borging._pad_bij(globalid(u)), str(u))


PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="


class TestInHetVeld(IntegrationTestCase):
	"""De borger via de link, de onderaannemer via de herstellink, de uitvoerder met de telefoon, en het model in 3D."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		profiel.zet_module(borging.MODULE, 1)
		cls.project = frappe.db.get_value("Project", {"project_name": "Borgingtest"}, "name") or frappe.get_doc(
			{"doctype": "Project", "project_name": "Borgingtest", "company": frappe.db.get_value("Company", {}, "name"), "expected_start_date": "2026-06-01"}).insert().name

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		for naam in frappe.get_all("Borgingsplan", filters={"titel": ("like", f"{TITEL} veld%")}, pluck="name"):
			frappe.delete_doc("Borgingsplan", naam, force=True)
		self.plan = frappe.get_doc({"doctype": "Borgingsplan", "titel": f"{TITEL} veld", "project": self.project}).insert()
		self.moment = frappe.get_doc({"doctype": "Borgingsmoment", "plan": self.plan.name, "omschrijving": "Isolatie gevel", "bouwdeel": "Gevel en kozijnen",
			"bewijs": "Foto", "aantal_bewijs": 1, "ifc_globalids": "0abcdefghijklmnopqrstu"}).insert()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_leg_vast_met_foto_en_klaar(self):
		uit = borging.leg_vast(self.moment.name, soort="Opmerking", omschrijving="nog niet klaar", klaar=0)
		self.assertEqual(uit["aantal"], 1)
		# Een opmerking is geen bewijs: klaar melden kan nog niet.
		self.assertRaises(frappe.ValidationError, borging.leg_vast, self.moment.name, "Opmerking", "klaar?", None, None, "Ja", None, None, None, None, 1)
		uit = borging.leg_vast(self.moment.name, soort="Foto", omschrijving="isolatie", bestandsnaam="isolatie.png", inhoud=PNG, breedte=52.5, lengte=6.1, klaar=1)
		self.assertEqual(uit["status"], "Uitgevoerd")
		w = frappe.get_doc("Borgingsmoment", self.moment.name).waarnemingen[-1]
		self.assertTrue(w.bestand and w.bouwfoto)
		self.assertEqual((round(w.breedte, 1), w.door), (52.5, "Administrator"))
		self.assertEqual(frappe.db.get_value("Bouwfoto", w.bouwfoto, "gedeeld"), 0)  # niet zomaar naar de klant
		self.assertRaises(frappe.ValidationError, borging.leg_vast, self.moment.name, "Foto", "x", None, None, "Ja", None, None, "virus.exe", "data:;base64,AAAA")

	def test_borger_keurt_via_de_link(self):
		borging.leg_vast(self.moment.name, soort="Foto", omschrijving="isolatie", bestandsnaam="a.png", inhoud=PNG, klaar=1)
		lees = borging.maak_borger_link(self.plan.name, beoordelen=0)["link"].rsplit("/", 1)[1]
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, borging.borger_oordeel, lees, self.moment.name, "Akkoord")
		frappe.set_user("Administrator")
		sleutel = borging.maak_borger_link(self.plan.name, beoordelen=1)["link"].rsplit("/", 1)[1]
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, borging.borger_oordeel, lees, self.moment.name, "Akkoord")  # de oude link is vervallen
		self.assertEqual(borging.borger_oordeel(sleutel, self.moment.name, "Afgekeurd", "Isolatie sluit niet aan")["status"], "Afgekeurd")
		frappe.set_user("Administrator")
		afwijking = frappe.get_doc("Borgingsafwijking", {"moment": self.moment.name})
		self.assertEqual((afwijking.gemeld_door, afwijking.toelichting, afwijking.ifc_globalid), ("Kwaliteitsborger", "Isolatie sluit niet aan", "0abcdefghijklmnopqrstu"))

	def test_onderaannemer_meldt_herstel_eenmalig(self):
		a = frappe.get_doc({"doctype": "Borgingsafwijking", "plan": self.plan.name, "omschrijving": "Doorvoering open"}).insert()
		sleutel = borging.maak_herstellink(a.name)["link"].rsplit("/", 1)[1]
		frappe.set_user("Guest")
		self.assertRaises(frappe.ValidationError, borging.meld_herstel, sleutel, "dicht", "x.exe", "data:;base64,AAAA")
		self.assertEqual(borging.meld_herstel(sleutel, "Doorvoering dichtgezet met brandwerende kit", "herstel.png", PNG)["status"], "Hersteld")
		self.assertRaises(frappe.PermissionError, borging.meld_herstel, sleutel, "nog eens", "herstel.png", PNG)
		frappe.set_user("Administrator")
		a.reload()
		self.assertTrue(a.herstel_bewijs and a.herstel.startswith("Doorvoering"))

	def test_vormen_uit_ifcx_met_verschuiving(self):
		ouder, kind = str(uuid.uuid4()), str(uuid.uuid4())
		blok = {"points": [[0, 0, 0], [1, 0, 0], [0, 1, 0]], "faceVertexIndices": [0, 1, 2]}
		model = {"data": [
			{"path": ouder, "attributes": {"bsi::ifc::class": {"code": "IfcWall"}, "usd::xformop": {"transform": [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [10, 0, 0, 1]]}}, "children": {"Body": kind}},
			{"path": kind, "attributes": {"usd::usdgeom::mesh": blok}},
		]}
		(ding,) = borging.vormen_ifcx(json.dumps(model))
		self.assertEqual((ding["klasse"], ding["p"][:3], ding["i"]), ("IfcWall", [10, 0, 0], [0, 1, 2]))
