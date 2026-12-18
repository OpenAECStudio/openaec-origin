"""Functiehuis: schalen met treden, het loon in het contract uit schaal en trede, en een loonafspraak die één keer door
alle schalen van de cao gaat."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import cao_gegevens, functiehuis


class TestFunctiehuis(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"
		frappe.set_user("Administrator")
		functiehuis.na_migratie()
		cao_gegevens.laden()
		self.cao = "Bouw & Infra"
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		sleutel = frappe.generate_hash(length=5)
		self.schaal = frappe.get_doc(
			{"doctype": "Employee Grade", "__newname": f"Proefschaal {sleutel}", "xyz_cao": self.cao, "xyz_functiegroep": "E",
				"xyz_treden": [{"trede": 2, "maandloon": 3300}, {"trede": 0, "maandloon": 3000}, {"trede": 1, "maandloon": 3150}]}
		).insert()
		self.functie = frappe.get_doc(
			{"doctype": "Designation", "designation_name": f"Proeffunctie {sleutel}", "xyz_cao": self.cao, "xyz_functiegroep": "E", "xyz_salarisschaal": self.schaal.name,
				"xyz_taken": "Werk voorbereiden", "xyz_verantwoordelijkheden": "Een tijdige voorbereiding"}
		).insert()
		self.medewerker = frappe.get_doc(
			{"doctype": "Employee", "first_name": "Proef", "last_name": sleutel, "gender": frappe.get_all("Gender", pluck="name", limit=1)[0], "date_of_birth": "1990-01-01",
				"date_of_joining": add_days(today(), -800), "company": self.bedrijf, "designation": self.functie.name}
		).insert()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _contract(self, **velden):
		return frappe.get_doc(
			{"doctype": "Arbeidscontract", "medewerker": self.medewerker.name, "soort": "Onbepaalde tijd", "van": add_days(today(), -30), "uren_per_week": 32,
				"cao": self.cao, "werknemersgroep": "UTA", "functie": self.functie.name, **velden}
		).insert()

	def test_schaal_op_volgorde_met_uurloon(self):
		self.assertEqual([t.trede for t in self.schaal.xyz_treden], [0, 1, 2])
		# 3000 per maand bij 40 uur: 3000 / (40 × 13 / 3).
		self.assertEqual(self.schaal.xyz_treden[0].uurloon, 17.31)
		self.schaal.append("xyz_treden", {"trede": 3, "maandloon": 3200})
		with self.assertRaises(frappe.ValidationError):
			self.schaal.save()  # minder dan de trede ervoor

	def test_contract_haalt_het_loon_uit_schaal_en_trede(self):
		# Zonder het vinkje blijft het loon zoals het is ingevuld.
		c = self._contract(trede="1", loon_per_maand=1234)
		self.assertEqual((c.schaal, c.loon_per_maand), (self.schaal.name, 1234))  # de schaal komt van de functie
		c.loon_volgt_schaal = 1
		c.save()
		# 32 van de 40 normuren: het maandloon naar rato, het uurloon niet.
		self.assertEqual((c.contractfactor, c.loon_per_maand, c.uurloon), (0.8, 2520.0, 18.17))
		c.trede = "9"
		with self.assertRaises(frappe.ValidationError):
			c.save()

	def test_loonafspraak_een_keer_door_alle_schalen_en_contracten(self):
		c = self._contract(trede="2", loon_volgt_schaal=1)
		periode = frappe.get_doc("Cao Periode", frappe.get_all("Cao Periode", filters={"cao": self.cao, "werknemersgroep": "UTA"}, pluck="name", order_by="geldig_van desc", limit=1)[0])
		periode.append("loonafspraken", {"datum": today(), "percentage": 2, "bedrag": 10, "omschrijving": "Proef"})
		periode.save()
		regel = periode.loonafspraken[-1].name
		uit = functiehuis.pas_loonafspraak_toe(periode.name, regel)
		self.assertGreaterEqual(uit["schalen"], 1)
		self.schaal.reload()
		self.assertEqual([t.maandloon for t in self.schaal.xyz_treden], [3070.0, 3223.0, 3376.0])
		c.reload()
		self.assertEqual(c.loon_per_maand, 2700.8)
		self.assertTrue(frappe.db.get_value("Cao Loonafspraak", regel, "toegepast_op"))
		with self.assertRaises(frappe.ValidationError):
			functiehuis.pas_loonafspraak_toe(periode.name, regel)

	def test_overzicht_per_functie_en_medewerker(self):
		self._contract(trede="1", loon_volgt_schaal=1)
		rij = next(r for r in functiehuis.functies() if r["functie"] == self.functie.name)
		self.assertEqual((rij["cao"], rij["schaal"], rij["laagste"], rij["hoogste"], rij["medewerkers"]), (self.cao, self.schaal.name, 3000, 3300, 1))
		rij = next(r for r in functiehuis.medewerkers() if r["medewerker"] == self.medewerker.name)
		self.assertEqual((rij["trede"], rij["max_trede"], rij["periodiek"]), ("1", 2, True))
