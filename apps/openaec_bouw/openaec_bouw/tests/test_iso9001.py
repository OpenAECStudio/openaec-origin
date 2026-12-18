"""ISO 9001: de contextanalyse, het register van risico's en kansen, de dekking van de norm en het kwaliteitshandboek."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from openaec_bouw import iso9001


class TestIso9001(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		iso9001.na_migratie()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _procedure(self, **velden):
		return frappe.get_doc(
			{"doctype": "Quality Procedure", "quality_procedure_name": "Proefproces " + frappe.generate_hash(length=5), "xyz_bedrijf": self.bedrijf, **velden}
		).insert()

	def _context(self, **velden):
		return frappe.get_doc(
			{
				"doctype": "Contextanalyse",
				"bedrijf": self.bedrijf,
				"jaar": getdate(today()).year,
				"toepassingsgebied": "Bouw en onderhoud van woningen",
				"factoren": [
					{"soort": "Sterkte", "omschrijving": "Vakmensen in vaste dienst"},
					{"soort": "Zwakte", "omschrijving": "Afhankelijk van twee opdrachtgevers"},
					{"soort": "Kans", "herkomst": "Extern", "omschrijving": "Verduurzaming van woningen"},
					{"soort": "Bedreiging", "herkomst": "Extern", "omschrijving": "Krappe arbeidsmarkt"},
				],
				"belanghebbenden": [{"partij": "Opdrachtgevers", "verwachtingen": "Op tijd en binnen budget", "bewaking": "Klanttevredenheid na oplevering"}],
				**velden,
			}
		).insert()

	def test_context_vaststellen(self):
		ctx = self._context()
		self.assertIn(self.bedrijf, ctx.titel)
		ctx.status = "Vastgesteld"
		ctx.save()
		# Zonder bedreiging of zonder belanghebbenden niet.
		ctx2 = self._context(jaar=getdate(today()).year - 1)
		ctx2.factoren = [r for r in ctx2.factoren if r.soort != "Bedreiging"]
		ctx2.status = "Vastgesteld"
		self.assertRaises(frappe.ValidationError, ctx2.save)
		ctx2.reload()
		ctx2.update({"status": "Vastgesteld", "belanghebbenden": []})
		self.assertRaises(frappe.ValidationError, ctx2.save)
		ctx2.reload()
		ctx2.update({"status": "Vastgesteld", "toepassingsgebied": ""})
		self.assertRaises(frappe.ValidationError, ctx2.save)

	def test_risico_en_verbeteractie(self):
		proces = self._procedure()
		laag = frappe.get_doc({"doctype": "Kwaliteitsrisico", "omschrijving": "Tekening te laat", "proces": proces.name, "kans": "2", "impact": "2"}).insert()
		self.assertEqual((laag.bedrijf, laag.score, laag.niveau), (self.bedrijf, 4, "Laag"))
		hoog = frappe.get_doc({"doctype": "Kwaliteitsrisico", "omschrijving": "Onderaannemer valt weg", "proces": proces.name, "kans": "4", "impact": "5"})
		self.assertRaises(frappe.ValidationError, hoog.insert)  # hoog zonder maatregel
		hoog.maatregel = "Twee onderaannemers per discipline"
		hoog.eigenaar = "Administrator"
		hoog.uiterlijk = add_days(today(), 30)
		hoog.insert()
		self.assertEqual(hoog.niveau, "Hoog")
		actie = frappe.get_doc("Quality Action", iso9001.verbeteractie_voor_risico(hoog.name))
		self.assertEqual((actie.xyz_bron_type, actie.xyz_bron, actie.procedure, actie.corrective_preventive), ("Kwaliteitsrisico", hoog.name, proces.name, "Preventive"))
		self.assertEqual(iso9001.verbeteractie_voor_risico(hoog.name), actie.name)  # niet dubbel
		hoog.reload()
		hoog.status = "Afgesloten"
		self.assertRaises(frappe.ValidationError, hoog.save)  # de actie is nog open
		kans = frappe.get_doc({"doctype": "Kwaliteitsrisico", "soort": "Kans", "omschrijving": "Subsidie voor isoleren", "bedrijf": self.bedrijf, "kans": "5", "impact": "5"}).insert()
		self.assertEqual(kans.niveau, "Hoog")  # een kans mag zonder maatregel

	def test_dekking_volgt_wat_er_is(self):
		voor = {d["paragraaf"]: d for d in iso9001.dekking(self.bedrijf)}
		self.assertEqual(len(voor), len(iso9001.norm()))
		self.assertEqual({d["status"] for d in voor.values()} - {"Geregeld", "Deels", "Open"}, set())
		ctx = self._context()
		ctx.status = "Vastgesteld"
		ctx.save()
		self._procedure(process_owner="Administrator", xyz_soort="Primair")
		frappe.get_doc({"doctype": "Kwaliteitsrisico", "omschrijving": "Proef", "bedrijf": self.bedrijf, "kans": "1", "impact": "2"}).insert()
		na = {d["paragraaf"]: d for d in iso9001.dekking(self.bedrijf)}
		self.assertEqual(na["4.1"]["status"], "Geregeld")
		self.assertEqual(na["4.3"]["status"], "Geregeld")
		self.assertIn(na["6.1"]["status"], ("Geregeld", "Deels"))
		self.assertNotEqual(na["4.4"]["status"], "Open")

	def test_kwaliteitshandboek(self):
		ctx = self._context()
		ctx.status = "Vastgesteld"
		ctx.save()
		self._procedure(process_owner="Administrator", xyz_soort="Primair", xyz_doel="Woningen opleveren zonder gebreken", processes=[{"process_description": "Werk voorbereiden"}])
		frappe.get_doc(
			{"doctype": "Handboekpagina", "titel": "Kwaliteitsbeleid", "hoofdstuk": iso9001.HOOFDSTUK, "bedrijf": self.bedrijf, "gepubliceerd": 1, "tekst": "<p>Wij leveren wat we beloven.</p>"}
		).insert()
		html = iso9001.kwaliteitshandboek(self.bedrijf)
		for stuk in ("Kwaliteitshandboek", "Bouw en onderhoud van woningen", "Wij leveren wat we beloven.", "Woningen opleveren zonder gebreken", "Werk voorbereiden", "Krappe arbeidsmarkt", "Opdrachtgevers", "4.4"):
			self.assertIn(stuk, html)
