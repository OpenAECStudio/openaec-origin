"""Meetpunten: waarden insturen met de sleutel, de stand, het alarm bij een overgang, stilvallen en opruimen."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_to_date, now_datetime

from openaec_bouw import meetpunten


class TestMeetpunten(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self.mp = frappe.get_doc(
			{"doctype": "Meetpunt", "naam": "Proef cv-druk", "grootheid": "Druk", "eenheid": "bar", "bewaak_onder": 1, "ondergrens": 1.0, "bewaak_boven": 1, "bovengrens": 2.5, "stil_na_uren": 6, "verantwoordelijke": "Administrator", "bewaar_dagen": 30}
		).insert()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _meldingen(self):
		return frappe.db.count("Notification Log", {"document_type": "Meetpunt", "document_name": self.mp.name})

	def test_sleutel_en_grenzen(self):
		self.assertEqual(len(self.mp.sleutel), 32)
		self.mp.ondergrens = 3
		self.assertRaises(frappe.ValidationError, self.mp.save)

	def test_waarde_insturen_als_gast(self):
		frappe.set_user("Guest")
		self.assertEqual(meetpunten.meet(self.mp.sleutel, "1.8")["bewaard"], 1)
		self.assertRaises(frappe.PermissionError, meetpunten.meet, "x" * 32, 1.8)
		frappe.set_user("Administrator")
		self.mp.reload()
		self.assertEqual((self.mp.status, self.mp.laatste_waarde), ("In orde", 1.8))

	def test_alarm_een_keer_bij_de_overgang(self):
		meetpunten.verwerk(self.mp, [(None, 1.8)])
		self.mp.reload()
		meetpunten.verwerk(self.mp, [(None, 0.6)])
		self.mp.reload()
		self.assertEqual((self.mp.status, self._meldingen()), ("Te laag", 1))
		meetpunten.verwerk(self.mp, [(None, 0.5)])
		self.mp.reload()
		self.assertEqual(self._meldingen(), 1)
		meetpunten.verwerk(self.mp, [(None, 1.9)])
		self.mp.reload()
		meetpunten.verwerk(self.mp, [(None, 3.1)])
		self.mp.reload()
		self.assertEqual((self.mp.status, self._meldingen()), ("Te hoog", 2))

	def test_reeks_en_rommel(self):
		nu = now_datetime()
		waarden = [[str(add_to_date(nu, minutes=-15 * n)), 1.5 + n / 100] for n in range(40)] + [["geen tijd", 2], [str(nu), "geen getal"], [str(add_days(nu, 3)), 2], "rommel"]
		self.assertEqual(meetpunten.meet_reeks(self.mp.sleutel, frappe.as_json(waarden))["bewaard"], 40)
		self.mp.reload()
		# De stand is die van de nieuwste waarde, niet van de laatste in de lijst.
		self.assertEqual(self.mp.laatste_waarde, 1.5)
		uit = meetpunten.reeks(self.mp.name, 1)
		self.assertEqual((uit["aantal"], uit["min"], uit["max"]), (40, 1.5, 1.89))
		self.assertLessEqual(len(uit["punten"]), meetpunten.PUNTEN)
		self.assertRaises(frappe.ValidationError, meetpunten.meet_reeks, self.mp.sleutel, [[None, 1]] * (meetpunten.MAX_REEKS + 1))

	def test_nageleverde_waarde_verandert_de_stand_niet(self):
		meetpunten.verwerk(self.mp, [(None, 1.8)])
		self.mp.reload()
		meetpunten.verwerk(self.mp, [(add_days(now_datetime(), -1), 9.9)])
		self.mp.reload()
		self.assertEqual((self.mp.status, self.mp.laatste_waarde), ("In orde", 1.8))

	def test_stil_en_opruimen(self):
		meetpunten.verwerk(self.mp, [(add_days(now_datetime(), -40), 1.7), (add_to_date(now_datetime(), hours=-7), 1.8)])
		meetpunten.dagelijks()
		self.mp.reload()
		self.assertEqual(self.mp.status, "Stil")
		self.assertEqual(frappe.db.count("Meetwaarde", {"meetpunt": self.mp.name}), 1)
		# Een nieuwe waarde maakt het meetpunt weer wakker.
		meetpunten.verwerk(self.mp, [(None, 1.8)])
		self.mp.reload()
		self.assertEqual(self.mp.status, "In orde")

	def test_niet_actief_neemt_niets_aan(self):
		self.mp.db_set("actief", 0)
		self.assertRaises(frappe.PermissionError, meetpunten.meet, self.mp.sleutel, 1.8)
