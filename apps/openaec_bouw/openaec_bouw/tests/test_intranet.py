"""Intranet: een medewerker ziet het intranet van zijn eigen bedrijf, nieuws volgt bedrijf, groep en data, en van een
collega staat er niets persoonlijks."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from openaec_bouw import bedrijfsinstellingen, intranet, portaal

MEDEWERKER = "intranet-medewerker@voorbeeld.test"
ANDER = "intranet-ander@voorbeeld.test"
HR = "intranet-hr@voorbeeld.test"
KLANT = "intranet-klant@voorbeeld.test"


class TestIntranet(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		intranet.na_migratie()
		self.a = self._bedrijf("Intranettest A BV", "ITA")
		self.b = self._bedrijf("Intranettest B BV", "ITB")
		self._gebruiker(MEDEWERKER, ["Employee"])
		self._gebruiker(ANDER, ["Employee"])
		self._gebruiker(HR, ["HR Manager"])
		self._gebruiker(KLANT, [], "Website User")
		self.m = self._medewerker("Anna", "Bakker", self.a, MEDEWERKER, geboren=add_days(today(), 3 - 365 * 30 - 8), mobiel="06 12345678")
		self._medewerker("Bram", "Visser", self.b, ANDER)
		self._medewerker("Carla", "Smit", self.a, None, in_dienst=add_days(today(), -10))
		self._medewerker("Dirk", "Oud", self.a, None, status="Left")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _bedrijf(self, naam, afkorting):
		if not frappe.db.exists("Company", naam):
			frappe.get_doc({"doctype": "Company", "company_name": naam, "abbr": afkorting, "default_currency": "EUR", "country": "Netherlands"}).insert()
		return naam

	def _gebruiker(self, email, rollen, soort="System User"):
		if not frappe.db.exists("User", email):
			frappe.get_doc(
				{"doctype": "User", "email": email, "first_name": email.split("@")[0], "user_type": soort, "send_welcome_email": 0, "roles": [{"role": r} for r in rollen]}
			).insert(ignore_permissions=True)

	def _medewerker(self, voornaam, achternaam, bedrijf, gebruiker, geboren=None, in_dienst=None, status="Active", mobiel=None):
		doc = frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": voornaam,
				"last_name": achternaam,
				"company": bedrijf,
				"user_id": gebruiker,
				"gender": "Other",
				"date_of_birth": geboren or "1985-06-15",
				"date_of_joining": in_dienst or "2020-01-01",
				"status": status,
				"relieving_date": today() if status == "Left" else None,
				"cell_number": mobiel,
				"personal_email": f"{voornaam.lower()}@thuis.test",
				"create_user_permission": 0,
			}
		).insert(ignore_permissions=True)
		return doc.name

	def _bericht(self, titel, bedrijf, **extra):
		return (
			frappe.get_doc({"doctype": "Intranetbericht", "titel": titel, "bedrijf": bedrijf, "gepubliceerd": 1, "datum": today(), "tekst": "<p>Tekst</p>", **extra})
			.insert(ignore_permissions=True)
			.name
		)

	def test_medewerker_ziet_alleen_eigen_bedrijf(self):
		frappe.set_user(MEDEWERKER)
		t = intranet.toegang()
		self.assertEqual((t.bedrijf, t.bedrijven), (self.a, [self.a]))
		with self.assertRaises(frappe.PermissionError):
			intranet.toegang(self.b)

	def test_klant_en_gast_komen_er_niet_in(self):
		for gebruiker in (KLANT, "Guest"):
			frappe.set_user(gebruiker)
			with self.assertRaises(frappe.PermissionError):
				intranet.toegang()

	def test_hr_en_rol_zien_elk_intranet(self):
		frappe.set_user(HR)
		self.assertLessEqual({self.a, self.b}, set(intranet.toegang().bedrijven))
		self.assertEqual(intranet.toegang(self.b).bedrijf, self.b)
		frappe.set_user("Administrator")
		frappe.get_doc("User", ANDER).add_roles(intranet.ROL_ALLE)
		frappe.set_user(ANDER)
		t = intranet.toegang()
		# Het eigen bedrijf staat voorop, de rest mag ook.
		self.assertEqual(t.bedrijf, self.b)
		self.assertIn(self.a, t.bedrijven)

	def test_nieuws_volgt_bedrijf_groep_en_data(self):
		eigen = self._bericht("Eigen", self.a)
		vast = self._bericht("Vastgezet", self.a, vastgepind=1, datum=add_days(today(), -30))
		groep = self._bericht("Van de groep", self.b, voor_groep=1)
		ander = self._bericht("Alleen B", self.b)
		concept = self._bericht("Concept", self.a, gepubliceerd=0)
		straks = self._bericht("Straks", self.a, datum=add_days(today(), 2))
		voorbij = self._bericht("Voorbij", self.a, datum=add_days(today(), -10), tot=add_days(today(), -1))
		frappe.set_user(MEDEWERKER)
		namen = [n.name for n in intranet.nieuws(self.a)]
		self.assertEqual(namen[0], vast)
		self.assertEqual(set(namen), {eigen, vast, groep})
		self.assertTrue(next(n for n in intranet.nieuws(self.a) if n.name == groep).van_groep)
		self.assertEqual(intranet.bericht(groep, self.a).titel, "Van de groep")
		for naam in (ander, concept, straks, voorbij, "bestaat-niet"):
			with self.assertRaises(frappe.PermissionError):
				intranet.bericht(naam, self.a)

	def test_bericht_wordt_schoongemaakt(self):
		naam = self._bericht("Met script", self.a, tekst='<p>Hallo</p><script>alert(1)</script><a href="javascript:alert(1)">x</a>')
		tekst = intranet.bericht(naam, self.a).tekst
		self.assertIn("Hallo", tekst)
		self.assertNotIn("<script", tekst)
		self.assertNotIn("javascript:", tekst)

	def test_collegas_zonder_persoonlijke_gegevens(self):
		frappe.set_user(MEDEWERKER)
		mensen = {m.naam: m for m in intranet.collegas(self.a)}
		self.assertEqual(set(mensen), {"Anna Bakker", "Carla Smit"})  # uit dienst en het andere bedrijf niet
		anna = mensen["Anna Bakker"]
		self.assertEqual(anna.telefoon, "06 12345678")
		self.assertEqual(anna.letters, "AB")
		self.assertTrue(mensen["Carla Smit"].nieuw)
		self.assertFalse(anna.nieuw)
		# Geen geboortedatum, geen privémail, geen medewerkernummer: alleen wat op een smoelenbord staat.
		for m in mensen.values():
			self.assertLessEqual(set(m), {"naam", "functie", "afdeling", "mail", "telefoon", "foto", "letters", "nieuw", "jarig_over", "jarig_op"})
			self.assertNotIn("thuis.test", frappe.as_json(m))

	def test_verjaardag(self):
		vandaag = getdate("2027-02-27")
		self.assertEqual(intranet._verjaardag_over("1990-02-27", vandaag), 0)
		self.assertEqual(intranet._verjaardag_over("1990-03-01", vandaag), 2)
		self.assertEqual(intranet._verjaardag_over("1992-02-29", vandaag), 1)  # geen schrikkeljaar: op de 28e
		self.assertEqual(intranet._verjaardag_over("1990-02-26", vandaag), 364)
		self.assertIsNone(intranet._verjaardag_over(None, vandaag))

	def test_huisstijl_en_snelkoppelingen(self):
		doc = bedrijfsinstellingen.voor(self.a)
		doc.huisstijl_kleur = "#c2410c"
		doc.huisstijl_logo = "/private/files/logo.png"
		doc.append("intranet_koppelingen", {"titel": "Handboek", "adres": "/wiki/handboek"})
		doc.append("intranet_koppelingen", {"titel": "Leverancier", "adres": "https://voorbeeld.test/bestellen"})
		doc.append("intranet_koppelingen", {"titel": "Fout", "adres": "javascript:alert(1)"})
		doc.append("intranet_koppelingen", {"titel": "Ook fout", "adres": "//elders.test"})
		doc.save(ignore_permissions=True)
		stijl = intranet.huisstijl(self.a)
		self.assertEqual(stijl.kleur, "#c2410c")
		self.assertIsNone(stijl.logo)  # een afgeschermd bestand komt niet op de pagina
		frappe.db.set_value("Bedrijfsinstellingen", self.a, "huisstijl_kleur", "red; background: url(x)")
		self.assertIsNone(intranet.huisstijl(self.a).kleur)
		frappe.set_user(MEDEWERKER)
		eigen = [(s.titel, s.adres) for s in intranet.snelkoppelingen(self.a) if s.get("eigen")]
		self.assertEqual(eigen, [("Handboek", "/wiki/handboek"), ("Leverancier", "https://voorbeeld.test/bestellen")])

	def test_gegevens_voor_de_pagina(self):
		self._bericht("Eigen", self.a)
		frappe.set_user(MEDEWERKER)
		d = intranet.gegevens(intranet.toegang())
		self.assertEqual(d.bedrijf, self.a)
		self.assertTrue(d.eigen_bedrijf)
		self.assertEqual(len(d.nieuws), 1)
		self.assertEqual([m.naam for m in d.jarig], ["Anna Bakker"])
		self.assertEqual([m.naam for m in d.nieuw], ["Carla Smit"])
		self.assertIsNotNone(d.voor_jou)
		self.assertFalse(d.mag_schrijven)
		# HR kijkt bij een ander bedrijf: geen eigen saldo, wel schrijven.
		frappe.set_user(HR)
		d = intranet.gegevens(intranet.toegang(self.a))
		self.assertIsNone(d.voor_jou)
		self.assertTrue(d.mag_schrijven)

	def test_portaal_krijgt_de_huisstijl(self):
		frappe.db.set_value("Bedrijfsinstellingen", bedrijfsinstellingen.voor(self.a).name, "huisstijl_kleur", "#0f766e")
		project = frappe.get_doc({"doctype": "Project", "project_name": f"Intranettest {frappe.generate_hash(length=6)}", "company": self.a}).insert().name
		d = portaal.gegevens(portaal.toegang(project))
		self.assertEqual((d.bedrijf.company_name, d.bedrijf.kleur), (self.a, "#0f766e"))
