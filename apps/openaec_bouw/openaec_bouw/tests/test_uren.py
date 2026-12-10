"""Uren en weekstaat: de week naast het rooster, indienen en beoordelen, de urenstaat en het doorbelasten."""

from datetime import timedelta

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt

from openaec_bouw import uren


class TestUren(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if "hrms" not in frappe.get_installed_apps():
			self.skipTest("Frappe HR staat niet op deze site")
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		self.activiteit = "Proefwerk"
		if not frappe.db.exists("Activity Type", self.activiteit):
			frappe.get_doc({"doctype": "Activity Type", "activity_type": self.activiteit, "costing_rate": 40, "billing_rate": 75}).insert()
		self.medewerker = self._medewerker()
		# Een week ruim in het verleden, zonder feestdagen: de eerste volle week van maart.
		self.week = uren.maandag("2026-03-04")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _medewerker(self, **extra) -> str:
		gender = frappe.get_all("Gender", pluck="name", limit=1) or [frappe.get_doc({"doctype": "Gender", "gender": "Onbekend"}).insert().name]
		return frappe.get_doc(
			{"doctype": "Employee", "first_name": "Proef", "last_name": frappe.generate_hash(length=5), "gender": gender[0], "date_of_birth": "1990-01-01", "date_of_joining": "2025-01-01", "company": self.bedrijf, "status": "Active", **extra}
		).insert().name

	def _contract(self, medewerker, uren_per_week=40):
		doc = frappe.get_doc({"doctype": "Arbeidscontract", "medewerker": medewerker, "soort": "Onbepaalde tijd", "van": "2025-01-01", "uren_per_week": uren_per_week})
		for dag in ("Maandag", "Dinsdag", "Woensdag", "Donderdag", "Vrijdag"):
			doc.append("werkpatroon", {"weekdag": dag, "uren": uren_per_week / 5})
		return doc.insert()

	def _project(self, **extra) -> str:
		return frappe.get_doc({"doctype": "Project", "project_name": "Proef uren " + frappe.generate_hash(length=5), "company": self.bedrijf, **extra}).insert().name

	def _week(self, regels=None, **velden):
		return frappe.get_doc({"doctype": "Weekstaat", "medewerker": self.medewerker, "week_van": self.week, "regels": regels or [], **velden}).insert()

	def _regel(self, **velden):
		return {"activiteit": self.activiteit, "ma": 8, "di": 8, "wo": 8, "do": 8, "vr": 8, **velden}

	def test_week_begint_op_maandag_en_telt_op(self):
		w = self._week([self._regel(), {"activiteit": self.activiteit, "za": 3, "doorbelasten": 1}], week_van=self.week + timedelta(days=3))
		self.assertEqual(w.week_van, self.week)
		self.assertEqual(w.week, "2026-10")
		self.assertEqual(w.status, "Concept")
		self.assertEqual(w.bedrijf, self.bedrijf)
		self.assertEqual([r.totaal for r in w.regels], [40, 3])
		self.assertEqual(w.uren, 43)
		self.assertEqual(w.doorbelastbaar, 3)

	def test_verschil_met_het_rooster(self):
		self._contract(self.medewerker, 40)
		w = self._week([self._regel(vr=6)])
		self.assertEqual(w.contracturen, 40)
		self.assertEqual(w.verschil, -2)
		# Zonder contract is er geen rooster om mee te vergelijken.
		ander = self._medewerker()
		zonder = frappe.get_doc({"doctype": "Weekstaat", "medewerker": ander, "week_van": self.week, "regels": [self._regel()]}).insert()
		self.assertEqual(zonder.contracturen, 0)
		self.assertEqual(zonder.verschil, 40)

	def test_een_week_per_medewerker_en_grenzen(self):
		self._week([self._regel()])
		with self.assertRaises(frappe.ValidationError):
			self._week([self._regel()])
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Weekstaat", "medewerker": self.medewerker, "week_van": self.week + timedelta(days=7), "regels": [self._regel(ma=20), self._regel(ma=6)]}).insert()
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Weekstaat", "medewerker": self.medewerker, "week_van": self.week + timedelta(days=14), "regels": [self._regel(ma=-1)]}).insert()

	def test_indienen_goedkeuren_en_de_urenstaat(self):
		project = self._project()
		w = self._week([self._regel(project=project, doorbelasten=1), {"activiteit": self.activiteit, "ma": 1}])
		self.assertEqual(uren.indien(w.name), "Ingediend")
		w.reload()
		# Een ingediende week verandert niet meer.
		w.opmerking = "nog iets"
		with self.assertRaises(frappe.ValidationError):
			w.save()
		self.assertEqual(uren.keur_goed(w.name), "Goedgekeurd")
		w.reload()
		self.assertTrue(w.urenstaat)
		staat = frappe.get_doc("Timesheet", w.urenstaat)
		self.assertEqual(staat.docstatus, 1)
		self.assertEqual(staat.employee, self.medewerker)
		self.assertEqual(flt(staat.total_hours), 41)
		self.assertEqual(flt(staat.total_billable_hours), 40)
		# Vijf dagen met het project, en op maandag een tweede regel erachteraan.
		self.assertEqual(len(staat.time_logs), 6)
		maandag = sorted((l for l in staat.time_logs if l.from_time.date() == self.week), key=lambda l: l.from_time)
		self.assertEqual(maandag[0].to_time, maandag[1].from_time)
		self.assertEqual(maandag[0].from_time.hour, uren.BEGIN)
		with self.assertRaises(frappe.ValidationError):
			w.delete()

	def test_afkeuren_vraagt_een_reden_en_opnieuw_indienen(self):
		w = self._week([self._regel()])
		uren.indien(w.name)
		with self.assertRaises(frappe.ValidationError):
			uren.keur_af(w.name, " ")
		self.assertEqual(uren.keur_af(w.name, "Vrijdag was je vrij"), "Afgekeurd")
		w.reload()
		self.assertEqual(w.reden, "Vrijdag was je vrij")
		w.regels[0].vr = 0
		w.save()
		self.assertEqual(w.uren, 32)
		self.assertEqual(uren.indien(w.name), "Ingediend")
		self.assertFalse(frappe.db.get_value("Weekstaat", w.name, "reden"))

	def test_heropenen_annuleert_de_urenstaat(self):
		w = self._week([self._regel()])
		uren.indien(w.name)
		uren.keur_goed(w.name)
		staat = frappe.db.get_value("Weekstaat", w.name, "urenstaat")
		self.assertEqual(uren.heropen(w.name), "Concept")
		self.assertEqual(frappe.db.get_value("Timesheet", staat, "docstatus"), 2)
		self.assertFalse(frappe.db.get_value("Weekstaat", w.name, "urenstaat"))
		# Opnieuw goedkeuren kan: de geannuleerde urenstaat zit niet in de weg.
		uren.indien(w.name)
		uren.keur_goed(w.name)
		self.assertEqual(frappe.db.get_value("Weekstaat", w.name, "elders"), 0)

	def test_wie_mag_zien_en_beoordelen(self):
		def gebruiker(naam):
			mail = f"{naam}-{frappe.generate_hash(length=5)}@example.com"
			doc = frappe.get_doc({"doctype": "User", "email": mail, "first_name": naam, "send_welcome_email": 0, "roles": [{"role": "Employee"}]}).insert()
			return doc.name

		chef_gebruiker, eigen_gebruiker, ander_gebruiker = gebruiker("chef"), gebruiker("eigen"), gebruiker("ander")
		chef = self._medewerker(user_id=chef_gebruiker)
		self._medewerker(user_id=ander_gebruiker)
		frappe.db.set_value("Employee", self.medewerker, {"user_id": eigen_gebruiker, "reports_to": chef})
		w = self._week([self._regel()])
		self.assertEqual(uren.beoordelaars(self.medewerker), [chef_gebruiker])
		self.assertTrue(uren.has_permission(w, "write", eigen_gebruiker))
		self.assertTrue(uren.has_permission(w, "read", chef_gebruiker))
		self.assertFalse(uren.has_permission(w, "write", chef_gebruiker))
		self.assertFalse(uren.has_permission(w, "read", ander_gebruiker))
		self.assertIn(self.medewerker, uren.query(chef_gebruiker))
		self.assertNotIn(self.medewerker, uren.query(ander_gebruiker))
		self.assertEqual(uren.query("Administrator"), "")
		# Niemand keurt zijn eigen week goed; de leidinggevende wel.
		self.assertFalse(uren.mag_beoordelen(w, eigen_gebruiker))
		self.assertFalse(uren.mag_beoordelen(w, ander_gebruiker))
		self.assertTrue(uren.mag_beoordelen(w, chef_gebruiker))
		frappe.set_user(eigen_gebruiker)
		uren.indien(w.name)
		with self.assertRaises(frappe.PermissionError):
			uren.keur_goed(w.name)
		frappe.set_user(chef_gebruiker)
		self.assertEqual(uren.keur_goed(w.name), "Goedgekeurd")
		frappe.set_user("Administrator")
		melding = frappe.get_all("Notification Log", filters={"document_type": "Weekstaat", "document_name": w.name}, fields=["for_user", "subject"])
		self.assertEqual({m.for_user for m in melding}, {chef_gebruiker, eigen_gebruiker})

	def test_voorstel_neemt_de_regels_van_de_vorige_week(self):
		project = self._project()
		self._week([self._regel(project=project, doorbelasten=1)])
		v = uren.voorstel(self.medewerker)
		self.assertEqual(v["week_van"], str(self.week + timedelta(days=7)))
		self.assertEqual([(r.project, r.activiteit, r.doorbelasten) for r in v["regels"]], [(project, self.activiteit, 1)])

	def test_herinnering_alleen_wie_niets_indiende(self):
		self._contract(self.medewerker, 40)
		ander = self._medewerker()
		self._contract(ander, 40)
		w = self._week([self._regel()])
		namen = [m.name for m in uren.ontbreekt(self.week)]
		# Een concept telt niet als ingediend.
		self.assertIn(self.medewerker, namen)
		self.assertIn(ander, namen)
		uren.indien(w.name)
		namen = [m.name for m in uren.ontbreekt(self.week)]
		self.assertNotIn(self.medewerker, namen)
		self.assertIn(ander, namen)
		# Alleen op maandag.
		self.assertEqual(uren.herinner(self.week + timedelta(days=8)), 0)

	def test_doorbelasten_op_een_conceptfactuur(self):
		klant = frappe.get_all("Customer", pluck="name", limit=1)
		if not klant:
			self.skipTest("Geen klant op deze site")
		project = self._project(customer=klant[0])
		w = self._week([self._regel(project=project, doorbelasten=1), self._regel(project=project, ma=0, di=0, wo=0, do=0, vr=2)])
		uren.indien(w.name)
		uren.keur_goed(w.name)
		open_ = uren.door_te_belasten(project=project)
		self.assertEqual(len(open_), 1)
		self.assertEqual(flt(open_[0].uren), 40)
		self.assertEqual(flt(open_[0].bedrag), 40 * 75)
		naam = uren.factuur(project)
		factuur = frappe.get_doc("Sales Invoice", naam)
		self.assertEqual(factuur.docstatus, 0)
		self.assertEqual(flt(factuur.net_total), 3000)
		self.assertEqual(len(factuur.timesheets), 5)
		# Wat op een factuur staat, is niet meer open; heropenen kan dan niet.
		self.assertEqual(uren.door_te_belasten(project=project), [])
		with self.assertRaises(frappe.ValidationError):
			uren.heropen(w.name)
		# Een verwijderde factuur geeft de uren weer vrij.
		factuur.delete()
		self.assertEqual(flt(uren.door_te_belasten(project=project)[0].uren), 40)

	# --- Kilometers en onkosten ---------------------------------------------------------------------------

	def _rit(self, dag=1, **velden):
		return frappe.get_doc({"doctype": "Kilometerregistratie", "employee": self.medewerker, "datum": self.week + timedelta(days=dag), "van": "Zwolle", "naar": "Kampen", "kilometers": 20, **velden}).insert()

	def test_rit_rekent_tarief_en_retour(self):
		frappe.db.set_value("Instelling", "km-tarief", "setting_value", "0.25")
		enkel, retour = self._rit(), self._rit(dag=2, retour=1)
		self.assertEqual(enkel.tarief_per_km, 0.25)
		self.assertEqual(enkel.bedrag, 5)
		self.assertEqual(retour.bedrag, 10)
		# Wat het scherm zelf meegeeft, blijft staan.
		self.assertEqual(self._rit(dag=3, tarief_per_km=0.3, bedrag=7).bedrag, 7)

	def test_ritten_en_onkosten_op_de_week_en_mee_met_de_status(self):
		frappe.db.set_value("Instelling", "km-tarief", "setting_value", "0.25")
		rit = self._rit(retour=1)
		self._rit(dag=9)  # de week erna
		soort = frappe.get_all("Onkostensoort", pluck="name", limit=1)[0]
		kosten = frappe.get_doc({"doctype": "Onkosten", "employee": self.medewerker, "datum": self.week, "soort": soort, "bedrag": 12.5}).insert()
		afgewezen = frappe.get_doc({"doctype": "Onkosten", "employee": self.medewerker, "datum": self.week, "soort": soort, "bedrag": 99, "status": "Afgewezen"}).insert()
		w = self._week([self._regel()])
		self.assertEqual(w.kilometers, 40)
		self.assertEqual(w.kilometervergoeding, 10)
		self.assertEqual(w.onkosten, 12.5)
		self.assertEqual(w.vergoeding, 22.5)
		v = uren.bij_week(w.name)
		self.assertEqual([r.name for r in v.ritten], [rit.name])
		self.assertEqual([r.name for r in v.kosten], [kosten.name])

		def status():
			return [frappe.db.get_value(d.doctype, d.name, "status") for d in (rit, kosten, afgewezen)]

		uren.indien(w.name)
		self.assertEqual(status(), ["Ingediend", "Ingediend", "Afgewezen"])
		uren.keur_af(w.name, "Rit klopt niet")
		self.assertEqual(status(), ["Concept", "Concept", "Afgewezen"])
		uren.indien(w.name)
		uren.keur_goed(w.name)
		self.assertEqual(status(), ["Goedgekeurd", "Goedgekeurd", "Afgewezen"])
		self.assertEqual(frappe.db.get_value("Kilometerregistratie", rit.name, "goedgekeurd_door"), "Administrator")
		uren.heropen(w.name)
		self.assertEqual(status(), ["Concept", "Concept", "Afgewezen"])
		self.assertFalse(frappe.db.get_value("Kilometerregistratie", rit.name, "goedgekeurd_door"))

	def test_kilometers_uit_de_reisaanvraag_van_de_maand(self):
		if not frappe.db.has_column("Travel Itinerary", "xyz_afstand"):
			self.skipTest("De velden van de reisaanvraag staan niet op deze site")
		self.assertEqual(self._week([self._regel()]).kilometers, 0)
		if not frappe.db.exists("Instelling", "km-via-reisaanvraag"):
			frappe.get_doc({"doctype": "Instelling", "setting_key": "km-via-reisaanvraag", "setting_value": "1"}).insert()
		else:
			frappe.db.set_value("Instelling", "km-via-reisaanvraag", "setting_value", "1")
		self.assertTrue(uren.km_via_reisaanvraag())
		# Rechtstreeks een rit in een reisaanvraag: de test gaat over het optellen, niet over de reisaanvraag zelf.
		aanvraag = frappe.get_doc({"doctype": "Travel Request", "name": "REIS-PROEF", "employee": self.medewerker, "docstatus": 0})
		aanvraag.db_insert()
		for dag, km in ((1, 30), (20, 50)):
			frappe.get_doc(
				{"doctype": "Travel Itinerary", "parent": aanvraag.name, "parenttype": "Travel Request", "parentfield": "itinerary", "departure_date": f"{self.week + timedelta(days=dag)} 08:00:00", "travel_from": "Zwolle", "travel_to": "Deventer", "xyz_afstand": km, "xyz_reiskosten": km * 0.23, "idx": dag}
			).db_insert()
		v = uren.vergoedingen(self.medewerker, self.week)
		self.assertEqual(v.kilometers, 30)
		self.assertEqual(v.kilometervergoeding, 6.9)
		self.assertEqual(v.ritten[0].doctype, "Travel Request")

	# --- Klaarzetten --------------------------------------------------------------------------------------

	def _instelling(self, keuze):
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf, {"weekstaat_maken": keuze, "weekstaat_activiteit": self.activiteit})

	def _mw(self, naam=None):
		return frappe.db.get_value("Employee", naam or self.medewerker, ["name", "company", "xyz_weekstaat"], as_dict=True)

	def test_wijze_volgt_het_bedrijf_de_medewerker_en_het_contract(self):
		self._instelling("Niet automatisch")
		self.assertEqual(uren.wijze(self._mw()), "Niet automatisch")
		self._instelling("Elke week")
		self.assertEqual(uren.wijze(self._mw()), "Elke week")
		frappe.db.set_value("Employee", self.medewerker, "xyz_weekstaat", "Niet automatisch")
		self.assertEqual(uren.wijze(self._mw()), "Niet automatisch")
		# Een oproepkracht krijgt bij Elke week alleen een week als hij is ingepland.
		oproep = self._medewerker()
		frappe.get_doc({"doctype": "Arbeidscontract", "medewerker": oproep, "soort": "Oproepcontract", "van": "2025-01-01"}).insert()
		self.assertEqual(uren.wijze(self._mw(oproep), self.week), "Alleen als ingepland")
		frappe.db.set_value("Employee", oproep, "xyz_weekstaat", "Elke week")
		self.assertEqual(uren.wijze(self._mw(oproep), self.week), "Elke week")

	def test_klaarzetten_elke_week_en_alleen_als_ingepland(self):
		self._instelling("Elke week")
		project = self._project()
		vorige = frappe.get_doc({"doctype": "Weekstaat", "medewerker": self.medewerker, "week_van": self.week - timedelta(days=7), "regels": [self._regel(project=project)]}).insert()
		oproep = self._medewerker()
		frappe.get_doc({"doctype": "Arbeidscontract", "medewerker": oproep, "soort": "Oproepcontract", "van": "2025-01-01"}).insert()
		uit = uren.maak_weken(self.week, self.bedrijf)
		week = frappe.get_doc("Weekstaat", {"medewerker": self.medewerker, "week_van": self.week})
		# De vaste kracht: de regels van de vorige week, zonder uren.
		self.assertEqual(week.klaargezet, 1)
		self.assertEqual([(r.project, r.activiteit, r.totaal) for r in week.regels], [(project, self.activiteit, 0)])
		self.assertFalse(frappe.db.exists("Weekstaat", {"medewerker": oproep, "week_van": self.week}))
		self.assertGreaterEqual(uit["niet_ingepland"], 1)
		# Opnieuw draaien maakt niets dubbel.
		self.assertEqual(frappe.db.count("Weekstaat", {"medewerker": self.medewerker}), 2)
		uren.maak_weken(self.week, self.bedrijf)
		self.assertEqual(frappe.db.count("Weekstaat", {"medewerker": self.medewerker}), 2)
		# De oproepkracht wordt ingepland: een taak op zijn naam met een datum in de week.
		gebruiker = frappe.get_doc({"doctype": "User", "email": f"oproep-{frappe.generate_hash(length=5)}@example.com", "first_name": "Oproep", "send_welcome_email": 0, "roles": [{"role": "Employee"}]}).insert().name
		frappe.db.set_value("Employee", oproep, "user_id", gebruiker)
		self.assertEqual(uren.ingepland(oproep, self.week), [])
		taak = frappe.get_doc({"doctype": "Task", "subject": "Proef inplannen", "project": project, "exp_start_date": self.week + timedelta(days=1), "exp_end_date": self.week + timedelta(days=2)}).insert()
		frappe.get_doc({"doctype": "ToDo", "allocated_to": gebruiker, "reference_type": "Task", "reference_name": taak.name, "description": "Proef"}).insert()
		self.assertEqual(uren.ingepland(oproep, self.week), [{"project": project, "taak": taak.name}])
		self.assertEqual(uren.ingepland(oproep, self.week + timedelta(days=7)), [])
		uren.maak_weken(self.week, self.bedrijf)
		week = frappe.get_doc("Weekstaat", {"medewerker": oproep, "week_van": self.week})
		self.assertEqual([(r.project, r.taak, r.activiteit) for r in week.regels], [(project, taak.name, self.activiteit)])
		# Wie klaargezet is en niets indient, krijgt de herinnering, ook zonder rooster.
		self.assertIn(oproep, [m.name for m in uren.ontbreekt(self.week)])
		self.assertTrue(frappe.db.exists("Notification Log", {"for_user": gebruiker, "document_type": "Weekstaat", "document_name": week.name}))
		self.assertTrue(vorige.name)

	def test_niet_automatisch_maakt_niets(self):
		self._instelling("Niet automatisch")
		uren.maak_weken(self.week, self.bedrijf)
		self.assertFalse(frappe.db.exists("Weekstaat", {"medewerker": self.medewerker, "week_van": self.week}))
