"""Materieel: uitgeven en terugnemen, de keuring, de sticker en wat het een project kost."""

from datetime import date

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, getdate, today

from openaec_bouw import codes, materieel, projectbewaking


class TestMaterieel(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		self.soort = frappe.get_doc({"doctype": "Materieelsoort", "soortnaam": "Proefsteiger " + frappe.generate_hash(length=5), "keuring_maanden": 12, "dagtarief": 35, "verhuurtarief": 55}).insert().name
		self.stuk = self._stuk()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _stuk(self, **velden):
		return frappe.get_doc({"doctype": "Materieel", "naam": "Rolsteiger " + frappe.generate_hash(length=4), "soort": self.soort, "bedrijf": self.bedrijf, **velden}).insert()

	def _project(self):
		return frappe.get_doc({"doctype": "Project", "project_name": "Proef materieel " + frappe.generate_hash(length=5), "company": self.bedrijf}).insert().name

	def test_werkdagen(self):
		# Maandag 2 maart 2026 tot en met vrijdag 13 maart: tien werkdagen; een weekend telt als één.
		self.assertEqual(materieel.werkdagen(date(2026, 3, 2), date(2026, 3, 13)), 10)
		self.assertEqual(materieel.werkdagen(date(2026, 3, 7), date(2026, 3, 8)), 1)
		self.assertEqual(materieel.werkdagen(date(2026, 3, 6), date(2026, 3, 9)), 2)

	def test_keuring_volgt_de_laatste(self):
		self.assertEqual((self.stuk.keuring_status, self.stuk.keuring_tot), ("Niet gekeurd", None))
		self.stuk.append("keuringen", {"datum": add_months(today(), -6), "uitslag": "Goedgekeurd"})
		self.stuk.save()
		self.assertEqual(self.stuk.keuring_status, "Geldig")
		self.assertEqual(getdate(self.stuk.keuring_tot), getdate(add_days(add_months(add_months(today(), -6), 12), -1)))
		# Een oudere regel later ingevoerd verandert de stand niet; een afkeuring van vandaag wel.
		self.stuk.append("keuringen", {"datum": add_months(today(), -30), "uitslag": "Goedgekeurd"})
		self.stuk.save()
		self.assertEqual(self.stuk.keuring_status, "Geldig")
		self.assertEqual(getdate(self.stuk.keuringen[0].datum), getdate(add_months(today(), -30)))
		self.stuk.append("keuringen", {"datum": today(), "uitslag": "Afgekeurd"})
		self.stuk.save()
		self.assertEqual((self.stuk.keuring_status, self.stuk.keuring_tot), ("Afgekeurd", None))
		# Een soort zonder keurtermijn: er is niets te keuren.
		frappe.db.set_value("Materieelsoort", self.soort, "keuring_maanden", 0)
		self.assertIsNone(self._stuk().keuring_status)

	def test_uitgeven_en_terugnemen(self):
		self.stuk.append("keuringen", {"datum": today(), "uitslag": "Goedgekeurd"})
		self.stuk.save()
		project = self._project()
		stand = materieel.geef_uit(self.stuk.name, project=project, datum=add_days(today(), -9))
		self.assertEqual((stand.status, stand.project, stand.mag_uit), ("Uitgegeven", project, False))
		with self.assertRaises(frappe.ValidationError):
			materieel.geef_uit(self.stuk.name, project=project)
		uit = frappe.get_doc("Materieeluitgifte", frappe.db.get_value("Materieel", self.stuk.name, "uitgifte"))
		self.assertEqual((uit.status, uit.dagtarief), ("Loopt", 35))
		verwacht = materieel.werkdagen(add_days(today(), -9), today())
		self.assertEqual(uit.dagen, verwacht)
		# Wat het project tot nu toe kost, en in de projectbewaking.
		self.assertEqual(materieel.kosten_project(project), verwacht * 35)
		self.assertEqual(projectbewaking.cijfers(project).werkelijk["Materieel"], verwacht * 35)
		self.assertEqual(materieel.kosten_project(project, add_days(today(), -30)), 0)
		stand = materieel.neem_terug(self.stuk.name, opmerking="Wiel kapot")
		self.assertEqual((stand.status, stand.project, stand.mag_uit), ("Beschikbaar", None, True))
		uit.reload()
		self.assertEqual((uit.status, uit.bedrag, uit.opmerking), ("Terug", verwacht * 35, "Wiel kapot"))
		with self.assertRaises(frappe.ValidationError):
			materieel.neem_terug(self.stuk.name)

	def test_niet_uit_zonder_geldige_keuring_of_als_het_weg_is(self):
		self.stuk.append("keuringen", {"datum": add_months(today(), -14), "uitslag": "Goedgekeurd"})
		self.stuk.save()
		self.assertEqual(self.stuk.keuring_status, "Verlopen")
		with self.assertRaises(frappe.ValidationError):
			materieel.geef_uit(self.stuk.name, project=self._project())
		ander = self._stuk(status="In onderhoud")
		with self.assertRaises(frappe.ValidationError):
			materieel.geef_uit(ander.name, project=self._project())
		# Nog niet gekeurd houdt niet tegen: dat is een waarschuwing op het formulier.
		nieuw = self._stuk()
		self.assertTrue(materieel.geef_uit(nieuw.name, project=self._project()).status == "Uitgegeven")
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Materieeluitgifte", "materieel": nieuw.name, "van": today()}).insert()

	def test_verhuur_aan_een_klant_wordt_een_conceptfactuur(self):
		klant = frappe.get_all("Customer", pluck="name", limit=1)
		if not klant:
			self.skipTest("Geen klant op deze site")
		materieel.geef_uit(self.stuk.name, klant=klant[0], datum=add_days(today(), -4))
		uit = frappe.db.get_value("Materieel", self.stuk.name, "uitgifte")
		self.assertEqual(frappe.db.get_value("Materieeluitgifte", uit, "dagtarief"), 55)
		with self.assertRaises(frappe.ValidationError):
			materieel.verhuurfactuur(uit)
		materieel.neem_terug(self.stuk.name)
		factuur = frappe.get_doc("Sales Invoice", materieel.verhuurfactuur(uit))
		dagen = frappe.db.get_value("Materieeluitgifte", uit, "dagen")
		self.assertEqual((factuur.docstatus, factuur.customer, factuur.net_total), (0, klant[0], dagen * 55))
		with self.assertRaises(frappe.ValidationError):
			materieel.verhuurfactuur(uit)
		# Verhuur is geen kosten van een project.
		self.assertEqual(frappe.db.get_value("Materieeluitgifte", uit, "verkoopfactuur"), factuur.name)

	def test_sticker_en_melding(self):
		self.assertEqual(codes.doel("g", self.stuk.name), f"/materieel/{self.stuk.name}")
		self.assertEqual(codes.doel("g", "bestaat-niet"), "")
		etiket = next(e for e in codes.etiketten("g", namen=[self.stuk.name]))
		self.assertEqual((etiket["titel"], etiket["onder"]), (self.stuk.naam, self.soort))
		self.assertIn(f"/c/g/{self.stuk.name}", etiket["tekst"])
		self.stuk.append("keuringen", {"datum": today(), "uitslag": "Goedgekeurd", "geldig_tot": add_days(today(), 7)})
		self.stuk.save()
		self.assertEqual(self.stuk.keuring_status, "Verloopt binnenkort")
		beheerders = len(materieel._beheerders())
		uitkomst = materieel.bijwerken()
		self.assertGreaterEqual(uitkomst["gemeld"], beheerders)
		# Acht dagen later is hij verlopen; de stand volgt de datum.
		materieel.bijwerken(add_days(today(), 8))
		self.assertEqual(frappe.db.get_value("Materieel", self.stuk.name, "keuring_status"), "Verlopen")
