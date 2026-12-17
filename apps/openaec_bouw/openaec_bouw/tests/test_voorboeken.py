"""De assistent boekt voor: het voorstel uit eerdere boekingen, het antwoord van het model nagekeken, en overnemen."""

import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import boekhouding, profiel, voorboeken
from openaec_bouw.tests import test_bank


class TestVoorboeken(IntegrationTestCase):
	_bedrijf, _artikel, _leverancier = test_bank.TestBank._bedrijf, test_bank.TestBank._artikel, test_bank.TestBank._leverancier

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		boekhouding.zorg_voor_velden()
		voorboeken.na_migratie()
		self.bedrijf = self._bedrijf()
		self.leverancier = self._leverancier()
		self.materiaal = frappe.db.get_value("Account", {"company": self.bedrijf.name, "account_number": ("like", "71%"), "is_group": 0}, "name")
		self.project = frappe.get_doc({"doctype": "Project", "project_name": "Proefproject voorboeken " + frappe.generate_hash(length=4), "company": self.bedrijf.name}).insert().name

	def tearDown(self):
		profiel.draai_terug()

	def _inkoop(self, boek=False, **regel):
		doc = frappe.get_doc(
			{
				"doctype": "Purchase Invoice",
				"company": self.bedrijf.name,
				"supplier": self.leverancier,
				"posting_date": today(),
				"due_date": add_days(today(), 30),
				"bill_no": frappe.generate_hash(length=6),
				"currency": "EUR",
				"conversion_rate": 1,
				"items": [{"item_code": self._artikel(), "qty": 1, "rate": 500, **regel}],
			}
		).insert()
		if boek:
			doc.submit()
		return doc

	def _pdf(self) -> bytes:
		"""Een geldige, lege pdf: Frappe kijkt een pdf na als hij als bijlage wordt bewaard."""
		from io import BytesIO

		from pypdf import PdfWriter

		schrijver, uit = PdfWriter(), BytesIO()
		schrijver.add_blank_page(width=72, height=72)
		schrijver.write(uit)
		return uit.getvalue()

	def test_voorstel_uit_eerdere_boekingen(self):
		self.assertTrue(self.materiaal)
		self._inkoop(boek=True, expense_account=self.materiaal, project=self.project)
		nieuw = self._inkoop()
		with patch.object(voorboeken.spraak, "_ai", return_value=None):
			uit = voorboeken.stel_voor(nieuw.name)
		self.assertEqual(uit["bron"], "eerder")
		self.assertEqual(uit["regels"][0]["rekening"], self.materiaal)
		self.assertEqual(uit["regels"][0]["project"], self.project)
		self.assertEqual(uit["regels"][0]["kostensoort"], "Onderaanneming")
		nieuw.reload()
		self.assertEqual(nieuw.xyz_voorstel_status, "Voorgesteld")
		# Het voorstel verandert de factuur niet.
		self.assertNotEqual(nieuw.items[0].project, self.project)

	def test_het_model_kiest_alleen_uit_de_keuzes(self):
		nieuw = self._inkoop()
		antwoord = {"regels": [{"regel": 1, "project": "Bestaat niet", "rekening": self.materiaal}, {"regel": 9, "project": self.project}], "btw_sjabloon": "Ook niet", "toelichting": "Hout voor de kap."}
		with patch.object(voorboeken.spraak, "beschikbaar", return_value=True), patch.object(voorboeken, "_vraag", return_value=antwoord):
			uit = voorboeken.stel_voor(nieuw.name)
		self.assertEqual(uit["bron"], "model")
		self.assertIsNone(uit["regels"][0]["project"])
		self.assertEqual(uit["regels"][0]["rekening"], self.materiaal)
		self.assertIsNone(uit["btw_sjabloon"])
		self.assertEqual(uit["toelichting"], "Hout voor de kap.")

	def test_overnemen_zet_het_voorstel_op_het_concept(self):
		nieuw = self._inkoop()
		sjabloon = f"BTW 21% - {self.bedrijf.abbr}"
		self.assertTrue(frappe.db.exists("Purchase Taxes and Charges Template", sjabloon))
		antwoord = {"regels": [{"regel": 1, "project": self.project, "rekening": self.materiaal}], "btw_sjabloon": sjabloon, "toelichting": ""}
		with patch.object(voorboeken.spraak, "beschikbaar", return_value=True), patch.object(voorboeken, "_vraag", return_value=antwoord):
			voorboeken.stel_voor(nieuw.name)
		naast = voorboeken.voorstel(nieuw.name)
		self.assertEqual(naast["regels"][0]["project"], self.project)
		self.assertNotEqual(naast["regels"][0]["nu_rekening"], self.materiaal)
		uit = voorboeken.neem_over(nieuw.name)
		nieuw.reload()
		self.assertEqual((nieuw.docstatus, nieuw.xyz_voorstel_status), (0, "Overgenomen"))
		self.assertEqual((nieuw.items[0].project, nieuw.items[0].expense_account, nieuw.taxes_and_charges), (self.project, self.materiaal, sjabloon))
		self.assertEqual(uit["totaal"], 605)

	def test_leeg_voorstel_hoeft_niemand_na_te_kijken(self):
		nieuw = self._inkoop()
		with patch.object(voorboeken.spraak, "_ai", return_value=None):
			uit = voorboeken.stel_voor(nieuw.name)
		self.assertTrue(uit["leeg"])
		self.assertFalse(frappe.db.get_value("Purchase Invoice", nieuw.name, "xyz_voorstel_status"))
		self.assertIn("nog geen geboekte facturen", voorboeken.voorstel(nieuw.name)["toelichting"])

	def test_geboekte_factuur_krijgt_geen_voorstel(self):
		geboekt = self._inkoop(boek=True)
		self.assertRaises(frappe.ValidationError, voorboeken.stel_voor, geboekt.name)

	def test_gelezen_gegevens_worden_nagekeken(self):
		g = voorboeken._gegevens(
			{"nummer": " F-1 ", "datum": "2026-11-03", "vervaldatum": "morgen", "leverancier": "Proef BV", "btw_nummer": "NL 8000.11.222.B01", "iban": "nl44 rabo 0123 4567 89", "totaal": "121", "regels": [{"naam": "Hout", "aantal": 4, "bedrag": 100, "tarief": 21}, {"naam": ""}, "rommel"]}
		)
		self.assertEqual((g["nummer"], g["datum"], g["vervaldatum"], g["btw_nummer"], g["iban"], g["totaal"]), ("F-1", "2026-11-03", "", "NL800011222B01", "NL44RABO0123456789", 121))
		self.assertEqual(len(g["regels"]), 1)
		self.assertEqual(g["regels"][0]["prijs"], 25)

	def test_pdf_lezen_vraagt_een_taalmodel(self):
		with patch.object(voorboeken.spraak, "_ai", return_value=None):
			self.assertRaises(frappe.ValidationError, voorboeken.lees_pdf, b"%PDF-1.4", self.bedrijf.name)

	def test_pdf_wordt_een_concept_met_voorstel(self):
		gelezen = {"nummer": "F2026-77", "datum": today(), "leverancier": "x", "btw_nummer": "NL800011222B01", "netto": 200, "btw": 42, "totaal": 242, "regels": [{"naam": "Vuren balken", "aantal": 2, "bedrag": 200, "tarief": 21}]}
		voorstel = {"regels": [{"regel": 1, "project": self.project, "rekening": self.materiaal}], "btw_sjabloon": None, "toelichting": "Balken."}
		with (
			patch.object(voorboeken.spraak, "beschikbaar", return_value=True),
			patch.object(voorboeken, "pdf_tekst", return_value="Factuur F2026-77 voor twee vuren balken, totaal 242 euro inclusief btw."),
			patch.object(voorboeken, "_vraag", side_effect=[gelezen, voorstel]),
		):
			uit = voorboeken.lees_pdf(self._pdf(), self.bedrijf.name, "proef.pdf")
		factuur = frappe.get_doc("Purchase Invoice", uit["factuur"])
		self.assertEqual((factuur.supplier, factuur.bill_no, factuur.docstatus, factuur.grand_total), (self.leverancier, "F2026-77", 0, 242))
		self.assertEqual(uit["verschil"], 0)
		self.assertEqual(json.loads(factuur.xyz_voorstel)["regels"][0]["project"], self.project)
		self.assertTrue(frappe.db.exists("File", {"attached_to_doctype": "Purchase Invoice", "attached_to_name": factuur.name, "file_name": ("like", "%.pdf")}))
