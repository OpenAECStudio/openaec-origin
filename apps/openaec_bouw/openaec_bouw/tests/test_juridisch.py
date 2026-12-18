"""Juridische zaken: de volgende zitting, de zittingen in de agenda, de herinnering vooraf en de kosten uit de
inkoopfacturen."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, get_datetime, today

from openaec_bouw import juridisch


class TestJuridisch(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		juridisch.na_migratie()

	def tearDown(self):
		frappe.db.rollback()

	def _zaak(self, zittingen, **velden):
		return frappe.get_doc(
			{
				"doctype": "Juridische Zaak",
				"titel": "Proefzaak " + frappe.generate_hash(length=5),
				"bedrijf": self.bedrijf,
				"soort": "Bouwgeschil",
				"rol": "Gedaagde",
				"wederpartij_naam": "Een opdrachtgever",
				"forum": "Raad van Arbitrage voor de Bouw",
				"status": "Procedure loopt",
				"vordering": 100000,
				"zittingen": [{"datum": f"{add_days(today(), d)} 10:00:00", "soort": "Zitting arbiters", "locatie": "Utrecht", "status": s} for d, s in zittingen],
				**velden,
			}
		).insert()

	def test_volgende_zitting_en_agenda(self):
		zaak = self._zaak([(-10, "Gehouden"), (40, "Gepland"), (20, "Gepland"), (5, "Uitgesteld")])
		self.assertEqual(get_datetime(zaak.volgende_zitting), get_datetime(f"{add_days(today(), 20)} 10:00:00"))
		gepland = [z for z in zaak.zittingen if z.status == "Gepland"]
		self.assertTrue(all(z.agenda_item for z in gepland))
		self.assertFalse(any(z.agenda_item for z in zaak.zittingen if z.status != "Gepland"))
		event = frappe.get_doc("Event", gepland[0].agenda_item)
		self.assertIn(zaak.titel, event.subject)
		self.assertEqual(event.event_participants[0].reference_docname, zaak.name)
		# Een uitgestelde zitting gaat uit de agenda.
		zaak.zittingen[1].status = "Uitgesteld"
		zaak.save()
		self.assertFalse(frappe.db.exists("Event", gepland[0].agenda_item))

	def test_geschikt_laat_geplande_zittingen_vervallen(self):
		zaak = self._zaak([(30, "Gepland")])
		zaak.status = "Geschikt"
		zaak.save()
		self.assertEqual(zaak.zittingen[0].status, "Vervallen")
		self.assertFalse(zaak.volgende_zitting)

	def test_herinnering_zeven_dagen_vooraf(self):
		gebruiker = frappe.get_doc({"doctype": "User", "email": f"jurist-{frappe.generate_hash(length=6)}@example.com", "first_name": "Jurist", "send_welcome_email": 0}).insert()
		medewerker = frappe.get_doc({"doctype": "Employee", "first_name": "Jurist", "gender": "Female", "date_of_birth": "1985-01-01", "date_of_joining": "2020-01-01", "company": self.bedrijf, "user_id": gebruiker.name}).insert()
		zaak = self._zaak([(7, "Gepland")], behandelaar=medewerker.name)
		frappe.flags.in_test = True
		self.assertGreaterEqual(juridisch.dagelijks(), 1)
		self.assertTrue(frappe.db.exists("Notification Log", {"for_user": gebruiker.name, "document_name": zaak.name}))

	def test_kosten_uit_inkoopfacturen(self):
		zaak = self._zaak([])
		self.assertEqual(zaak.kosten, 0)
		self.assertTrue(frappe.get_meta("Purchase Invoice").has_field("xyz_juridische_zaak"))
