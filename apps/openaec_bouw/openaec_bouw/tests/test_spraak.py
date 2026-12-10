"""Verslagen bij elk document, en een ingesproken gespreksverslag dat het taalmodel uitwerkt."""

import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today

from openaec_bouw import spraak, vergaderingen

TEKST = "Ik sprak vandaag met mevrouw Jansen van Bouwgroep Oost over de uitbreiding van het kantoor. We sturen volgende week een offerte."


class NepAI:
	"""Staat in voor `openaec_sso.ai`: onthoudt de vraag en geeft een vast antwoord."""

	def __init__(self, antwoord, model_mag=True):
		self.antwoord, self.model_mag, self.vragen = antwoord, model_mag, []

	def vereis_model(self, gebruiker, model):
		if not self.model_mag:
			frappe.throw("Dit model mag je niet kiezen")
		return model

	def vraag(self, berichten, tool, model=None, max_tokens=None):
		self.vragen.append({"berichten": berichten, "tool": tool, "model": model})
		if isinstance(self.antwoord, Exception):
			raise self.antwoord
		return {"bericht": {"role": "assistant", "content": self.antwoord}}


class TestSpraak(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self.lead = frappe.get_doc({"doctype": "Lead", "lead_name": "Proef " + frappe.generate_hash(length=6), "company_name": "Bouwgroep Oost"}).insert()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _met(self, antwoord, **extra):
		nep = NepAI(antwoord, **extra)
		return nep, patch.object(spraak, "_ai", return_value=nep)

	# --- koppelen ---

	def test_verslag_bij_een_lead_staat_in_de_tijdlijn(self):
		v = frappe.get_doc({"doctype": "Vergaderverslag", "title": "Kennismaking", "soort": "Gespreksverslag", "linked_doctype": "Lead", "linked_name": self.lead.name}).insert()
		self.assertFalse(v.project)
		self.assertEqual([r.name for r in vergaderingen.bij("Lead", self.lead.name)], [v.name])
		melding = frappe.get_all("Comment", filters={"reference_doctype": "Lead", "reference_name": self.lead.name, "comment_type": "Info"}, pluck="content")
		self.assertEqual(len(melding), 1)
		self.assertIn(v.name, melding[0])
		self.assertIn("Kennismaking", melding[0])

	def test_gekoppeld_aan_een_project_is_een_verslag_van_het_project(self):
		bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		project = frappe.get_doc({"doctype": "Project", "project_name": "Proef verslag " + frappe.generate_hash(length=5), "company": bedrijf}).insert().name
		v = frappe.get_doc({"doctype": "Vergaderverslag", "title": "Startgesprek", "linked_doctype": "Project", "linked_name": project}).insert()
		self.assertEqual((v.project, v.bedrijf), (project, bedrijf))
		self.assertEqual([r.name for r in vergaderingen.bij("Project", project)], [v.name])
		# Een taak van dat project: het verslag hoort dan ook bij het project.
		taak = frappe.get_doc({"doctype": "Task", "subject": "Proef", "project": project}).insert().name
		bij_taak = frappe.get_doc({"doctype": "Vergaderverslag", "title": "Over de taak", "linked_doctype": "Task", "linked_name": taak}).insert()
		self.assertEqual(bij_taak.project, project)

	def test_koppeling_moet_bestaan_en_half_is_niets(self):
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Vergaderverslag", "title": "Fout", "linked_doctype": "Lead", "linked_name": "bestaat-niet"}).insert()
		half = frappe.get_doc({"doctype": "Vergaderverslag", "title": "Half", "linked_doctype": "Lead"}).insert()
		self.assertFalse(half.linked_doctype)

	# --- inspreken ---

	def test_het_model_maakt_het_verslag(self):
		medewerker = frappe.db.get_value("Employee", {"status": "Active"}, ["name", "employee_name"], as_dict=True)
		antwoord = {
			"titel": "Uitbreiding kantoor Bouwgroep Oost",
			"datum": today(),
			"samenvatting": "Gesprek over de uitbreiding. <script>alert(1)</script>",
			"punten": [{"kop": "Uitbreiding", "tekst": "Twee verdiepingen erbij."}, {"kop": "", "tekst": ""}],
			"afspraken": ["Offerte volgende week"],
			"deelnemers": [{"naam": "Mevrouw Jansen", "organisatie": "Bouwgroep Oost"}, {"naam": "mevrouw jansen"}] + ([{"naam": medewerker.employee_name}] if medewerker else []),
			"actiepunten": [
				{"omschrijving": "Offerte sturen", "wie": "Mevrouw Jansen", "uiterlijk": "2027-01-15"},
				{"omschrijving": "Tekeningen opvragen", "wie": None, "uiterlijk": "volgende week"},
				{"omschrijving": ""},
			],
		}
		nep, ai = self._met("Hier is het verslag:\n```json\n" + json.dumps(antwoord) + "\n```")
		with ai:
			uit = spraak.maak(TEKST, "Lead", self.lead.name)
		self.assertTrue(uit["uitgewerkt"])
		self.assertIsNone(uit["melding"])
		v = frappe.get_doc("Vergaderverslag", uit["naam"])
		self.assertEqual((v.title, v.soort, v.bron, v.transcriptie), ("Uitbreiding kantoor Bouwgroep Oost", "Gespreksverslag", "Transcriptie", TEKST))
		self.assertEqual((v.linked_doctype, v.linked_name), ("Lead", self.lead.name))
		# De opmaak is van deze module; wat het model stuurt, is tekst.
		self.assertIn("<h4>Uitbreiding</h4><p>Twee verdiepingen erbij.</p>", v.notes)
		self.assertIn("<li>Offerte volgende week</li>", v.notes)
		self.assertNotIn("<script>", v.notes)
		self.assertEqual([d.naam for d in v.deelnemers][0], "Mevrouw Jansen")
		self.assertEqual(len(v.deelnemers), 2 if medewerker else 1)
		self.assertEqual([(a.omschrijving, a.soort, a.partij, str(a.uiterlijk or "")) for a in v.actiepunten][0], ("Offerte sturen", "Extern", "Mevrouw Jansen", "2027-01-15"))
		self.assertEqual(len(v.actiepunten), 2)
		self.assertIsNone(v.actiepunten[1].uiterlijk)
		# De ingesproken tekst gaat als gegevens mee, niet in de opdracht, en bij voorkeur naar het gekozen model.
		vraag = nep.vragen[0]
		self.assertEqual((vraag["model"], vraag["tool"]), (spraak.MODEL, spraak.TOOL))
		self.assertNotIn(TEKST, vraag["berichten"][0]["content"])
		self.assertIn(f"<ingesproken>\n{TEKST}\n</ingesproken>", vraag["berichten"][1]["content"])
		self.assertIn("Bouwgroep Oost", vraag["berichten"][1]["content"])

	def test_zonder_model_of_zonder_antwoord_is_de_tekst_het_verslag(self):
		with patch.object(spraak, "_ai", return_value=None):
			uit = spraak.maak(TEKST)
		self.assertFalse(uit["uitgewerkt"])
		self.assertIn("geen taalmodel", uit["melding"])
		v = frappe.get_doc("Vergaderverslag", uit["naam"])
		self.assertIn("mevrouw Jansen", v.notes)
		self.assertFalse(v.linked_doctype)
		for antwoord in ("Dat kan ik niet.", RuntimeError("dienst onbereikbaar")):
			nep, ai = self._met(antwoord, model_mag=False)
			with ai:
				uit = spraak.maak(TEKST, "Lead", self.lead.name)
			self.assertFalse(uit["uitgewerkt"])
			self.assertIn("geen bruikbaar antwoord", uit["melding"])
			# Mag de gebruiker het model niet kiezen, dan gaat de vraag naar het model van zijn beleid.
			self.assertIsNone(nep.vragen[0]["model"])
			self.assertEqual(frappe.db.get_value("Vergaderverslag", uit["naam"], "title"), "Gesprek over Bouwgroep Oost")

	def test_grenzen_en_rechten(self):
		with self.assertRaises(frappe.ValidationError):
			spraak.maak("te kort")
		with self.assertRaises(frappe.ValidationError):
			spraak.maak("x" * (spraak.MAX_TEKENS + 1))
		with self.assertRaises(frappe.ValidationError):
			spraak.maak(TEKST, "Lead", None)
		with self.assertRaises(frappe.ValidationError):
			spraak.maak(TEKST, "Bestaat Niet", "x")

	def test_json_uit_het_antwoord(self):
		self.assertEqual(spraak._json_uit('{"titel": "a"}'), {"titel": "a"})
		self.assertEqual(spraak._json_uit('Zeker! {"titel": "a"} Succes.'), {"titel": "a"})
		self.assertIsNone(spraak._json_uit("geen json"))
		self.assertIsNone(spraak._json_uit("[1, 2]"))
		self.assertIsNone(spraak._json_uit(None))

	def test_boot_zegt_wat_koppelbaar_is(self):
		boot = frappe._dict()
		spraak.boot(boot)
		self.assertIn("Lead", boot.xyz_verslag["koppelbaar"])
		self.assertIn("Project", boot.xyz_verslag["koppelbaar"])
		self.assertEqual(boot.xyz_verslag["soort"], "Gespreksverslag")
