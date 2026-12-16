"""Service en onderhoud: de klant van een plek, het contract, terugkerend onderhoud, storingen, de werkbon en de factuur."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, flt, get_datetime, getdate, time_diff_in_hours, today

from openaec_bouw import bedrijfsinstellingen, service, vastgoed


class TestService(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		vastgoed.na_migratie()
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		bedrijfsinstellingen.voor(self.bedrijf)
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf, {"verkoop_uurtarief": 80, "voorrijkosten": 45})
		self.klant = frappe.get_doc({"doctype": "Customer", "customer_name": "Proefklant service " + frappe.generate_hash(length=5)}).insert().name
		self.gebouw = frappe.get_doc({"doctype": "Location", "location_name": "Proefpand " + frappe.generate_hash(length=5), "is_group": 1, "xyz_soort_locatie": "Gebouw", "xyz_bedrijf": self.bedrijf, "xyz_klant": self.klant}).insert().name
		self.ruimte = frappe.get_doc({"doctype": "Location", "location_name": "Ketelhuis " + frappe.generate_hash(length=5), "parent_location": self.gebouw, "xyz_soort_locatie": "Ruimte"}).insert().name
		self.ketel = frappe.get_doc({"doctype": "Gebouwelement", "naam": "Cv-ketel proef", "locatie": self.ruimte, "status": "In gebruik"}).insert()
		self.soort = frappe.db.get_value("Keuringsoort", {"interval_maanden": (">", 0), "conditiemeting": 0}, "name")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _contract(self, **velden):
		return frappe.get_doc(
			{
				"doctype": "Onderhoudscontract", "titel": "Onderhoud ketelhuis", "klant": self.klant, "bedrijf": self.bedrijf, "locatie": self.gebouw, "status": "Lopend", "van": add_months(today(), -1), "prijs_per_jaar": 1200,
				"regels": [{"omschrijving": "Jaarlijkse beurt cv-ketel", "element": self.ketel.name, "interval_maanden": 12, "keuringsoort": self.soort}],
				**velden,
			}
		).insert()

	def _bon(self, **velden):
		return frappe.get_doc({"doctype": "Werkbon", "klant": self.klant, "bedrijf": self.bedrijf, "melding": "Proef", **velden}).insert()

	# --- installaties bij een klant ---

	def test_installatie_is_van_de_klant_van_de_plek(self):
		self.assertEqual(service.klant_van(self.ruimte), self.klant)
		self.assertEqual(self.ketel.klant, self.klant)
		uit = service.bij_klant(self.klant)
		self.assertEqual(([p.name for p in uit["plekken"]], [i.name for i in uit["installaties"]]), ([self.gebouw], [self.ketel.name]))
		# De plek gaat naar een andere klant: wat er hangt, volgt.
		ander = frappe.get_doc({"doctype": "Customer", "customer_name": "Andere proefklant " + frappe.generate_hash(length=5)}).insert().name
		plek = frappe.get_doc("Location", self.gebouw)
		plek.xyz_klant = ander
		plek.save()
		self.assertEqual(frappe.db.get_value("Gebouwelement", self.ketel.name, "klant"), ander)

	def test_product_van_de_groothandel_vult_de_installatie(self):
		from openaec_bouw import voorraad

		artikel = voorraad._nieuw_artikel("Proefketel " + frappe.generate_hash(length=5), None)
		product = frappe.get_doc({"doctype": "Voorraadproduct", "productnaam": "Ketel HR 28 kW", "artikel": artikel, "merk": "Warmtec", "aantal_per_verpakking": 1, "artikelnummer_leverancier": "WT-28"}).insert().name
		self.ketel.product = product
		self.ketel.save()
		self.assertEqual((self.ketel.artikel, self.ketel.merk, self.ketel.artikelnummer, self.ketel.type_aanduiding), (artikel, "Warmtec", "WT-28", "Ketel HR 28 kW"))

	# --- contract en terugkerend onderhoud ---

	def test_contract_plant_de_beurt_en_schuift_op(self):
		c = self._contract()
		self.assertEqual(getdate(c.regels[0].volgende), getdate(c.van))
		self.assertEqual(getdate(c.volgende_factuur), getdate(c.van))
		self.assertEqual(service.plan_onderhoud(), 1)
		self.assertEqual(service.plan_onderhoud(), 0)
		bon = frappe.get_doc("Werkbon", frappe.db.get_value("Onderhoudscontract Regel", c.regels[0].name, "werkbon"))
		self.assertEqual((bon.soort, bon.klant, bon.element, bon.contract, bon.onder_contract, bon.keuringsoort), ("Inspectie", self.klant, self.ketel.name, c.name, 1, self.soort))
		service.begin(bon.name)
		uit = service.rond_af(bon.name, bevindingen="Ketel gereinigd, druk bijgevuld.", uren=1.5, uitslag="Goedgekeurd")
		# De keuring van de installatie is vastgelegd en de regel schuift een jaar op.
		keuring = frappe.get_doc("Keuring", uit["keuring"])
		self.assertEqual((keuring.element, keuring.soort, keuring.uitslag), (self.ketel.name, self.soort, "Goedgekeurd"))
		self.assertEqual(frappe.db.get_value("Gebouwelement", self.ketel.name, "keuring_status"), "Geldig")
		regel = frappe.db.get_value("Onderhoudscontract Regel", c.regels[0].name, ["laatst", "volgende", "werkbon"], as_dict=True)
		self.assertEqual((getdate(regel.laatst), getdate(regel.volgende), regel.werkbon), (getdate(today()), getdate(add_months(today(), 12)), None))
		self.assertEqual(service.plan_onderhoud(), 0)
		# Onder het contract: niets te factureren.
		self.assertEqual(uit["totaal"], 0)
		with self.assertRaises(frappe.ValidationError):
			service.factuur(bon.name)

	def test_contract_wordt_per_periode_gefactureerd(self):
		c = self._contract(facturering="Per kwartaal")
		self.assertEqual(service.factureer_contracten(), 1)
		factuur = frappe.get_last_doc("Sales Invoice", filters={"customer": self.klant})
		self.assertEqual((factuur.docstatus, flt(factuur.net_total)), (0, 300))
		self.assertEqual(getdate(frappe.db.get_value("Onderhoudscontract", c.name, "volgende_factuur")), getdate(add_months(c.van, 3)))
		self.assertEqual(service.factureer_contracten(), 0)

	# --- storing ---

	def test_storing_onder_contract_heeft_een_responstijd(self):
		c = self._contract(dekking="Onderhoud en storingen", responstijd_uren=4)
		uit = service.meld_storing(self.klant, "Geen warm water", element=self.ketel.name)
		bon = frappe.get_doc("Werkbon", uit["werkbon"])
		self.assertEqual((bon.soort, bon.spoed, bon.contract, bon.onder_contract, bon.locatie, bon.bedrijf), ("Storing", 1, c.name, 1, self.ruimte, self.bedrijf))
		self.assertEqual(round(time_diff_in_hours(get_datetime(bon.uiterlijk), get_datetime(bon.gemeld_op))), 4)
		with self.assertRaises(frappe.ValidationError):
			service.meld_storing(self.klant, " ")

	def test_storing_buiten_de_dekking_wordt_gefactureerd(self):
		self._contract(dekking="Alleen onderhoud")
		bon = frappe.get_doc("Werkbon", service.meld_storing(self.klant, "Lekkage bij de pomp", locatie=self.ruimte)["werkbon"])
		self.assertEqual((bon.onder_contract, bon.uurtarief, bon.voorrijkosten), (0, 80, 45))
		service.begin(bon.name)
		uit = service.rond_af(bon.name, bevindingen="Pakking vervangen.", uren=2, materiaal=[{"omschrijving": "Pakkingset", "aantal": 2, "prijs": 7.5}, {"omschrijving": "", "aantal": 1}])
		self.assertEqual(uit["totaal"], 2 * 80 + 45 + 15)
		factuur = frappe.get_doc("Sales Invoice", service.factuur(bon.name))
		self.assertEqual((factuur.docstatus, factuur.customer, flt(factuur.net_total), len(factuur.items)), (0, self.klant, 220, 3))
		self.assertEqual(frappe.db.get_value("Werkbon", bon.name, ["status", "verkoopfactuur"]), ("Gefactureerd", factuur.name))
		with self.assertRaises(frappe.ValidationError):
			service.factuur(bon.name)

	# --- de werkbon ---

	def test_planning_en_status(self):
		monteur = frappe.db.get_value("Employee", {"status": "Active"}, "name")
		bon = self._bon()
		self.assertEqual(bon.status, "Open")
		if monteur:
			bon.update({"monteur": monteur, "gepland_op": add_days(today(), 1)})
			bon.save()
			self.assertEqual(bon.status, "Gepland")
			bon.gepland_op = None
			bon.save()
			self.assertEqual(bon.status, "Open")
		with self.assertRaises(frappe.ValidationError):
			self._bon(uitslag="Goedgekeurd")

	def test_afronden_met_handtekening_en_uren_uit_de_tijd(self):
		bon = self._bon()
		with self.assertRaises(frappe.ValidationError):
			service.rond_af(bon.name, bevindingen=" ")
		service.begin(bon.name)
		self.assertEqual(frappe.db.get_value("Werkbon", bon.name, "status"), "Onderweg")
		uit = service.rond_af(bon.name, bevindingen="Thermostaat afgesteld.", ondertekenaar="Mevrouw de Wit", handtekening="data:image/png;base64,AAAA", opgelost=1)
		bon.reload()
		self.assertEqual((bon.status, bon.uren, bon.ondertekenaar, bon.opgelost), ("Uitgevoerd", 0.25, "Mevrouw de Wit", 1))
		self.assertTrue(bon.akkoord_op)
		self.assertEqual(uit["totaal"], 0.25 * 80 + 45)
		# Wat geen plaatje is, wordt geen handtekening; en een uitgevoerde bon is klaar.
		ander = self._bon()
		service.rond_af(ander.name, bevindingen="Gedaan.", handtekening="<script>")
		self.assertFalse(frappe.db.get_value("Werkbon", ander.name, "handtekening"))
		with self.assertRaises(frappe.ValidationError):
			service.rond_af(bon.name, bevindingen="Nog eens")
		with self.assertRaises(frappe.ValidationError):
			bon.delete()

	def test_de_monteur_ziet_zijn_eigen_bonnen(self):
		def monteur(naam):
			gebruiker = frappe.get_doc({"doctype": "User", "email": f"{naam}-{frappe.generate_hash(length=5)}@voorbeeld.test", "first_name": naam, "send_welcome_email": 0, "roles": [{"role": "Employee"}]}).insert().name
			gender = frappe.get_all("Gender", pluck="name", limit=1) or [frappe.get_doc({"doctype": "Gender", "gender": "Onbekend"}).insert().name]
			mw = frappe.get_doc({"doctype": "Employee", "first_name": naam, "gender": gender[0], "date_of_birth": "1990-01-01", "date_of_joining": "2025-01-01", "company": self.bedrijf, "status": "Active", "user_id": gebruiker}).insert().name
			return gebruiker, mw

		(jan, jan_mw), (piet, _piet_mw) = monteur("Jan"), monteur("Piet")
		van_jan, vrij = self._bon(monteur=jan_mw, gepland_op=add_days(today(), 1)), self._bon(melding="Nog van niemand")
		frappe.set_user(piet)
		namen = [b["name"] for b in service.mijn()]
		self.assertIn(vrij.name, namen)
		self.assertNotIn(van_jan.name, namen)
		with self.assertRaises(frappe.PermissionError):
			service.begin(van_jan.name)
		# Een bon zonder monteur is van wie eraan begint.
		kaart = service.begin(vrij.name)
		self.assertEqual((kaart["status"], kaart["monteur_naam"]), ("Onderweg", "Piet"))
		frappe.set_user(jan)
		self.assertEqual([b["name"] for b in service.mijn() if b["name"] in (van_jan.name, vrij.name)], [van_jan.name])
