"""Het magazijn, vervolg: aanvragen, besteladvies, bestellijst, levering, telronde, verplaatsen, verbruik en prijslijst."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt

from openaec_bouw import magazijn, profiel, projectbewaking, voorraad
from openaec_bouw.tests.test_voorraad import _code

EAN, EAN_2, EAN_3 = (_code(n) for n in range(11, 14))


class TestMagazijn(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		voorraad.na_migratie()
		for doctype, veld in (("Voorraadproduct", "ean"), ("Item Barcode", "barcode")):
			frappe.db.delete(doctype, {veld: ("like", "2999999%")})
		self.aan = patch.object(voorraad, "aan", return_value=True)
		self.aan.start()
		self.bedrijf = frappe.db.get_value("Company", {"default_inventory_account": ("is", "set"), "stock_adjustment_account": ("is", "set")}, "name")
		self.assertTrue(self.bedrijf, "geen bedrijf met een voorraadrekening op deze site")
		voorraad.zet_bedrijf(self.bedrijf, 1)
		self.werf = self._magazijn("Werf")
		self.container = self._magazijn("Container")
		self.leverancier = frappe.get_doc({"doctype": "Supplier", "supplier_name": "Proefgroothandel " + frappe.generate_hash(length=5)}).insert().name
		self.artikel = voorraad._nieuw_artikel("Proefschroef " + frappe.generate_hash(length=6), None)
		self.product = frappe.get_doc(
			{"doctype": "Voorraadproduct", "productnaam": "Proefschroef doos 200", "artikel": self.artikel, "ean": EAN, "aantal_per_verpakking": 200, "leverancier": self.leverancier, "artikelnummer_leverancier": "PS-200", "laatste_prijs": 8}
		).insert()
		self._ontvang(self.artikel, self.werf, 1000, 0.04)

	def tearDown(self):
		self.aan.stop()
		frappe.set_user("Administrator")
		profiel.draai_terug()

	def _magazijn(self, naam):
		return frappe.get_doc({"doctype": "Warehouse", "warehouse_name": f"{naam} {frappe.generate_hash(length=6)}", "company": self.bedrijf, "parent_warehouse": voorraad._wortelmagazijn(self.bedrijf)}).insert().name

	def _ontvang(self, artikel, magazijn_, aantal, prijs):
		regel = {"item_code": artikel, "qty": aantal, "t_warehouse": magazijn_, "basic_rate": prijs, "allow_zero_valuation_rate": 0 if prijs else 1}
		frappe.get_doc({"doctype": "Stock Entry", "stock_entry_type": "Material Receipt", "purpose": "Material Receipt", "company": self.bedrijf, "items": [regel]}).insert().submit()

	def _project(self):
		return frappe.get_doc({"doctype": "Project", "project_name": f"Proef magazijn {frappe.generate_hash(length=6)}", "company": self.bedrijf}).insert().name

	def _advies(self):
		return next((r for r in magazijn.besteladvies_regels(magazijn=self.werf) if r.artikel == self.artikel), None)

	# --- bestellen ---

	def test_aanvraag_telt_in_het_besteladvies(self):
		self.assertIsNone(self._advies())
		uit = magazijn.vraag_aan(EAN, 7, self.werf)
		self.assertEqual((uit["aantal"], uit["aangevraagd"], uit["ligt"]), (1400.0, 1400.0, 1000.0))
		self.assertEqual(frappe.db.get_value("Material Request", uit["aanvraag"], "docstatus"), 1)
		r = self._advies()
		self.assertEqual((r.voorstel, r.verpakkingen, r.product.name), (1400.0, 7, self.product.name))

	def test_advies_uit_verbruik_op_hele_verpakkingen(self):
		# 800 gepakt in de laatste weken: 100 per week, vier weken voorraad is 400; er ligt nog 200.
		voorraad.pak(EAN, 4, self.werf)
		r = self._advies()
		self.assertEqual(r.per_week, 100)
		self.assertEqual((r.ligt, r.voorstel, r.verpakkingen), (200.0, 200.0, 1))
		# Wat al op de lijst staat, wordt niet nog eens geadviseerd.
		self.assertEqual(magazijn.advies_op_lijst(magazijn=self.werf), 1)
		self.assertIsNone(self._advies())

	def test_bestellijst_wordt_een_inkooporder_per_leverancier(self):
		aanvraag = magazijn.vraag_aan(EAN, 1, self.werf)["aanvraag"]
		naam = magazijn.zet_op_lijst(self.artikel, self.werf, 400, self.product.name)
		# Nog een keer hetzelfde: het aantal komt erbij.
		self.assertEqual(magazijn.zet_op_lijst(self.artikel, self.werf, 200, self.product.name), naam)
		regel = frappe.get_doc("Bestelregel", naam)
		self.assertEqual((regel.aantal, regel.verpakkingen, regel.leverancier, flt(regel.prijs, 4), regel.bedrag), (600.0, 3.0, self.leverancier, 0.04, 24.0))
		groep = next(g for g in magazijn.bestellijst(self.bedrijf) if g["leverancier"] == self.leverancier)
		self.assertEqual((len(groep["regels"]), groep["bedrag"]), (1, 24.0))
		uit = magazijn.verstuur(self.leverancier, self.bedrijf, boek=1)
		order = frappe.get_doc("Purchase Order", uit["inkooporder"])
		self.assertEqual((order.docstatus, order.supplier, sum(i.qty for i in order.items)), (1, self.leverancier, 600.0))
		# De aanvraag van de bouw hangt aan de bestelling en is daarmee besteld.
		self.assertEqual([(i.qty, i.material_request) for i in order.items], [(200.0, aanvraag), (400.0, None)])
		self.assertEqual(flt(frappe.db.get_value("Material Request", aanvraag, "per_ordered")), 100)
		self.assertEqual(frappe.db.get_value("Bestelregel", naam, ["status", "inkooporder"]), ("Besteld", order.name))
		with self.assertRaises(frappe.ValidationError):
			magazijn.verstuur(self.leverancier, self.bedrijf)

	def test_levering_herkennen_en_aannemen(self):
		magazijn.zet_op_lijst(self.artikel, self.werf, 600, self.product.name)
		order = magazijn.verstuur(self.leverancier, self.bedrijf, boek=1)["inkooporder"]
		gevonden = magazijn.levering_zoek(EAN, self.werf)
		self.assertEqual([b["inkooporder"] for b in gevonden["bestellingen"]], [order])
		regel = gevonden["bestellingen"][0]["regels"][0]
		self.assertEqual((regel["open"], regel["artikel"]), (600.0, self.artikel))
		# Er komen twee dozen binnen van de drie.
		uit = magazijn.levering_boek(order, [{"regel": regel["regel"], "aantal": 400}])
		self.assertTrue(uit["geboekt"], uit["melding"])
		self.assertEqual(uit["verschil"], [{"naam": regel["naam"], "besteld": 600.0, "ontvangen": 400.0}])
		self.assertEqual(voorraad._ligt(self.artikel, self.werf), 1400.0)
		self.assertEqual(magazijn.levering_zoek(EAN, self.werf)["bestellingen"][0]["regels"][0]["open"], 200.0)
		with self.assertRaises(frappe.ValidationError):
			magazijn.levering_boek(order, [{"regel": regel["regel"], "aantal": 0}])

	# --- tellen ---

	def test_telronde_met_twee_tellers_boekt_het_verschil(self):
		los = voorraad._nieuw_artikel("Proefkit " + frappe.generate_hash(length=6), None)
		ronde = magazijn.tel_start(self.werf, "Proeftelling")
		doc = frappe.get_doc("Telronde", ronde)
		self.assertEqual([(r.artikel, r.verwacht) for r in doc.regels], [(self.artikel, 1000.0)])
		with self.assertRaises(frappe.ValidationError):
			magazijn.tel_start(self.werf)
		self.assertEqual([t["name"] for t in magazijn.open_telrondes() if self.werf in t["magazijnen"]], [ronde])
		# Twee schappen: vier dozen en nog honderd los. En een koker kit die niet in de voorraad stond.
		magazijn.tel(ronde, EAN, 4, self.werf)
		uit = magazijn.tel(ronde, EAN, 100, self.werf, los=1, erbij=1)
		self.assertEqual((uit["geteld_nu"], uit["al_geteld"], uit["verwacht"]), (900.0, 800.0, 1000.0))
		uit = magazijn.tel(ronde, los, 3, self.werf)
		self.assertEqual((uit["te_tellen"], uit["geteld"], uit["verschillen"]), (2, 2, 2))
		with self.assertRaises(frappe.ValidationError):
			magazijn.tel(ronde, EAN, 1, self.container)
		klaar = magazijn.tel_keur_goed(ronde)
		self.assertEqual(klaar["geboekt"], 2)
		self.assertEqual(voorraad._ligt(self.artikel, self.werf), 900.0)
		self.assertEqual(voorraad._ligt(los, self.werf), 3.0)
		doc.reload()
		self.assertEqual((doc.status, doc.verschillen, flt(doc.verschil_waarde, 2)), ("Goedgekeurd", 2, -4.0))
		self.assertEqual(frappe.db.get_value("Stock Reconciliation", doc.voorraadtelling, "docstatus"), 1)
		with self.assertRaises(frappe.ValidationError):
			magazijn.tel(ronde, EAN, 1, self.werf)
		# De kit ligt er nu zonder prijs: een ongewaardeerde partij, tot de beheerder een prijs geeft.
		self.assertIn(los, [r.artikel for r in magazijn.ongewaardeerd(self.bedrijf)])
		magazijn.geef_prijs(los, self.werf, 6.5)
		self.assertNotIn(los, [r.artikel for r in magazijn.ongewaardeerd(self.bedrijf)])
		self.assertEqual(flt(frappe.db.get_value("Bin", {"item_code": los, "warehouse": self.werf}, "stock_value")), 19.5)

	def test_teladvies_eerst_wat_nooit_geteld_is(self):
		ander = voorraad._nieuw_artikel("Proefplaat " + frappe.generate_hash(length=6), None)
		self._ontvang(ander, self.werf, 10, 12)
		ronde = magazijn.tel_start(self.werf)
		magazijn.tel(ronde, self.artikel, 1000, self.werf, los=1)
		magazijn.tel_keur_goed(ronde)
		advies = [r for r in magazijn.teladvies(self.bedrijf, 500) if r.magazijn == self.werf]
		self.assertEqual([r.artikel for r in advies], [ander, self.artikel])
		self.assertEqual(advies[0].waarom, "Nog nooit geteld")

	# --- verplaatsen en verbruik ---

	def test_verplaatsen_tussen_magazijnen(self):
		uit = magazijn.verplaats(EAN, 2, self.werf, self.container)
		self.assertEqual((uit["geboekt"], uit["aantal"], uit["ligt"]), (True, 400.0, 600.0))
		self.assertEqual(voorraad._ligt(self.artikel, self.container), 400.0)
		with self.assertRaises(frappe.ValidationError):
			magazijn.verplaats(EAN, 1, self.werf, self.werf)

	def test_verbruik_per_project_en_in_de_projectbewaking(self):
		project = self._project()
		voorraad.pak(EAN, 2, self.werf, project)
		voorraad.pak(EAN, 100, self.werf, project, terug=1, los=1)
		p = next(r for r in magazijn.verbruik(project=project))
		self.assertEqual((flt(p["verbruik"], 2), p["budget"]), (12.0, None))
		self.assertEqual(len(p["groepen"]), 1)
		self.assertEqual(flt(projectbewaking.cijfers(project).werkelijk["Materiaal"], 2), 12.0)
		frappe.get_doc({"doctype": "Projectbewaking", "project": project, "regels": [{"kostensoort": "Materiaal", "budget": 50}]}).insert()
		p = magazijn.verbruik(project=project)[0]
		self.assertEqual((p["budget"], flt(p["over"], 2)), (50.0, 38.0))

	# --- prijslijst ---

	def test_prijslijst_werkt_bekende_producten_bij(self):
		rijen = magazijn._rijen(
			"prijslijst.csv",
			"Artikelnummer;Omschrijving;EAN;Prijs;Inhoud\nPS-200;Proefschroef doos 200;;9,25;200\nXX-1;Onbekend ding;;1.234,50;1\nPS-000;Zonder prijs;;;1\n".encode(),
		)
		self.assertEqual(len(rijen), 4)
		proef = magazijn.lees_rijen(self.leverancier, rijen, proef=True)
		self.assertEqual((proef["regels"], proef["bijgewerkt"], proef["onbekend"], proef["zonder_prijs"]), (3, 1, 1, 1))
		self.assertEqual(proef["voorbeeld"], [{"naam": "Proefschroef doos 200", "was": 8.0, "wordt": 9.25}])
		self.assertEqual(proef["onbekende"][0]["prijs"], 1234.5)
		self.assertEqual(frappe.db.get_value("Voorraadproduct", self.product.name, "laatste_prijs"), 8)
		magazijn.lees_rijen(self.leverancier, rijen, proef=False)
		self.assertEqual(frappe.db.get_value("Voorraadproduct", self.product.name, "laatste_prijs"), 9.25)
		self.assertEqual(magazijn.lees_rijen(self.leverancier, rijen, proef=True)["ongewijzigd"], 1)
		# Op de EAN-code, met een komma als scheidingsteken; en nieuwe artikelen alleen als dat gevraagd is.
		rijen = magazijn._rijen("lijst.csv", f"ean,naam,price\n{EAN},Proefschroef,10.00\n{EAN_2},Nieuwe plug doos 100,4.50\n".encode())
		uit = magazijn.lees_rijen(self.leverancier, rijen, proef=False, nieuwe_artikelen=True)
		self.assertEqual((uit["bijgewerkt"], uit["nieuw"]), (1, 1))
		self.assertEqual(frappe.db.get_value("Voorraadproduct", {"ean": EAN_2}, ["leverancier", "laatste_prijs"]), (self.leverancier, 4.5))
		with self.assertRaises(frappe.ValidationError):
			magazijn.lees_rijen(self.leverancier, [["naam", "merk"], ["x", "y"]])

	def test_bedragen_uit_een_bestand(self):
		self.assertEqual([magazijn._bedrag(t) for t in ("12,50", "12.50", "1.234,56", "1,234.56", "€ 7,00", "", "n.v.t.")], [12.5, 12.5, 1234.56, 1234.56, 7.0, 0.0, 0.0])
