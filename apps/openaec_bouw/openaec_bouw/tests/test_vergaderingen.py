"""Vergaderverslagen: volgnummer en vorig verslag, open punten overnemen, actiepunten als taken en terug."""

import unittest

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import vergaderingen

TITEL = "Testvergadering"


class TestVergaderverslag(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.bedrijf = frappe.db.get_value("Company", {}, "name")
		cls.project = frappe.db.get_value("Project", {"project_name": "Vergadertest"}, "name") or frappe.get_doc(
			{"doctype": "Project", "project_name": "Vergadertest", "company": cls.bedrijf}
		).insert().name
		cls.medewerker = frappe.db.get_value("Employee", {"user_id": ("is", "set"), "status": "Active"}, "name")
		if not cls.medewerker:
			raise unittest.SkipTest("geen medewerker met een gebruiker")

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		for naam in frappe.get_all("Vergaderverslag", filters={"title": ("like", f"{TITEL}%")}, pluck="name"):
			frappe.delete_doc("Vergaderverslag", naam, force=True)

	def _verslag(self, nr: int, datum: str, punten=(), **velden):
		return frappe.get_doc(
			{
				"doctype": "Vergaderverslag",
				"title": f"{TITEL} {nr}",
				"soort": "Bouwvergadering",
				"project": self.project,
				"meeting_date": datum,
				"actiepunten": list(punten),
				**velden,
			}
		).insert()

	def test_volgnummer_en_vorig_verslag(self):
		een = self._verslag(1, "2026-11-01")
		twee = self._verslag(2, "2026-11-22")
		self.assertEqual((een.volgnummer, een.vorige), (1, None))
		self.assertEqual((twee.volgnummer, twee.vorige), (2, een.name))
		self.assertEqual(twee.bedrijf, frappe.db.get_value("Project", self.project, "company"))

	def test_actiepunt_vraagt_een_actiehouder(self):
		self.assertRaises(frappe.ValidationError, self._verslag, 1, "2026-11-01", [{"omschrijving": "Iets", "soort": "Intern"}])
		self.assertRaises(frappe.ValidationError, self._verslag, 1, "2026-11-01", [{"omschrijving": "Iets", "soort": "Extern"}])

	def test_actiepunten_worden_taken_en_gereed_volgt_de_taak(self):
		doc = self._verslag(1, "2026-11-01", [
			{"omschrijving": "Werktekeningen sturen", "soort": "Extern", "partij": "Architectenbureau Lijn & Licht", "uiterlijk": "2026-11-15"},
			{"omschrijving": "Planning bijwerken", "soort": "Intern", "medewerker": self.medewerker, "uiterlijk": "2026-11-08"},
		])
		self.assertEqual(vergaderingen.maak_taken(doc.name), {"gemaakt": 2})
		self.assertEqual(vergaderingen.maak_taken(doc.name), {"gemaakt": 0})  # niet dubbel
		doc.reload()
		extern, intern = doc.actiepunten
		self.assertIn("Architectenbureau Lijn & Licht", frappe.db.get_value("Task", extern.taak, "subject"))
		taak = frappe.get_doc("Task", intern.taak)
		self.assertEqual(taak.project, self.project)
		self.assertIn(frappe.db.get_value("Employee", self.medewerker, "user_id"), taak.get_assigned_users())
		taak.status = "Completed"
		taak.save()
		self.assertEqual(frappe.db.get_value("Vergaderactiepunt", intern.name, "status"), "Gereed")

	def test_open_punten_schuiven_door_naar_het_volgende_verslag(self):
		een = self._verslag(1, "2026-11-01", [
			{"omschrijving": "Blijft open", "soort": "Intern", "medewerker": self.medewerker},
			{"omschrijving": "Is klaar", "soort": "Intern", "medewerker": self.medewerker, "status": "Gereed"},
		])
		vergaderingen.maak_taken(een.name)
		twee = self._verslag(2, "2026-11-22")
		self.assertEqual(vergaderingen.neem_open_punten_over(twee.name), {"overgenomen": 1})
		self.assertEqual(vergaderingen.neem_open_punten_over(twee.name), {"overgenomen": 0})
		twee.reload()
		(punt,) = twee.actiepunten
		self.assertEqual((punt.omschrijving, punt.uit_vorige), ("Blijft open", 1))
		# Dezelfde taak: klaar in het ene verslag is klaar in het andere.
		een.reload()
		self.assertEqual(punt.taak, een.actiepunten[0].taak)
		taak = frappe.get_doc("Task", punt.taak)
		taak.status = "Completed"
		taak.save()
		self.assertEqual({r.status for r in frappe.get_all("Vergaderactiepunt", filters={"taak": taak.name}, fields=["status"])}, {"Gereed"})
		# De lijst van open acties telt een overgenomen punt niet dubbel.
		self.assertEqual([a for a in vergaderingen.open_acties(self.project) if a.taak == taak.name], [])

	def test_vergadering_in_de_agenda_met_de_link(self):
		doc = self._verslag(1, "2026-11-01", begin="09:00:00", einde="10:00:00", vergaderlink="https://meet.jit.si/proef")
		self.assertTrue(doc.agenda)
		self.assertIn("meet.jit.si/proef", frappe.db.get_value("Event", doc.agenda, "description"))
		agenda = doc.agenda
		doc.delete()
		self.assertFalse(frappe.db.exists("Event", agenda))

	def test_zonder_datum_is_het_vandaag(self):
		doc = frappe.get_doc({"doctype": "Vergaderverslag", "title": f"{TITEL} zonder datum", "meeting_date": None}).insert()
		self.assertEqual(str(doc.meeting_date), frappe.utils.today())


class TestSchermY(IntegrationTestCase):
	"""Het scherm van Y schrijft JSON in de tekstvelden; het model houdt die gelijk met de tabellen."""

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		for naam in frappe.get_all("Vergaderverslag", filters={"title": ("like", f"{TITEL} Y%")}, pluck="name"):
			frappe.delete_doc("Vergaderverslag", naam, force=True)
		self.medewerker = frappe.get_doc("Employee", frappe.db.get_value("Employee", {"user_id": ("is", "set"), "status": "Active"}, "name"))

	def test_wat_y_schrijft_komt_in_de_tabellen(self):
		import json

		doc = frappe.get_doc(
			{
				"doctype": "Vergaderverslag",
				"title": f"{TITEL} Y",
				"participants": json.dumps([{"name": "Anna", "email": self.medewerker.user_id}, {"name": "Piet Architect", "email": "piet@voorbeeld.test"}]),
				"action_points": json.dumps([
					{"id": "a1", "description": "Tekening sturen", "assignedTo": "Architectenbureau", "status": "open", "dueDate": "2026-12-10"},
					{"id": "a2", "description": "Planning bijwerken", "assignedTo": self.medewerker.employee_name, "status": "done", "dueDate": ""},
				]),
				"notes": json.dumps({"agenda": "1. Opening\n2. Planning", "content": "Eerste alinea.\n\nTweede <regel>."}),
			}
		).insert()
		self.assertEqual([(d.naam, d.soort) for d in doc.deelnemers], [("Anna", "Intern"), ("Piet Architect", "Extern")])
		self.assertEqual([(a.omschrijving, a.soort, a.status) for a in doc.actiepunten], [("Tekening sturen", "Extern", "Open"), ("Planning bijwerken", "Intern", "Gereed")])
		self.assertEqual(doc.actiepunten[1].medewerker, self.medewerker.name)
		self.assertEqual(doc.agenda_tekst, "1. Opening\n2. Planning")
		self.assertEqual(doc.notes, "<p>Eerste alinea.</p><p>Tweede &lt;regel&gt;.</p>")

	def test_de_tabellen_komen_in_de_velden_van_y(self):
		import json

		doc = frappe.get_doc(
			{
				"doctype": "Vergaderverslag",
				"title": f"{TITEL} Y2",
				"deelnemers": [{"naam": "Bram", "soort": "Extern", "email": "bram@voorbeeld.test"}],
				"actiepunten": [{"omschrijving": "Monster aanvragen", "soort": "Extern", "partij": "Steenfabriek", "uiterlijk": "2026-12-12"}],
			}
		).insert()
		self.assertEqual(json.loads(doc.participants), [{"name": "Bram", "email": "bram@voorbeeld.test"}])
		(actie,) = json.loads(doc.action_points)
		self.assertEqual((actie["description"], actie["assignedTo"], actie["status"], actie["dueDate"]), ("Monster aanvragen", "Steenfabriek", "open", "2026-12-12"))
		# Y slaat dezelfde JSON terug op: de tabel en de taak blijven.
		vergaderingen.maak_taken(doc.name)
		doc.reload()
		taak = doc.actiepunten[0].taak
		doc.action_points = json.dumps([{**actie, "id": doc.actiepunten[0].name, "status": "done"}])
		doc.save()
		self.assertEqual((doc.actiepunten[0].taak, doc.actiepunten[0].status), (taak, "Gereed"))
