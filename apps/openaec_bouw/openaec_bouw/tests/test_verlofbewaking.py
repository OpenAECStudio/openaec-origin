"""Verlofbewaking: elk signaal gaat af op de situatie waarvoor het er is, en is in orde als die er niet is; de
samenvatting telt per ernst; de knop Opbouw inhalen boekt wat ontbreekt en is alleen voor personeelszaken."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import personeel, verlofbewaking
from openaec_bouw.tests.test_verlof_breed import BIJZONDER, BOVEN, WETTELIJK, VerlofHulp

VANDAAG = "2026-06-10"


class TestVerlofbewaking(VerlofHulp, IntegrationTestCase):
	def setUp(self):
		super().setUp()
		frappe.db.delete("Verlofboeking", {"soort": "Opbouw"})

	def _stand(self, vandaag=VANDAAG) -> dict:
		"""Code → signaal van het testbedrijf."""
		with self._op(vandaag):
			uit = verlofbewaking.stand(self.bedrijf, vandaag)
		self.samenvatting = uit["samenvatting"]
		return {s.code: s for s in uit["signalen"]}

	def _gezond(self) -> str:
		"""Een medewerker bij wie alles klopt: contract met cao, opbouw van januari tot en met mei."""
		mw = self._medewerker()
		self._contract(mw, "2026-01-01")
		for maand in range(1, 6):
			personeel.opbouw_maand(2026, maand, mw)
		return mw

	def test_alles_in_orde(self):
		self._gezond()
		stand = self._stand()
		self.assertEqual(len(stand), 12)
		self.assertEqual({s.ernst for s in stand.values()}, {"in orde"}, {c: (s.ernst, s.namen) for c, s in stand.items() if s.ernst != "in orde"})
		self.assertEqual(self.samenvatting["in orde"], 12)
		self.assertEqual((self.samenvatting["fout"], self.samenvatting["let op"]), (0, 0))
		self.assertEqual(str(self.samenvatting["laatste_opbouw"]), "2026-05-31")
		self.assertIsNone(self.samenvatting["laatste_verval"])

	def test_opbouw_mist_en_de_knop_haalt_in(self):
		goed = self._gezond()
		later = self._medewerker()
		self._contract(later, "2026-03-16", uren=20)  # het contract is achteraf ingevoerd
		signaal = self._stand()["opbouw_mist"]
		self.assertEqual((signaal.ernst, signaal.namen), ("fout", [later]))
		for maand in ("2026-03: 1", "2026-04: 1", "2026-05: 1"):
			self.assertIn(maand, signaal.toelichting)
		self.assertNotIn("2026-02", signaal.toelichting)
		self.assertEqual(self.samenvatting["fout"], 1)
		with self._op(VANDAAG):
			uit = verlofbewaking.opbouw_inhalen()
		self.assertEqual(set(uit["maanden"]), {"2026-03", "2026-04", "2026-05"})
		self.assertEqual(uit["boekingen"], 9)  # drie maanden, drie verlofsoorten
		self.assertEqual(self._stand()["opbouw_mist"].ernst, "in orde")
		self.assertEqual(self._saldo(goed), 66.67)  # wie al opbouw had, is niet aangeraakt
		with self._op(VANDAAG):
			self.assertEqual(verlofbewaking.opbouw_inhalen()["boekingen"], 0)

	def test_opbouw_inhalen_alleen_voor_personeelszaken(self):
		gebruiker = f"verlof-{frappe.generate_hash(length=5)}@noorderkade.example"
		frappe.get_doc({"doctype": "User", "email": gebruiker, "first_name": "Test", "send_welcome_email": 0, "roles": [{"role": "HR User"}]}).insert()
		frappe.set_user(gebruiker)
		try:
			self.assertRaises(frappe.PermissionError, verlofbewaking.opbouw_inhalen)
		finally:
			frappe.set_user("Administrator")

	def test_nog_nooit_opbouw(self):
		mw = self._medewerker()
		self._contract(mw, "2026-01-01")
		signaal = self._stand()["opbouw_mist"]
		self.assertEqual(signaal.ernst, "in orde")
		self.assertIn("nog geen opbouw", signaal.toelichting)

	def test_opbouw_wijkt_af_na_een_gewijzigd_contract(self):
		mw = self._gezond()
		contract = frappe.get_doc("Arbeidscontract", {"medewerker": mw})
		contract.uren_per_week = 32
		contract.set("werkpatroon", [])
		contract.save()
		stand = self._stand()
		self.assertEqual((stand["opbouw_wijkt_af"].ernst, stand["opbouw_wijkt_af"].namen), ("fout", [mw]))
		self.assertEqual(stand["opbouw_mist"].ernst, "in orde")

	def test_stamgegevens(self):
		self._gezond()
		zonder_contract, zonder_cao = self._medewerker(), self._medewerker()
		self._contract(zonder_cao, "2026-06-01", cao=None)
		stand = self._stand()
		self.assertEqual((stand["zonder_contract"].ernst, stand["zonder_contract"].namen), ("fout", [zonder_contract]))
		self.assertEqual((stand["zonder_cao"].ernst, stand["zonder_cao"].namen), ("let op", [zonder_cao]))
		self.assertEqual(stand["geen_feestdagenlijst"].ernst, "in orde")
		# Staat het wettelijke minimum uit, dan bouwt wie geen cao heeft niets op: dat is een fout.
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf, "wettelijk_minimum_zonder_cao", 0)
		self.assertEqual(self._stand()["zonder_cao"].ernst, "fout")
		# Zonder feestdagenlijst weigert Frappe HR een aanvraag.
		frappe.db.delete("Holiday List Assignment", {"assigned_to": self.bedrijf})
		signaal = self._stand()["geen_feestdagenlijst"]
		self.assertEqual(signaal.ernst, "fout")
		self.assertEqual(signaal.aantal, 3)

	def test_negatief_en_hoog_saldo(self):
		negatief, hoog, bijzonder = self._gezond(), self._gezond(), self._gezond()
		personeel.boek(negatief, WETTELIJK, "Correctie", "2026-06-01", -100, reden="Test")
		personeel.boek(hoog, WETTELIJK, "Startsaldo", "2026-01-01", 180, reden="Test")  # 246,67 tegen 1,5 × 160
		personeel.boek(bijzonder, BIJZONDER, "Correctie", "2026-06-01", -8, reden="Test")  # mag onder nul
		stand = self._stand()
		self.assertEqual((stand["negatief_saldo"].ernst, stand["negatief_saldo"].namen), ("fout", [negatief]))
		self.assertEqual((stand["hoog_saldo"].ernst, stand["hoog_saldo"].namen), ("let op", [hoog]))

	def test_vervalt_binnenkort(self):
		mw = self._medewerker()
		self._contract(mw, "2025-01-01")
		for maand in (11, 12):
			personeel.opbouw_maand(2025, maand, mw)
		for maand in range(1, 6):
			personeel.opbouw_maand(2026, maand, mw)
		personeel.verval(VANDAAG)
		# Wettelijk uit 2025 (26,67 uur) vervalt op 1 juli 2026; roostervrij uit 2025 is op 1 januari al vervallen.
		signaal = self._stand()["vervalt_binnenkort"]
		self.assertEqual((signaal.ernst, signaal.namen), ("let op", [mw]))
		self.assertIn("26,67", signaal.toelichting.replace(".", ","))
		self.assertEqual(str(self.samenvatting["laatste_verval"]), "2026-01-01")
		self.assertEqual(self._stand("2026-03-01")["vervalt_binnenkort"].ernst, "in orde")  # nog meer dan negentig dagen

	def test_uit_dienst_met_restsaldo(self):
		mw, zonder = self._gezond(), self._gezond()
		self._uit_dienst(mw, "2026-05-31")
		self._uit_dienst(zonder, "2026-05-31")
		for soort, uren in personeel.saldo(zonder, datum=VANDAAG).items():
			personeel.boek(zonder, soort, "Uitbetaling", "2026-05-31", -uren, reden="Eindafrekening")
		signaal = self._stand()["uit_dienst_restsaldo"]
		self.assertEqual((signaal.ernst, signaal.namen), ("let op", [mw]))
		self.assertIn("133,33", signaal.toelichting.replace(".", ","))  # 66,67 + 16,67 + 50

	def test_aanvragen(self):
		mw = self._gezond()
		with self._op(VANDAAG):
			oud = self._aanvraag(mw, "2026-07-06", posting_date="2026-05-20").insert()
			self._aanvraag(mw, "2026-07-07", posting_date="2026-06-08").insert()  # pas twee dagen open
			goedgekeurd = self._aanvraag(mw, "2026-06-15", soort=BOVEN, status="Approved").insert()
			goedgekeurd.submit()
		stand = self._stand()
		self.assertEqual((stand["aanvraag_lang_open"].ernst, stand["aanvraag_lang_open"].namen, stand["aanvraag_lang_open"].doctype), ("let op", [oud.name], "Leave Application"))
		self.assertEqual(stand["aanvraag_zonder_boeking"].ernst, "in orde")
		self.assertEqual(stand["boeking_zonder_aanvraag"].ernst, "in orde")
		# De boeking van de goedgekeurde aanvraag raakt weg, en er staat een opname zonder aanvraag.
		frappe.db.delete("Verlofboeking", {"bron": goedgekeurd.name})
		los = personeel.boek(mw, WETTELIJK, "Opname", "2026-06-02", -8)
		stand = self._stand()
		self.assertEqual((stand["aanvraag_zonder_boeking"].ernst, stand["aanvraag_zonder_boeking"].namen), ("fout", [goedgekeurd.name]))
		self.assertEqual((stand["boeking_zonder_aanvraag"].ernst, stand["boeking_zonder_aanvraag"].namen, stand["boeking_zonder_aanvraag"].doctype), ("fout", [los.name], "Verlofboeking"))

	def test_rapport(self):
		from frappe.desk.query_report import run

		self._gezond()
		zonder_contract = self._medewerker()
		with patch.object(verlofbewaking, "today", return_value=VANDAAG), self._op(VANDAAG):
			uit = run("Verlofbewaking", filters={"company": self.bedrijf})
			alleen = run("Verlofbewaking", filters={"company": self.bedrijf, "alleen_aandacht": 1})
		self.assertEqual(len(uit["result"]), 12)
		eerste = uit["result"][0]  # fout staat bovenaan
		self.assertEqual((eerste["code"], eerste["ernst_code"], eerste["aantal"], eerste["soort_record"]), ("zonder_contract", "fout", 1, "Employee"))
		self.assertEqual(frappe.parse_json(eerste["namen"]), [zonder_contract])
		self.assertEqual([r["code"] for r in alleen["result"]], ["zonder_contract"])
		samenvatting = {s["label"]: s["value"] for s in uit["report_summary"]}
		self.assertEqual((samenvatting["Fout"], samenvatting["Let op"], samenvatting["In orde"]), (1, 0, 11))
		self.assertIn("Laatste opbouw", samenvatting)
		self.assertEqual(samenvatting["Laatste verval"], "nog niet")
