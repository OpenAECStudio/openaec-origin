"""De doctypes van het scherm van Y in het model: naam, rechten, het berichtenarchief en het overzetten van een site
met de oude namen."""

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import scherm_y
from openaec_bouw.patches import y_naar_het_model

ANNA = "anna.scherm@voorbeeld.test"
BRAM = "bram.scherm@voorbeeld.test"
PIETER = "pieter.scherm@voorbeeld.test"
BEHEER = "beheer.scherm@voorbeeld.test"


def _gebruiker(email: str, rollen: tuple) -> None:
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": email.split(".")[0].title(), "send_welcome_email": 0, "roles": [{"role": r} for r in rollen]}
		).insert(ignore_permissions=True)


def rechten(doctype: str, rol: str, permlevel: int = 0) -> list:
	return [rij for rij in frappe.get_meta(doctype).permissions if rij.role == rol and rij.permlevel == permlevel]


class TestDoctypes(IntegrationTestCase):
	def test_alle_doctypes_in_het_model_zonder_voorvoegsel(self):
		for oud, nieuw in scherm_y.NAMEN.items():
			with self.subTest(doctype=nieuw):
				self.assertFalse(nieuw.startswith("Y "))
				self.assertEqual(frappe.db.get_value("DocType", nieuw, ["module", "custom"]), ("OpenAEC Bouw", 0))
				if oud != nieuw:
					self.assertFalse(frappe.db.exists("DocType", oud))

	def test_kindtabellen_en_koppelingen_wijzen_naar_de_nieuwe_namen(self):
		self.assertEqual(frappe.get_meta("Brainstorm Idee").get_field("punten").options, "Brainstorm Punt")
		self.assertEqual(frappe.get_meta("Flexplekboeking").get_field("werkplek").options, "Flexplek")
		self.assertEqual(frappe.get_meta("Onkosten").get_field("soort").options, "Onkostensoort")

	def test_instellingen_zijn_alleen_leesbaar_voor_medewerkers(self):
		# De rijen in Instelling bepalen onder meer welke extensies er draaien; schrijven is voor de beheerder.
		(rij,) = rechten("Instelling", "Projects User")
		self.assertEqual((rij.read, rij.write, rij.create, rij.delete), (1, 0, 0, 0))
		(beheer,) = rechten("Instelling", "System Manager")
		self.assertEqual((beheer.read, beheer.write, beheer.create, beheer.delete), (1, 1, 1, 1))

	def test_medewerker_ziet_alleen_eigen_declaraties(self):
		for doctype in ("Kilometerregistratie", "Onkosten"):
			with self.subTest(doctype=doctype):
				(rij,) = rechten(doctype, "Employee")
				self.assertEqual((rij.if_owner, rij.read, rij.write, rij.create, rij.delete), (1, 1, 1, 1, 1))
				# De goedkeurvelden staan op permlevel 1: lezen mag, schrijven niet.
				(stempel,) = rechten(doctype, "Employee", permlevel=1)
				self.assertEqual((stempel.read, stempel.write), (1, 0))
				self.assertEqual(frappe.get_meta(doctype).get_field("goedgekeurd_door").permlevel, 1)

	def test_naamgeving_blijft_zoals_in_y(self):
		# Bestaande nummers (YKM-2026-00012) blijven geldig; nieuwe volgen dezelfde reeks.
		self.assertEqual(frappe.get_meta("Vergaderverslag").autoname, "format:VV-{YYYY}-{#####}")
		self.assertEqual(frappe.get_meta("Kilometerregistratie").autoname, "format:YKM-{YYYY}-{#####}")
		self.assertEqual(frappe.get_meta("Onkosten").autoname, "format:YON-{YYYY}-{#####}")
		self.assertEqual(frappe.get_meta("Instelling").autoname, "field:setting_key")

	def test_mailserverinstelling_is_enkelvoudig_en_voor_de_beheerder(self):
		meta = frappe.get_meta("Agenda Koppeling")
		self.assertEqual(meta.issingle, 1)
		self.assertEqual(meta.get_field("service_password").fieldtype, "Password")
		self.assertEqual({rij.role for rij in meta.permissions}, {"System Manager"})

	def test_stamgegevens(self):
		scherm_y.na_migratie()
		for soort in scherm_y.ONKOSTENSOORTEN:
			self.assertTrue(frappe.db.exists("Onkostensoort", soort))
		self.assertTrue(frappe.db.get_value("Instelling", "km-tarief", "setting_value"))

	def test_aangepast_tarief_blijft(self):
		frappe.db.set_value("Instelling", "km-tarief", "setting_value", "0.31")
		scherm_y.na_migratie()
		self.assertEqual(frappe.db.get_value("Instelling", "km-tarief", "setting_value"), "0.31")
		frappe.db.set_value("Instelling", "km-tarief", "setting_value", scherm_y.KM_TARIEF)


class TestBerichtenArchief(IntegrationTestCase):
	"""`Chatbericht`: het archief van de berichten van vóór Notification Log, alleen-lezen."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		for email in (ANNA, BRAM):
			_gebruiker(email, ("Employee", "Projects User"))
		_gebruiker(PIETER, ("Projects User",))
		_gebruiker(BEHEER, ("System Manager",))

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self.naam = frappe.get_doc({"doctype": "Chatbericht", "afzender": ANNA, "ontvanger": BRAM, "bericht": "<p>Oud bericht</p>"}).insert().name
		self.addCleanup(frappe.db.delete, "Chatbericht", {"name": self.naam})

	def tearDown(self):
		frappe.set_user("Administrator")

	def zichtbaar(self, gebruiker: str) -> bool:
		frappe.set_user(gebruiker)
		return bool(frappe.get_list("Chatbericht", filters={"name": self.naam}, pluck="name"))

	def test_alleen_afzender_en_ontvanger_lezen_het(self):
		self.assertTrue(self.zichtbaar(ANNA))
		self.assertTrue(self.zichtbaar(BRAM))
		for ander in (PIETER, BEHEER):
			with self.subTest(ander=ander):
				self.assertFalse(self.zichtbaar(ander))
				self.assertFalse(frappe.has_permission("Chatbericht", "read", doc=self.naam, user=ander))

	def test_ontvanger_zet_alleen_het_gelezen_vinkje(self):
		frappe.set_user(BRAM)
		bericht = frappe.get_doc("Chatbericht", self.naam)
		bericht.gelezen = 1
		bericht.save()
		self.assertEqual(frappe.db.get_value("Chatbericht", self.naam, "gelezen"), 1)
		bericht.bericht = "<p>Anders</p>"
		self.assertRaises(frappe.ValidationError, bericht.save)
		self.assertFalse(frappe.has_permission("Chatbericht", "write", doc=self.naam, user=ANNA))

	def test_het_archief_groeit_niet(self):
		for gebruiker in (ANNA, PIETER):
			with self.subTest(gebruiker=gebruiker):
				frappe.set_user(gebruiker)
				self.assertRaises(
					frappe.PermissionError,
					frappe.get_doc({"doctype": "Chatbericht", "afzender": gebruiker, "ontvanger": BRAM, "bericht": "x"}).insert,
				)
				self.assertFalse(frappe.has_permission("Chatbericht", "delete", doc=self.naam, user=gebruiker))


class TestOverzetten(IntegrationTestCase):
	"""Een site met de oude naam: de patch hernoemt de tabel, de rijen en verwijzingen blijven."""

	OUD, NIEUW, KIND = "Y Proefsoort", "Proefsoort", "Y Proefgebruik"

	def _weg(self):
		for naam in (self.KIND, self.OUD, self.NIEUW):
			if frappe.db.exists("DocType", naam):
				frappe.delete_doc("DocType", naam, force=True)
			frappe.db.sql_ddl(f"drop table if exists `tab{naam}`")

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self._weg()
		self.addCleanup(self._weg)
		velden = lambda *v: [{"fieldname": n, "label": n, "fieldtype": t, "options": o} for n, t, o in v]
		perm = [{"role": "System Manager", "read": 1, "write": 1, "create": 1}]
		frappe.get_doc({"doctype": "DocType", "name": self.OUD, "module": "Custom", "custom": 1, "autoname": "field:soort",
			"fields": velden(("soort", "Data", None)), "permissions": perm}).insert()
		frappe.get_doc({"doctype": "DocType", "name": self.KIND, "module": "Custom", "custom": 1, "autoname": "hash",
			"fields": velden(("soort", "Link", self.OUD)), "permissions": perm}).insert()
		for soort in ("Een", "Twee"):
			frappe.get_doc({"doctype": self.OUD, "soort": soort}).insert()
		self.gebruik = frappe.get_doc({"doctype": self.KIND, "soort": "Twee"}).insert().name

	def test_oude_naam_wordt_de_nieuwe_met_dezelfde_rijen(self):
		y_naar_het_model.execute({self.OUD: self.NIEUW})
		frappe.clear_cache()
		self.assertFalse(frappe.db.exists("DocType", self.OUD))
		self.assertEqual(sorted(frappe.get_all(self.NIEUW, pluck="name")), ["Een", "Twee"])
		# Een koppelveld elders wijst voortaan naar de nieuwe naam, met dezelfde waarde.
		self.assertEqual(frappe.get_meta(self.KIND).get_field("soort").options, self.NIEUW)
		self.assertEqual(frappe.db.get_value(self.KIND, self.gebruik, "soort"), "Twee")

	def test_een_lege_nieuwe_maakt_plaats_voor_de_oude(self):
		# Na install-app: het nieuwe doctype staat er al, leeg; de oude heeft de gegevens.
		frappe.get_doc({"doctype": "DocType", "name": self.NIEUW, "module": "Custom", "custom": 1, "autoname": "field:soort",
			"fields": [{"fieldname": "soort", "label": "soort", "fieldtype": "Data"}], "permissions": [{"role": "System Manager", "read": 1}]}).insert()
		y_naar_het_model.execute({self.OUD: self.NIEUW})
		frappe.clear_cache()
		self.assertEqual(frappe.db.count(self.NIEUW), 2)

	def test_twee_keer_gegevens_stopt(self):
		frappe.get_doc({"doctype": "DocType", "name": self.NIEUW, "module": "Custom", "custom": 1, "autoname": "field:soort",
			"fields": [{"fieldname": "soort", "label": "soort", "fieldtype": "Data"}], "permissions": [{"role": "System Manager", "read": 1, "create": 1}]}).insert()
		frappe.get_doc({"doctype": self.NIEUW, "soort": "Drie"}).insert()
		self.assertRaises(frappe.ValidationError, y_naar_het_model.execute, {self.OUD: self.NIEUW})
		self.assertEqual(frappe.db.count(self.OUD), 2)
