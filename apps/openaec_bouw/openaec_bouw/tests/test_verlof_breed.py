"""Verlof in uren, breed: twee cao's met andere jaaruren, normuren en vervalregels, en medewerkers in elke vorm
(voltijd, deeltijd, nul-uren, in en uit dienst midden in de maand, wissel van contract en van cao-periode, geen cao).
Opbouw en inhaalslag, verval, aanvragen tegen het saldo met de opbouw die nog komt, en afronding over een heel jaar."""

from datetime import date
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt

from openaec_bouw import personeel

WETTELIJK = "Testverlof wettelijk"
BOVEN = "Testverlof bovenwettelijk"
ROOSTERVRIJ = "Testverlof roostervrij"
BIJZONDER = "Testverlof bijzonder"


class VerlofHulp:
	"""Het bedrijf, de cao's en de hulpfuncties; ook voor `test_verlofbewaking`. Het bedrijf en de cao's staan er per
	klasse één keer; elke test loopt in een savepoint en laat niets achter."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.overslaan = None
		if "hrms" not in frappe.get_installed_apps():
			cls.overslaan = "Frappe HR staat niet op deze site"
		elif not frappe.db.count("Company"):
			cls.overslaan = "ERPNext is op deze site niet ingericht (geen bedrijf)"
		if cls.overslaan:
			return
		frappe.set_user("Administrator")
		personeel.na_migratie()
		for soort, negatief in ((WETTELIJK, 0), (BOVEN, 0), (ROOSTERVRIJ, 0), (BIJZONDER, 1)):
			if not frappe.db.exists("Leave Type", soort):
				frappe.get_doc({"doctype": "Leave Type", "leave_type_name": soort, "xyz_in_uren": 1, "xyz_negatief_in_uren": negatief}).insert()
		cls.bedrijf = cls._bedrijf()
		cls.cao_a, cls.cao_b = cls._caos()

	def setUp(self):
		if self.overslaan:
			self.skipTest(self.overslaan)
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		frappe.db.savepoint("verloftest")

	def tearDown(self):
		frappe.db.rollback(save_point="verloftest")
		frappe.clear_messages()

	# --- hulp ---------------------------------------------------------------------------------------------

	@classmethod
	def _bedrijf(cls) -> str:
		naam = "Verloftest " + frappe.generate_hash(length=5)
		frappe.get_doc({"doctype": "Company", "company_name": naam, "abbr": "V" + frappe.generate_hash(length=4).upper(), "country": "Netherlands", "default_currency": "EUR", "chart_of_accounts": "Standard"}).insert()
		frappe.db.set_value("Bedrijfsinstellingen", naam, "verlofsoort_wettelijk", WETTELIJK)
		# Een feestdagenlijst voor het hele bedrijf: zonder weigert Frappe HR een aanvraag van wie geen cao heeft.
		lijst = frappe.get_doc({"doctype": "Holiday List", "holiday_list_name": "Feestdagen " + naam, "from_date": "2025-01-01", "to_date": "2028-12-31",
			"holidays": [{"holiday_date": "2026-12-25", "description": "Eerste Kerstdag", "weekly_off": 0}]}).insert()
		toewijzing = frappe.get_doc({"doctype": "Holiday List Assignment", "applicable_for": "Company", "assigned_to": naam, "holiday_list": lijst.name, "from_date": "2025-01-01"}).insert()
		toewijzing.submit()
		return naam

	@classmethod
	def _caos(cls) -> tuple[str, str]:
		"""Cao A: 40 normuren, 160 wettelijk (vervalt na zes maanden), 40 bovenwettelijk (na vijf jaar), 120 roostervrij
		(einde van het jaar); vanaf 2027 bovenwettelijk 48. Cao B: 36 normuren, 144 wettelijk en 36 bovenwettelijk dat
		nooit vervalt; de periode wisselt midden in een maand, op 15 juni 2026 (bovenwettelijk 54)."""
		a, b = "Testcao A " + frappe.generate_hash(length=5), "Testcao B " + frappe.generate_hash(length=5)
		for naam in (a, b):
			frappe.get_doc({"doctype": "Cao", "cao_naam": naam, "werknemersgroepen": [{"groep": "UTA"}]}).insert()

		def periode(cao, van, tot, norm, rechten):
			frappe.get_doc({
				"doctype": "Cao Periode", "cao": cao, "werknemersgroep": "UTA", "status": "Vastgesteld", "geldig_van": van, "geldig_tot": tot, "normuren_per_week": norm,
				"verlofrechten": [{"verlofsoort": s, "uren_per_jaar": u, "verval": v, "per_gewerkt_uur": p} for s, u, v, p in rechten],
			}).insert()

		periode(a, "2025-01-01", "2026-12-31", 40, [(WETTELIJK, 160, "Zes maanden na het jaar", 8), (BOVEN, 40, "Vijf jaar na het jaar", 2), (ROOSTERVRIJ, 120, "Einde van het jaar", 0)])
		periode(a, "2027-01-01", None, 40, [(WETTELIJK, 160, "Zes maanden na het jaar", 8), (BOVEN, 48, "Vijf jaar na het jaar", 2), (ROOSTERVRIJ, 120, "Einde van het jaar", 0)])
		periode(b, "2025-01-01", "2026-06-14", 36, [(WETTELIJK, 144, "Zes maanden na het jaar", 8), (BOVEN, 36, "Nooit", 0)])
		periode(b, "2026-06-15", None, 36, [(WETTELIJK, 144, "Zes maanden na het jaar", 8), (BOVEN, 54, "Nooit", 0)])
		return a, b

	def _medewerker(self, in_dienst="2025-01-01", **extra) -> str:
		gender = frappe.get_all("Gender", pluck="name", limit=1) or [frappe.get_doc({"doctype": "Gender", "gender": "Onbekend"}).insert().name]
		return frappe.get_doc({
			"doctype": "Employee", "first_name": "Test", "last_name": frappe.generate_hash(length=5), "gender": gender[0],
			"date_of_birth": "1990-01-01", "date_of_joining": in_dienst, "company": self.bedrijf, "status": "Active", **extra,
		}).insert().name

	def _contract(self, medewerker, van, uren=40, tot=None, cao="A", soort="Onbepaalde tijd", patroon=None):
		doc = frappe.get_doc({
			"doctype": "Arbeidscontract", "medewerker": medewerker, "soort": soort, "van": van, "tot": tot,
			"uren_per_week": uren, "cao": {"A": self.cao_a, "B": self.cao_b, None: None}[cao], "werknemersgroep": "UTA" if cao else None,
		})
		for dag, u in (patroon or {}).items():
			doc.append("werkpatroon", {"weekdag": dag, "uren": u})
		return doc.insert()

	def _uit_dienst(self, medewerker, datum):
		frappe.db.set_value("Employee", medewerker, {"status": "Left", "relieving_date": datum})

	def _opbouw(self, medewerker, jaar, maand, soort=WETTELIJK) -> float:
		"""Boekt de maand voor deze medewerker en geeft wat er voor de soort is geboekt."""
		personeel.opbouw_maand(jaar, maand, medewerker)
		return self._geboekt(medewerker, soort, jaar, maand)

	def _geboekt(self, medewerker, soort, jaar, maand) -> float:
		eind = frappe.utils.get_last_day(date(jaar, maand, 1))
		return flt(sum(frappe.get_all("Verlofboeking", filters={"medewerker": medewerker, "soort": "Opbouw", "verlofsoort": soort, "datum": eind}, pluck="uren")), 2)

	def _saldo(self, medewerker, soort=WETTELIJK, datum="2039-12-31") -> float:
		return personeel.saldo(medewerker, soort, datum).get(soort, 0)

	def _aanvraag(self, medewerker, van, tot=None, soort=WETTELIJK, status="Open", **extra):
		return frappe.get_doc({
			"doctype": "Leave Application", "employee": medewerker, "leave_type": soort, "from_date": van, "to_date": tot or van,
			"status": status, "posting_date": "2026-01-02", "company": self.bedrijf, "follow_via_email": 0, **extra,
		})

	def _uren_geschreven(self, medewerker, dag, uren):
		"""Een ingediende urenstaat: de grondslag voor opbouw per gewerkt uur."""
		activiteit = frappe.get_all("Activity Type", pluck="name", limit=1) or [frappe.get_doc({"doctype": "Activity Type", "activity_type": "Testwerk"}).insert().name]
		staat = frappe.get_doc({"doctype": "Timesheet", "employee": medewerker, "company": self.bedrijf,
			"time_logs": [{"activity_type": activiteit[0], "from_time": f"{dag} 08:00:00", "hours": uren}]}).insert()
		staat.submit()

	def _op(self, dag):
		"""Vandaag is `dag`, voor wat in `personeel` naar vandaag vraagt."""
		return patch.object(personeel, "today", return_value=str(dag))


class TestVerlofBreed(VerlofHulp, IntegrationTestCase):
	# --- opbouw per soort medewerker ----------------------------------------------------------------------

	def test_voltijd_twee_caos(self):
		a, b = self._medewerker(), self._medewerker()
		self._contract(a, "2026-01-01", cao="A")
		self._contract(b, "2026-01-01", uren=36, cao="B")
		personeel.opbouw_maand(2026, 3, a)
		personeel.opbouw_maand(2026, 3, b)
		self.assertEqual([self._geboekt(a, s, 2026, 3) for s in (WETTELIJK, BOVEN, ROOSTERVRIJ)], [13.33, 3.33, 10.0])
		self.assertEqual([self._geboekt(b, s, 2026, 3) for s in (WETTELIJK, BOVEN, ROOSTERVRIJ)], [12.0, 3.0, 0.0])

	def test_deeltijd_volgt_de_normuren_van_de_cao(self):
		a, b = self._medewerker(), self._medewerker()
		self._contract(a, "2026-01-01", uren=24, cao="A")  # 24/40
		self._contract(b, "2026-01-01", uren=24, cao="B")  # 24/36
		self.assertEqual(self._opbouw(a, 2026, 2), flt(160 * 24 / 40 / 12, 2))
		self.assertEqual(self._opbouw(b, 2026, 2), flt(144 * 24 / 36 / 12, 2))

	def test_nuluren_bouwt_op_per_gewerkt_uur(self):
		mw = self._medewerker()
		self._contract(mw, "2026-01-01", uren=0, soort="Nulurencontract")
		self.assertEqual(self._opbouw(mw, 2026, 3), 0)  # niets gewerkt, niets opgebouwd
		self._uren_geschreven(mw, "2026-03-10", 6)
		self._uren_geschreven(mw, "2026-03-17", 4)
		self._uren_geschreven(mw, "2026-04-02", 8)  # telt in april
		personeel.opbouw_maand(2026, 3, mw)
		self.assertEqual(self._geboekt(mw, WETTELIJK, 2026, 3), 0.8)  # 10 uur × 8%
		self.assertEqual(self._geboekt(mw, BOVEN, 2026, 3), 0.2)
		self.assertEqual(self._geboekt(mw, ROOSTERVRIJ, 2026, 3), 0)

	def test_oproep_zonder_cao_bouwt_wettelijk_op_per_gewerkt_uur(self):
		mw = self._medewerker()
		self._contract(mw, "2026-01-01", uren=0, soort="Oproepcontract", cao=None)
		self._uren_geschreven(mw, "2026-03-10", 13)
		self.assertEqual(self._opbouw(mw, 2026, 3), 1.0)  # 13 uur × 4/52

	def test_in_dienst_midden_in_de_maand(self):
		mw = self._medewerker(in_dienst="2026-03-16")
		self._contract(mw, "2026-03-16")
		self.assertEqual(self._opbouw(mw, 2026, 2), 0)
		self.assertEqual(self._opbouw(mw, 2026, 3), flt(160 / 12 * 16 / 31, 2))
		self.assertEqual(self._opbouw(mw, 2026, 4), 13.33)

	def test_uit_dienst_midden_in_de_maand_contract_eindigt(self):
		mw = self._medewerker()
		self._contract(mw, "2026-01-01", tot="2026-04-10", soort="Bepaalde tijd")
		self.assertEqual(self._opbouw(mw, 2026, 4), flt(160 / 12 * 10 / 30, 2))
		self.assertEqual(self._opbouw(mw, 2026, 5), 0)

	def test_uit_dienst_met_een_contract_zonder_einddatum(self):
		"""De medewerker is uit dienst gemeld, het contract heeft geen einddatum gekregen: de opbouw stopt toch."""
		mw = self._medewerker()
		self._contract(mw, "2026-01-01")
		self._uit_dienst(mw, "2026-04-10")
		self.assertEqual(self._opbouw(mw, 2026, 4), flt(160 / 12 * 10 / 30, 2))
		self.assertEqual(self._opbouw(mw, 2026, 5), 0)
		# Opnieuw in dienst met de oude datum er nog op: de opbouw loopt weer.
		frappe.db.set_value("Employee", mw, "status", "Active")
		self.assertEqual(self._opbouw(mw, 2026, 5), 13.33)

	def test_contractwissel_midden_in_de_maand(self):
		mw = self._medewerker()
		self._contract(mw, "2026-01-01", uren=40, tot="2026-04-15", soort="Bepaalde tijd")
		self._contract(mw, "2026-04-16", uren=20)
		self.assertEqual(self._opbouw(mw, 2026, 4), flt(160 / 12 * 15 / 30 + 160 * 0.5 / 12 * 15 / 30, 2))
		self.assertEqual(frappe.db.count("Verlofboeking", {"medewerker": mw, "soort": "Opbouw", "verlofsoort": WETTELIJK}), 2)  # per contract een regel

	def test_wissel_van_cao_midden_in_de_maand(self):
		"""Van cao A (40 normuren) naar cao B (36 normuren) op 16 april, bij 36 uur in de week."""
		mw = self._medewerker()
		self._contract(mw, "2026-01-01", uren=36, tot="2026-04-15", cao="A", soort="Bepaalde tijd")
		self._contract(mw, "2026-04-16", uren=36, cao="B")
		self.assertEqual(self._opbouw(mw, 2026, 4), flt(160 * 0.9 / 12 * 0.5 + 144 / 12 * 0.5, 2))
		self.assertEqual(self._geboekt(mw, ROOSTERVRIJ, 2026, 4), flt(120 * 0.9 / 12 * 0.5, 2))  # alleen het stuk onder cao A

	def test_cao_periodewissel_midden_in_de_maand(self):
		"""Cao B wisselt op 15 juni 2026 van periode: bovenwettelijk van 36 naar 54 uur per jaar."""
		mw = self._medewerker()
		self._contract(mw, "2026-01-01", uren=36, cao="B")
		self.assertEqual(self._opbouw(mw, 2026, 5, BOVEN), 3.0)
		self.assertEqual(self._opbouw(mw, 2026, 6, BOVEN), flt(36 / 12 * 14 / 30 + 54 / 12 * 16 / 30, 2))
		self.assertEqual(self._opbouw(mw, 2026, 7, BOVEN), 4.5)

	def test_cao_periodewissel_op_1_januari(self):
		mw = self._medewerker()
		self._contract(mw, "2026-01-01", cao="A")
		self.assertEqual(self._opbouw(mw, 2026, 12, BOVEN), 3.33)
		self.assertEqual(self._opbouw(mw, 2027, 1, BOVEN), 4.0)

	def test_geen_cao_bouwt_het_wettelijke_minimum_op(self):
		"""Vermoed gat 2: een contract zonder cao bouwde niets op."""
		mw = self._medewerker()
		self._contract(mw, "2026-01-01", uren=32, cao=None)
		self.assertEqual(self._opbouw(mw, 2026, 3), flt(4 * 32 / 12, 2))
		self.assertEqual(self._geboekt(mw, BOVEN, 2026, 3), 0)
		boeking = frappe.get_all("Verlofboeking", filters={"medewerker": mw, "soort": "Opbouw"}, fields=["cao_periode", "contract", "opbouwjaar"])[0]
		self.assertIsNone(boeking.cao_periode)
		self.assertTrue(boeking.contract)
		self.assertEqual(boeking.opbouwjaar, 2026)

	def test_geen_cao_minimum_uit_te_zetten_per_bedrijf(self):
		mw = self._medewerker()
		self._contract(mw, "2026-01-01", uren=32, cao=None)
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf, "wettelijk_minimum_zonder_cao", 0)
		self.assertEqual(self._opbouw(mw, 2026, 3), 0)

	def test_inhuur_en_stage_bouwen_zonder_cao_niets_op(self):
		for soort in ("Inhuur", "Stage"):
			mw = self._medewerker()
			self._contract(mw, "2026-01-01", uren=40, cao=None, soort=soort)
			self.assertEqual(self._opbouw(mw, 2026, 3), 0, soort)

	def test_cao_periode_zonder_verlofrechten_bouwt_het_minimum_op(self):
		cao = "Testcao leeg " + frappe.generate_hash(length=5)
		frappe.get_doc({"doctype": "Cao", "cao_naam": cao, "werknemersgroepen": [{"groep": "UTA"}]}).insert()
		frappe.get_doc({"doctype": "Cao Periode", "cao": cao, "werknemersgroep": "UTA", "status": "Concept", "geldig_van": "2025-01-01", "normuren_per_week": 38}).insert()
		mw = self._medewerker()
		frappe.get_doc({"doctype": "Arbeidscontract", "medewerker": mw, "soort": "Onbepaalde tijd", "van": "2026-01-01", "uren_per_week": 38, "cao": cao, "werknemersgroep": "UTA"}).insert()
		self.assertEqual(self._opbouw(mw, 2026, 3), flt(4 * 38 / 12, 2))

	def test_februari_en_schrikkeljaar(self):
		"""Elke maand is een twaalfde, hoe lang hij ook is; binnen de maand gaat het naar rato van de dagen."""
		mw = self._medewerker()
		self._contract(mw, "2027-01-01", tot="2028-02-15", soort="Bepaalde tijd")
		self.assertEqual(self._opbouw(mw, 2027, 2), 13.33)  # 28 dagen
		self.assertEqual(self._opbouw(mw, 2028, 1), 13.33)
		self.assertEqual(self._opbouw(mw, 2028, 2), flt(160 / 12 * 15 / 29, 2))  # schrikkeljaar: 29 dagen
		ander = self._medewerker()
		self._contract(ander, "2027-02-15")
		self.assertEqual(self._opbouw(ander, 2027, 2), flt(160 / 12 * 14 / 28, 2))

	def test_een_heel_jaar_telt_op_tot_het_jaarrecht(self):
		"""Afronding: twaalf keer 13,33 is 159,96 en twaalf keer 16,67 is 200,04. Het jaar moet op het recht uitkomen."""
		voltijd, deeltijd, b = self._medewerker(), self._medewerker(), self._medewerker()
		self._contract(voltijd, "2026-01-01", cao="A")
		self._contract(deeltijd, "2026-01-01", uren=28, cao="A")
		self._contract(b, "2026-01-01", uren=25, cao="B")
		for maand in range(1, 13):
			for mw in (voltijd, deeltijd, b):
				personeel.opbouw_maand(2026, maand, mw)
		self.assertEqual(self._saldo(voltijd), 160)
		self.assertEqual(self._saldo(voltijd, BOVEN), 40)
		self.assertEqual(self._saldo(voltijd, ROOSTERVRIJ), 120)
		self.assertEqual(self._saldo(deeltijd), 112)  # 160 × 28/40
		self.assertEqual(self._saldo(deeltijd, BOVEN), 28)
		self.assertEqual(self._saldo(b), 100)  # 144 × 25/36
		self.assertEqual(self._saldo(b, BOVEN), flt((36 * (5 + 14 / 30) + 54 * (6 + 16 / 30)) / 12 * 25 / 36, 2))

	def test_twee_keer_draaien_geeft_hetzelfde(self):
		mw = self._medewerker()
		self._contract(mw, "2026-01-01", uren=32)
		personeel.boek(mw, WETTELIJK, "Startsaldo", "2026-01-01", 12.5, reden="Test")
		for _keer in (1, 2):
			for maand in (1, 2, 3):
				personeel.opbouw_maand(2026, maand, mw)
			personeel.verval("2026-04-01")
		self.assertEqual(frappe.db.count("Verlofboeking", {"medewerker": mw, "soort": "Opbouw"}), 9)  # drie maanden, drie soorten
		self.assertEqual(self._saldo(mw), flt(12.5 + 3 * 160 * 0.8 / 12, 2))

	# --- startsaldo ----------------------------------------------------------------------------------------

	def test_startsaldo(self):
		mw = self._medewerker()
		self._contract(mw, "2026-01-01")
		personeel.boek(mw, WETTELIJK, "Startsaldo", "2026-01-01", 37.5, opbouwjaar=2025, reden="Overgenomen uit het oude pakket")
		self.assertEqual(self._saldo(mw, datum="2026-01-01"), 37.5)
		self.assertEqual(self._saldo(mw, datum="2025-12-31"), 0)
		negatief = frappe.get_doc({"doctype": "Verlofboeking", "medewerker": mw, "verlofsoort": WETTELIJK, "soort": "Startsaldo", "datum": "2026-01-01", "uren": -8, "reden": "Test"})
		self.assertRaises(frappe.ValidationError, negatief.insert)
		# Een tekort bij de overgang is een correctie, met de hand te boeken.
		frappe.get_doc({"doctype": "Verlofboeking", "medewerker": mw, "verlofsoort": WETTELIJK, "soort": "Correctie", "datum": "2026-01-01", "uren": -8, "reden": "Test"}).insert()
		self.assertEqual(self._saldo(mw), 29.5)

	# --- inhaalslag ----------------------------------------------------------------------------------------

	def _zonder_opbouw_op_de_site(self):
		frappe.db.delete("Verlofboeking", {"soort": "Opbouw"})

	def _dagelijks(self, dag):
		"""De planner draait op `dag`."""
		with self._op(dag):
			personeel.dagelijks()

	def test_inhaalslag_na_een_gemiste_maandafsluiting(self):
		"""Vermoed gat 1: draait de planner niet op de laatste dag van de maand, dan werd die maand nooit geboekt."""
		self._zonder_opbouw_op_de_site()
		mw = self._medewerker()
		self._contract(mw, "2026-01-01")
		self._dagelijks("2026-01-31")
		self.assertEqual(self._geboekt(mw, WETTELIJK, 2026, 1), 13.33)
		# 28 februari en 31 maart gemist (uitrol, storing); op 3 april draait de planner weer.
		self._dagelijks("2026-04-03")
		self.assertEqual(self._geboekt(mw, WETTELIJK, 2026, 2), 13.33)
		self.assertEqual(self._geboekt(mw, WETTELIJK, 2026, 3), 13.33)
		self.assertEqual(self._geboekt(mw, WETTELIJK, 2026, 4), 0)  # april is nog niet om
		aantal = frappe.db.count("Verlofboeking", {"medewerker": mw, "soort": "Opbouw"})
		self._dagelijks("2026-04-04")
		self.assertEqual(frappe.db.count("Verlofboeking", {"medewerker": mw, "soort": "Opbouw"}), aantal)

	def test_inhaalslag_nooit_voor_de_eerste_opbouw_en_hooguit_een_jaar(self):
		self._zonder_opbouw_op_de_site()
		mw = self._medewerker()
		self._contract(mw, "2025-01-01")
		# Een site die nog nooit opbouw had: niets met terugwerkende kracht, de eerste afsluiting is het begin.
		self._dagelijks("2026-03-15")
		self.assertEqual(frappe.db.count("Verlofboeking", {"medewerker": mw, "soort": "Opbouw"}), 0)
		self._dagelijks("2026-03-31")
		self.assertEqual(self._geboekt(mw, WETTELIJK, 2026, 3), 13.33)
		self.assertEqual(self._geboekt(mw, WETTELIJK, 2026, 2), 0)
		# Ruim een jaar stil: alleen de laatste twaalf volle maanden komen terug.
		self.assertEqual(personeel.maanden_in_te_halen("2027-08-10")[0], (2026, 8))
		self.assertEqual(personeel.maanden_in_te_halen("2027-08-10")[-1], (2027, 7))
		self._dagelijks("2027-08-10")
		self.assertEqual(self._geboekt(mw, WETTELIJK, 2026, 7), 0)
		self.assertEqual(self._geboekt(mw, WETTELIJK, 2026, 8), 13.33)
		self.assertEqual(self._geboekt(mw, WETTELIJK, 2027, 7), 13.33)

	def test_inhaalslag_laat_een_geboekte_maand_met_rust(self):
		"""Elke dag: een maand die al opbouw heeft, blijft zoals hij is. De knop boekt wie in zo'n maand ontbreekt."""
		self._zonder_opbouw_op_de_site()
		eerst, later = self._medewerker(), self._medewerker()
		self._contract(eerst, "2026-01-01")
		self._dagelijks("2026-01-31")
		self._dagelijks("2026-02-28")
		self._contract(later, "2026-01-01", uren=20)  # het contract is achteraf ingevoerd
		self._dagelijks("2026-03-05")
		self.assertEqual(self._geboekt(later, WETTELIJK, 2026, 2), 0)
		namen = set(frappe.get_all("Verlofboeking", filters={"medewerker": eerst, "soort": "Opbouw"}, pluck="name"))
		uit = personeel.opbouw_inhalen("2026-03-05", alleen_ontbrekend=True)
		self.assertEqual(self._geboekt(later, WETTELIJK, 2026, 1), 6.67)
		self.assertEqual(self._geboekt(later, WETTELIJK, 2026, 2), 6.67)
		self.assertEqual(set(uit), {"2026-01", "2026-02"})
		self.assertEqual(set(frappe.get_all("Verlofboeking", filters={"medewerker": eerst, "soort": "Opbouw"}, pluck="name")), namen)

	# --- verval --------------------------------------------------------------------------------------------

	def test_verval_per_soort_volgens_de_cao(self):
		mw = self._medewerker()
		self._contract(mw, "2025-01-01", cao="A")
		for maand in range(1, 13):
			personeel.opbouw_maand(2025, maand, mw)
		personeel.verval("2025-12-31")
		self.assertEqual(self._saldo(mw, ROOSTERVRIJ), 120)
		personeel.verval("2026-01-01")  # roostervrij: einde van het jaar
		self.assertEqual(self._saldo(mw, ROOSTERVRIJ), 0)
		self.assertEqual(self._saldo(mw), 160)
		personeel.verval("2026-07-01")  # wettelijk: zes maanden na het jaar
		self.assertEqual(self._saldo(mw), 0)
		personeel.verval("2030-12-31")
		self.assertEqual(self._saldo(mw, BOVEN), 40)
		personeel.verval("2031-01-01")  # bovenwettelijk: vijf jaar na het jaar
		self.assertEqual(self._saldo(mw, BOVEN), 0)

	def test_verval_nooit_bij_cao_b(self):
		mw = self._medewerker()
		self._contract(mw, "2025-01-01", uren=36, cao="B")
		for maand in range(1, 13):
			personeel.opbouw_maand(2025, maand, mw)
		personeel.verval("2035-01-01")
		self.assertEqual(self._saldo(mw, BOVEN), 36)
		self.assertEqual(self._saldo(mw), 0)

	def test_verval_oudste_eerst_met_opname_ertussen(self):
		mw = self._medewerker()
		self._contract(mw, "2025-01-01", cao="A")
		for maand in range(1, 13):
			personeel.opbouw_maand(2025, maand, mw)
		for maand in range(1, 7):
			personeel.opbouw_maand(2026, maand, mw)
		# 160 uit 2025 en 80 uit 2026. In maart 100 uur op, in mei 20: dat gaat van 2025 af.
		personeel.boek(mw, WETTELIJK, "Opname", "2026-03-02", -100)
		personeel.boek(mw, WETTELIJK, "Opname", "2026-05-11", -20)
		self.assertEqual(personeel.per_opbouwjaar(mw, WETTELIJK, "2026-06-30")["jaren"], {2025: 40.0, 2026: 80.0})
		personeel.verval("2026-07-01")
		vervallen = frappe.get_all("Verlofboeking", filters={"medewerker": mw, "soort": "Verval", "verlofsoort": WETTELIJK}, fields=["opbouwjaar", "uren", "datum"])
		self.assertEqual([(v.opbouwjaar, v.uren, str(v.datum)) for v in vervallen], [(2025, -40.0, "2026-07-01")])
		self.assertEqual(self._saldo(mw), 80)
		# Na het verval nog een opname: die gaat van 2026 af, en er vervalt niets dubbel.
		personeel.boek(mw, WETTELIJK, "Opname", "2026-08-03", -30)
		personeel.verval("2026-08-04")
		self.assertEqual(frappe.db.count("Verlofboeking", {"medewerker": mw, "soort": "Verval", "verlofsoort": WETTELIJK}), 1)
		self.assertEqual(personeel.per_opbouwjaar(mw, WETTELIJK, "2026-08-04")["jaren"], {2025: 0.0, 2026: 50.0})

	def test_verval_van_het_wettelijke_minimum_zonder_cao(self):
		"""Zonder cao is er geen cao-periode die de vervalregel geeft: die komt uit de Bedrijfsinstellingen."""
		mw = self._medewerker()
		self._contract(mw, "2025-01-01", uren=40, cao=None)
		for maand in range(1, 13):
			personeel.opbouw_maand(2025, maand, mw)
		self.assertEqual(self._saldo(mw), 160)
		personeel.verval("2026-06-30")
		self.assertEqual(self._saldo(mw), 160)
		personeel.verval("2026-07-01")
		self.assertEqual(self._saldo(mw), 0)
		ander = self._medewerker()
		self._contract(ander, "2025-01-01", uren=40, cao=None)
		personeel.opbouw_maand(2025, 12, ander)
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf, "verval_zonder_cao", "Nooit")
		personeel.verval("2026-07-02")
		self.assertEqual(self._saldo(ander), 13.33)

	# --- aanvragen -----------------------------------------------------------------------------------------

	def test_opname_halve_dag_annuleren_en_afwijzen(self):
		mw = self._medewerker()
		self._contract(mw, "2026-01-01", uren=32, patroon={"Maandag": 8, "Dinsdag": 8, "Woensdag": 8, "Donderdag": 8})
		personeel.boek(mw, WETTELIJK, "Startsaldo", "2026-01-01", 40, reden="Test")
		with self._op("2026-06-01"):
			# Maandag tot en met vrijdag: de vrije vrijdag kost niets.
			opname = self._aanvraag(mw, "2026-06-08", "2026-06-12", status="Approved").insert()
			self.assertEqual(opname.xyz_uren, 32)
			opname.submit()
			self.assertEqual(self._saldo(mw), 8)
			boeking = frappe.get_all("Verlofboeking", filters={"bron": opname.name}, fields=["soort", "uren", "datum"])
			self.assertEqual([(b.soort, b.uren, str(b.datum)) for b in boeking], [("Opname", -32.0, "2026-06-08")])
			# Een halve dag: de helft van de uren van die dag.
			halve = self._aanvraag(mw, "2026-06-16", status="Approved", half_day=1, half_day_date="2026-06-16").insert()
			self.assertEqual(halve.xyz_uren, 4)
			halve.submit()
			self.assertEqual(self._saldo(mw), 4)
			# Annuleren haalt de boeking weg.
			opname.cancel()
			self.assertFalse(frappe.db.exists("Verlofboeking", {"bron": opname.name}))
			self.assertEqual(self._saldo(mw), 36)
			# Afwijzen boekt niets.
			afgewezen = self._aanvraag(mw, "2026-06-22", "2026-06-23", status="Rejected").insert()
			afgewezen.submit()
			self.assertFalse(frappe.db.exists("Verlofboeking", {"bron": afgewezen.name}))
			self.assertEqual(self._saldo(mw), 36)
			# Een dag zonder werkuren vraagt geen verlof.
			self.assertRaises(frappe.ValidationError, self._aanvraag(mw, "2026-06-26").insert)

	def test_aanvraag_telt_de_opbouw_die_nog_komt(self):
		"""Vermoed gat 3a: in januari kon je de zomervakantie niet aanvragen, want alleen geboekte uren telden."""
		mw = self._medewerker()
		self._contract(mw, "2026-01-01")
		personeel.boek(mw, WETTELIJK, "Startsaldo", "2026-01-01", 16, reden="Test")
		with self._op("2026-01-15"):
			# Drie weken in augustus: 120 uur. Tot 3 augustus komt er zeven keer 13,33 bij: 16 + 93,33 = 109,33.
			te_veel = self._aanvraag(mw, "2026-08-03", "2026-08-21")
			with self.assertRaises(frappe.ValidationError) as fout:
				te_veel.insert()
			for getal in ("120", "109,33", "16", "93,33"):
				self.assertIn(getal, str(fout.exception).replace(".", ","))
			ruimte = personeel.beschikbaar(mw, WETTELIJK, "2026-08-03")
			self.assertEqual((ruimte.saldo, ruimte.opbouw, ruimte.gereserveerd, ruimte.beschikbaar), (16, 93.33, 0, 109.33))
			# Twee weken past wel.
			self._aanvraag(mw, "2026-08-03", "2026-08-14").insert()

	def test_aanvraag_reserveert_andere_open_aanvragen(self):
		"""Vermoed gat 3b: twee open aanvragen pasten elk apart, samen niet, en gingen er allebei door."""
		mw = self._medewerker()
		self._contract(mw, "2026-01-01")
		personeel.boek(mw, WETTELIJK, "Startsaldo", "2026-01-01", 40, reden="Test")
		with self._op("2026-06-01"):
			eerste = self._aanvraag(mw, "2026-06-08", "2026-06-10").insert()  # 24 uur
			with self.assertRaises(frappe.ValidationError) as fout:
				self._aanvraag(mw, "2026-06-15", "2026-06-17").insert()  # nog 24 uur: samen 48
			self.assertIn("24", str(fout.exception))
			self._aanvraag(mw, "2026-06-15", "2026-06-16").insert()  # 16 uur past
			# De eerste aanvraag zelf opnieuw opslaan telt zichzelf niet mee.
			eerste.reload()
			eerste.description = "Gewijzigd"
			eerste.save()

	def test_aanvraag_mag_later_verlof_niet_onder_nul_brengen(self):
		mw = self._medewerker()
		self._contract(mw, "2026-01-01")
		personeel.boek(mw, WETTELIJK, "Startsaldo", "2026-01-01", 40, reden="Test")
		with self._op("2026-06-01"):
			later = self._aanvraag(mw, "2026-06-22", "2026-06-26", status="Approved").insert()  # 40 uur, goedgekeurd
			later.submit()
			# Op 8 juni staat er 40 uur, maar die is voor 22 juni al vergeven en er komt tot dan niets bij.
			self.assertRaises(frappe.ValidationError, self._aanvraag(mw, "2026-06-08").insert)
			# Na 30 juni is er weer 13,33 uur opgebouwd.
			self._aanvraag(mw, "2026-07-06").insert()

	def test_negatief_saldo_toegestaan_of_niet(self):
		mw = self._medewerker()
		self._contract(mw, "2026-01-01")
		with self._op("2026-06-01"):
			self.assertRaises(frappe.ValidationError, self._aanvraag(mw, "2026-06-08", soort=BOVEN).insert)
			bijzonder = self._aanvraag(mw, "2026-06-08", soort=BIJZONDER, status="Approved").insert()
			bijzonder.submit()
		self.assertEqual(self._saldo(mw, BIJZONDER), -8)

	def test_bovenwettelijk_naast_wettelijk(self):
		"""Elke soort heeft zijn eigen saldo: een opname van de ene raakt de andere niet."""
		mw = self._medewerker()
		self._contract(mw, "2026-01-01")
		for maand in range(1, 7):
			personeel.opbouw_maand(2026, maand, mw)
		with self._op("2026-07-01"):
			boven = self._aanvraag(mw, "2026-07-06", "2026-07-07", soort=BOVEN, status="Approved").insert()  # 16 van de 20
			boven.submit()
			self.assertRaises(frappe.ValidationError, self._aanvraag(mw, "2026-07-08", soort=BOVEN).insert)  # 4 over, 8 nodig
			wettelijk = self._aanvraag(mw, "2026-07-08", "2026-07-10", status="Approved").insert()
			wettelijk.submit()
		self.assertEqual(self._saldo(mw, BOVEN), 4)
		self.assertEqual(self._saldo(mw), 56)
		self.assertEqual(self._saldo(mw, ROOSTERVRIJ), 60)

	def test_geen_cao_kan_verlof_opnemen(self):
		"""De klacht van de demonstratie: zonder cao stond er 0 uur beschikbaar."""
		mw = self._medewerker()
		self._contract(mw, "2026-01-01", uren=40, cao=None)
		for maand in range(1, 7):
			personeel.opbouw_maand(2026, maand, mw)
		self.assertEqual(self._saldo(mw), 80)
		with self._op("2026-07-01"):
			aanvraag = self._aanvraag(mw, "2026-07-06", "2026-07-10", status="Approved").insert()
			aanvraag.submit()
		self.assertEqual(self._saldo(mw), 40)
