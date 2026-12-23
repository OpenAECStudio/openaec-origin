"""Garantie en nazorg: de termijnen vanaf de oplevering, melden in het portaal en met de meldlink (alleen aanmaken,
begrensd), doorzetten naar de onderaannemer, oplossen en de lijst nog te doen."""

import base64
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, getdate, today

from openaec_bouw import kopers, nazorg, nogtedoen, woning
from openaec_bouw.tests.test_oplevering import KRABBEL


class TestNazorg(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		kopers.na_migratie()
		woning.na_migratie()
		nazorg.na_migratie()
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		self.project = frappe.get_doc({"doctype": "Project", "project_name": "Proefhof " + frappe.generate_hash(length=5), "company": self.bedrijf}).insert().name
		self.type = frappe.get_doc({"doctype": "Woningtype", "typenaam": "B", "project": self.project, "basisprijs": 300000}).insert().name
		self.klant, self.koper = self._koper("a")
		self.bn = frappe.get_doc({"doctype": "Bouwnummer", "nummer": "12", "project": self.project, "woningtype": self.type, "koper": self.klant, "adres": "Proefhof 12"}).insert().name
		self.onderaannemer = frappe.get_doc({"doctype": "Supplier", "supplier_name": "Proefloodgieter " + frappe.generate_hash(length=5), "supplier_group": frappe.get_all("Supplier Group", pluck="name", limit=1)[0]}).insert().name
		self.opgeleverd = add_days(today(), -100)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _koper(self, letter):
		"""Een klant met een portaalgebruiker die toegang heeft tot het project."""
		adres = f"koper-{letter}-{frappe.generate_hash(length=6)}@noorderkade.example".lower()
		klant = frappe.get_doc({"doctype": "Customer", "customer_name": f"Proefkoper {letter} {frappe.generate_hash(length=5)}"}).insert().name
		frappe.get_doc({"doctype": "User", "email": adres, "first_name": f"Koper {letter}", "user_type": "Website User", "send_welcome_email": 0}).insert()
		frappe.get_doc({"doctype": "Portaaltoegang", "project": self.project, "klant": klant, "rol": "Koper", "email": adres, "actief": 1}).insert()
		return klant, adres

	def _lever_op(self):
		"""Via een getekende oplevering: daar komen de datums van de woning vandaan."""
		doc = frappe.get_doc({"doctype": "Oplevering", "project": self.project, "bouwnummer": self.bn, "stap": "Oplevering", "datum": self.opgeleverd, "uitkomst": "Aanvaard", "status": "Getekend",
			"ondertekenaar_klant": "De koper", "handtekening_klant": KRABBEL, "ondertekenaar_bedrijf": "De uitvoerder", "handtekening_bedrijf": KRABBEL}).insert()
		return doc

	def _termijn(self, onderdeel, maanden, **velden):
		return frappe.get_doc({"doctype": "Garantietermijn", "project": self.project, "onderdeel": onderdeel, "maanden": maanden, **velden}).insert()

	def _meldingen(self):
		return frappe.get_all("Issue", filters={"xyz_bouwnummer": self.bn}, fields=["name", "subject", "description", "project", "customer", "issue_type", "raised_by", "xyz_ruimte", "xyz_termijn", "xyz_bron", "xyz_melder", "xyz_melder_telefoon"], order_by="creation asc")

	def test_velden_en_soort(self):
		for veld in nazorg.VELDEN["Issue"]:
			self.assertTrue(frappe.get_meta("Issue").has_field(veld["fieldname"]), veld["fieldname"])
		self.assertTrue(frappe.db.exists("Issue Type", nazorg.SOORT))

	def test_termijnen_tellen_vanaf_de_oplevering(self):
		self._termijn("Schilderwerk", 2, garantiegever="Onderaannemer", onderaannemer=self.onderaannemer)
		self._termijn("Dakbedekking", 120, garantiegever="Fabrikant")
		self.assertRaises(frappe.ValidationError, self._termijn, "Niets", 0)
		# Voor de oplevering loopt er niets.
		self.assertEqual(nazorg.termijnen(self.bn), [])
		self.assertEqual(nazorg.valt_onder(self.bn), "Nog niet opgeleverd")
		self._lever_op()
		per = {t["onderdeel"]: t for t in nazorg.termijnen(self.bn)}
		self.assertEqual(set(per), {"Onderhoudstermijn", "Schilderwerk", "Dakbedekking"})
		start = getdate(self.opgeleverd)
		self.assertEqual(per["Onderhoudstermijn"]["tot"], add_days(add_months(start, 6), -1))
		self.assertEqual((per["Schilderwerk"]["tot"], per["Schilderwerk"]["lopend"]), (add_days(add_months(start, 2), -1), False))
		self.assertEqual((per["Dakbedekking"]["tot"], per["Dakbedekking"]["lopend"]), (add_days(add_months(start, 120), -1), True))
		self.assertGreater(per["Dakbedekking"]["dagen"], 3000)
		# Waar een melding onder valt, volgt de dag.
		self.assertEqual(nazorg.valt_onder(self.bn), "Onderhoudstermijn")
		self.assertEqual(nazorg.valt_onder(self.bn, add_months(start, 8)), "Garantietermijn")
		self.assertEqual(nazorg.valt_onder(self.bn, add_months(start, 121)), "Buiten de termijnen")

	def test_meldlink_bewaart_alleen_de_hash(self):
		uit = nazorg.maak_meldlink(self.bn)
		sleutel = uit["url"].rsplit("/", 1)[-1]
		self.assertGreaterEqual(len(sleutel), 40)
		self.assertIn("<svg", uit["qr"])
		bewaard = frappe.db.get_value("Bouwnummer", self.bn, "nazorg_sleutel_hash")
		self.assertNotIn(sleutel, bewaard)
		self.assertEqual(nazorg.woning_bij_sleutel(sleutel).name, self.bn)
		for fout in (None, "", "kort", sleutel[:-1] + "x", bewaard):
			self.assertIsNone(nazorg.woning_bij_sleutel(fout))
		# Een nieuwe link maakt de oude ongeldig; intrekken ook.
		nieuw = nazorg.maak_meldlink(self.bn)["url"].rsplit("/", 1)[-1]
		self.assertIsNone(nazorg.woning_bij_sleutel(sleutel))
		nazorg.trek_meldlink_in(self.bn)
		self.assertIsNone(nazorg.woning_bij_sleutel(nieuw))
		# Een koper maakt geen link.
		frappe.set_user(self.koper)
		self.assertRaises(frappe.PermissionError, nazorg.maak_meldlink, self.bn)

	def test_melden_met_de_link_maakt_alleen_aan(self):
		self._lever_op()
		sleutel = nazorg.maak_meldlink(self.bn)["url"].rsplit("/", 1)[-1]
		frappe.set_user("Guest")
		uit = nazorg.meld(sleutel, "De kraan in de keuken lekt.\n<script>alert(1)</script>", naam="Een bewoner", telefoon="06 00000000", ruimte="Keuken")
		# Het antwoord zegt niets over de woning of de melding.
		self.assertEqual(uit, {"ontvangen": True})
		self.assertRaises(frappe.PermissionError, nazorg.meld, sleutel[:-1] + "x", "De kraan lekt nog steeds.", naam="Een bewoner", telefoon="06 00000000")
		# Naam en een manier om terug te bellen of te mailen zijn nodig; een onjuist adres wordt geweigerd.
		self.assertRaises(frappe.ValidationError, nazorg.meld, sleutel, "De kraan lekt nog steeds.", naam="Een bewoner")
		self.assertRaises(frappe.ValidationError, nazorg.meld, sleutel, "De kraan lekt nog steeds.", telefoon="06 00000000")
		self.assertRaises(frappe.ValidationError, nazorg.meld, sleutel, "De kraan lekt nog steeds.", naam="Een bewoner", email="geen adres")
		self.assertRaises(frappe.ValidationError, nazorg.meld, sleutel, "x", naam="Een bewoner", telefoon="06 00000000")
		frappe.set_user("Administrator")
		(m,) = self._meldingen()
		self.assertEqual((m.project, m.customer, m.issue_type, m.xyz_ruimte, m.xyz_termijn, m.xyz_bron, m.xyz_melder, m.xyz_melder_telefoon),
			(self.project, self.klant, nazorg.SOORT, "Keuken", "Onderhoudstermijn", "Meldlink", "Een bewoner", "06 00000000"))
		# Zonder e-mailadres vult ERPNext de gebruiker in: de gast.
		self.assertEqual(m.raised_by, "Guest")
		self.assertNotIn("<script>", m.description)
		self.assertIn("&lt;script&gt;", m.description)

	def test_melden_met_de_link_is_begrensd(self):
		sleutel = nazorg.maak_meldlink(self.bn)["url"].rsplit("/", 1)[-1]
		frappe.set_user("Guest")
		for n in range(nazorg.MAX_PER_DAG):
			nazorg.meld(sleutel, f"Melding nummer {n} van vandaag", naam="Een bewoner", email="bewoner@noorderkade.example")
		self.assertRaises(frappe.ValidationError, nazorg.meld, sleutel, "Nog een melding van vandaag", naam="Een bewoner", telefoon="06 00000000")
		frappe.set_user("Administrator")
		self.assertEqual(len(self._meldingen()), nazorg.MAX_PER_DAG)
		self.assertEqual({m.raised_by for m in self._meldingen()}, {"bewoner@noorderkade.example"})
		# Voor de oplevering valt een melding nergens onder.
		self.assertEqual({m.xyz_termijn for m in self._meldingen()}, {"Nog niet opgeleverd"})

	def test_foto_bij_de_melding(self):
		sleutel = nazorg.maak_meldlink(self.bn)["url"].rsplit("/", 1)[-1]
		frappe.set_user("Guest")
		kwargs = {"naam": "Een bewoner", "telefoon": "06 00000000"}
		self.assertRaises(frappe.ValidationError, nazorg.meld, sleutel, "Scheur in de wand van de gang", bestandsnaam="foto.exe", inhoud=KRABBEL, **kwargs)
		self.assertRaises(frappe.ValidationError, nazorg.meld, sleutel, "Scheur in de wand van de gang", bestandsnaam="foto.png", inhoud="data:image/png;base64,###", **kwargs)
		te_groot = "data:image/png;base64," + base64.b64encode(b"0" * (nazorg.MAX_BESTAND + 1)).decode()
		self.assertRaises(frappe.ValidationError, nazorg.meld, sleutel, "Scheur in de wand van de gang", bestandsnaam="foto.png", inhoud=te_groot, **kwargs)
		nazorg.meld(sleutel, "Scheur in de wand van de gang", bestandsnaam="foto.png", inhoud=KRABBEL, **kwargs)
		frappe.set_user("Administrator")
		(m,) = self._meldingen()
		bestand = frappe.get_all("File", filters={"attached_to_doctype": "Issue", "attached_to_name": m.name}, fields=["is_private", "file_name"])
		self.assertEqual((len(bestand), bestand[0].is_private), (1, 1))

	def test_koper_meldt_in_het_portaal(self):
		_klant, ander = self._koper("b")
		frappe.set_user(self.koper)
		# Voor de oplevering staat er in het portaal niets van de nazorg.
		self.assertIsNone(woning.scherm(self.bn).nazorg)
		frappe.set_user("Administrator")
		self._lever_op()
		self._termijn("Dakbedekking", 120)
		frappe.set_user(ander)
		self.assertRaises(frappe.PermissionError, nazorg.portaal_meld, self.bn, "De deur van de berging klemt.")
		frappe.set_user(self.koper)
		self.assertTrue(nazorg.portaal_meld(self.bn, "De deur van de berging klemt.", "Berging")["gemeld"])
		uit = woning.scherm(self.bn).nazorg
		self.assertEqual([(m["onderwerp"], m["stand"], m["ruimte"]) for m in uit["meldingen"]], [("De deur van de berging klemt.", "Nieuw", "Berging")])
		self.assertEqual([t["onderdeel"] for t in uit["termijnen"]], ["Onderhoudstermijn", "Dakbedekking"])
		# De koper ziet de onderaannemer en de interne velden niet.
		self.assertEqual(set(uit["meldingen"][0]), {"onderwerp", "datum", "stand", "ruimte"})
		frappe.set_user("Administrator")
		(m,) = self._meldingen()
		self.assertEqual((m.xyz_bron, m.raised_by, m.customer), ("Portaal", self.koper, self.klant))

	def test_doorzetten_en_oplossen(self):
		self._lever_op()
		melding = nazorg.meld_bij_woning(self.bn, "De radiator op zolder wordt niet warm.", ruimte="Zolder", melder="Een bewoner", telefoon="06 00000000")
		self.assertEqual(nazorg.woning(self.bn)["meldingen"][0]["stand"], "Nieuw")
		self.assertRaises(frappe.ValidationError, nazorg.zet_door, melding, self.onderaannemer, add_days(today(), -1))
		uit = nazorg.zet_door(melding, self.onderaannemer, add_days(today(), 10))
		self.assertEqual((uit["stand"], uit["gestuurd"]), ("Doorgezet", False))
		doc = frappe.get_doc("Issue", melding)
		self.assertEqual((doc.xyz_onderaannemer, getdate(doc.xyz_doorgezet_op), getdate(doc.xyz_herstel_voor)), (self.onderaannemer, getdate(today()), getdate(add_days(today(), 10))))
		# Over de datum is te laat.
		frappe.db.set_value("Issue", melding, "xyz_herstel_voor", add_days(today(), -2))
		stand = nazorg.woning(self.bn)
		self.assertEqual((stand["open"], stand["te_laat"], stand["meldingen"][0]["onderaannemer_naam"].startswith("Proefloodgieter")), (1, 1, True))
		self.assertRaises(frappe.ValidationError, nazorg.los_op, melding, " ")
		self.assertEqual(nazorg.los_op(melding, "Radiator ontlucht en de kraan vervangen.")["stand"], "Opgelost")
		doc.reload()
		self.assertEqual(doc.status, "Resolved")
		self.assertIn("Radiator ontlucht", doc.resolution_details)
		stand = nazorg.woning(self.bn)
		self.assertEqual((stand["open"], stand["te_laat"]), (0, 0))
		self.assertRaises(frappe.ValidationError, nazorg.zet_door, melding, self.onderaannemer)
		# Een koper komt niet bij het overzicht van het bedrijf.
		frappe.set_user(self.koper)
		self.assertRaises(frappe.PermissionError, nazorg.woning, self.bn)
		self.assertRaises(frappe.PermissionError, nazorg.zet_door, melding, self.onderaannemer)

	def test_doorzetten_met_een_bericht(self):
		frappe.db.set_value("Supplier", self.onderaannemer, "email_id", "werkvoorbereiding@noorderkade.example")
		melding = nazorg.meld_bij_woning(self.bn, "De dakgoot lekt bij de voordeur.", melder="Een bewoner met een naam", telefoon="06 00000000")
		with patch.object(frappe, "sendmail") as verstuur:
			self.assertTrue(nazorg.zet_door(melding, self.onderaannemer, add_days(today(), 7), stuur=1)["gestuurd"])
		self.assertEqual(verstuur.call_args.kwargs["recipients"], ["werkvoorbereiding@noorderkade.example"])
		bericht = verstuur.call_args.kwargs["subject"] + verstuur.call_args.kwargs["message"]
		self.assertIn("De dakgoot lekt bij de voordeur.", bericht)
		# Wie de bewoner is, gaat niet mee naar de onderaannemer.
		self.assertNotIn("Een bewoner met een naam", bericht)
		self.assertNotIn("06 00000000", bericht)
		# Zonder adres bij de onderaannemer, of zonder uitgaande mail op de omgeving, wordt er niets gestuurd.
		with patch.object(frappe, "sendmail", side_effect=frappe.OutgoingEmailError):
			self.assertFalse(nazorg.zet_door(melding, self.onderaannemer, add_days(today(), 7), stuur=1)["gestuurd"])
		frappe.db.set_value("Supplier", self.onderaannemer, "email_id", None)
		with patch.object(frappe, "sendmail") as verstuur:
			self.assertFalse(nazorg.zet_door(melding, self.onderaannemer, add_days(today(), 7), stuur=1)["gestuurd"])
		verstuur.assert_not_called()

	def test_open_meldingen_in_nog_te_doen(self):
		nieuw = nazorg.meld_bij_woning(self.bn, "De ventilatie maakt lawaai.")
		door = nazorg.meld_bij_woning(self.bn, "De voordeur sluit niet goed.")
		nazorg.zet_door(door, self.onderaannemer, add_days(today(), 2))
		klaar = nazorg.meld_bij_woning(self.bn, "Het stopcontact in de hal werkt niet.")
		nazorg.los_op(klaar, "Draad vastgezet.")
		groep = next(g for g in nogtedoen.lijst()["groepen"] if g["sleutel"] == "nazorg")
		eigen = {p["route"]: p for p in groep["punten"] if p["route"].rsplit("/", 1)[-1] in (nieuw, door, klaar)}
		self.assertEqual(set(eigen), {f"/desk/issue/{nieuw}", f"/desk/issue/{door}"})
		self.assertEqual(eigen[f"/desk/issue/{door}"]["dringend"], "deze-week")
		# Een nieuwe melding heeft nog geen datum: er is niets afgesproken.
		self.assertEqual((eigen[f"/desk/issue/{nieuw}"]["datum"], eigen[f"/desk/issue/{nieuw}"]["dringend"]), (None, ""))
		# Een kopersbegeleider ziet de meldingen van zijn eigen woningen, een ander niets.
		frappe.db.set_value("Bouwnummer", self.bn, "kopersbegeleider", self.koper)
		self.assertEqual(len(nazorg.open_voor(self.koper, {"Kopersbegeleider"})), 2)
		self.assertEqual(nazorg.open_voor("iemand-anders@noorderkade.example", {"Kopersbegeleider"}), [])

	def test_overzicht_zonder_rechten_op_issues(self):
		"""Wie de woningen mag zien (de kopersbegeleider), werkt in het rapport Nazorgmeldingen; de Issues van ERPNext
		blijven dicht."""
		from frappe.desk.query_report import run

		begeleider = f"begeleider-{frappe.generate_hash(length=6)}@noorderkade.example"
		frappe.get_doc({"doctype": "User", "email": begeleider, "first_name": "Begeleider", "send_welcome_email": 0, "roles": [{"role": kopers.ROL}]}).insert(ignore_permissions=True)
		nieuw = nazorg.meld_bij_woning(self.bn, "De ventilatie maakt lawaai.", ruimte="Badkamer", melder="Een bewoner")
		door = nazorg.meld_bij_woning(self.bn, "De voordeur sluit niet goed.")
		nazorg.zet_door(door, self.onderaannemer, add_days(today(), 2))
		frappe.db.set_value("Issue", door, "xyz_herstel_voor", add_days(today(), -2))
		klaar = nazorg.meld_bij_woning(self.bn, "Het stopcontact in de hal werkt niet.")
		nazorg.los_op(klaar, "Draad vastgezet.")
		frappe.db.set_value("Bouwnummer", self.bn, "kopersbegeleider", begeleider)
		frappe.set_user(begeleider)
		self.assertFalse(frappe.has_permission("Issue", "read"))
		self.assertFalse(nazorg.mag_issue())

		def namen(**filters):
			return {r.name for r in nazorg.overzicht({"bouwnummer": self.bn, **filters})}

		self.assertEqual(namen(), {nieuw, door})
		self.assertEqual(namen(stand="Opgelost"), {klaar})
		self.assertEqual(namen(stand="Alle", mijn=1), {nieuw, door, klaar})
		self.assertEqual(namen(stand="Doorgezet", project=self.project), {door})
		rij = next(r for r in nazorg.overzicht({"bouwnummer": self.bn}) if r.name == door)
		self.assertEqual((rij.stand, rij.te_laat, rij.project, rij.onderaannemer_naam.startswith("Proefloodgieter")), ("Doorgezet", 1, self.project, True))
		# Het rapport zelf draait voor hem, met de vertaalde stand.
		uit = run("Nazorgmeldingen", filters={"bouwnummer": self.bn, "stand": "Nieuw"})
		self.assertEqual([(r["name"], r["stand"], r["ruimte"]) for r in uit["result"]], [(nieuw, "Nieuw", "Badkamer")])
		# De melding lezen, doorzetten en oplossen gaat zonder de Issue te openen.
		m = nazorg.melding(nieuw)
		self.assertEqual((m["subject"], m["melder"], m["stand"], m["mag_issue"]), ("De ventilatie maakt lawaai.", "Een bewoner", "Nieuw", False))
		self.assertEqual(nazorg.zet_door(nieuw, self.onderaannemer, add_days(today(), 5))["stand"], "Doorgezet")
		self.assertEqual(nazorg.los_op(nieuw, "Ventilator vervangen.")["stand"], "Opgelost")
		self.assertFalse(nazorg.woning(self.bn)["mag_issue"])
		# In Nog te doen opent de melding in het rapport bij de woning.
		groep = next(g for g in nogtedoen.lijst(begeleider)["groepen"] if g["sleutel"] == "nazorg")
		self.assertEqual({p["route"] for p in groep["punten"]}, {f"/desk/query-report/Nazorgmeldingen?bouwnummer={self.bn}&stand=Alle"})
		# Wie niets met de woningen doet, ziet niets; de koper ook niet.
		frappe.set_user(self.koper)
		self.assertRaises(frappe.PermissionError, nazorg.overzicht, {})
		self.assertRaises(frappe.PermissionError, nazorg.melding, door)
		# Wie de Issues wel mag openen, houdt die route.
		frappe.set_user("Administrator")
		self.assertEqual(nazorg.route(door, self.bn), f"/desk/issue/{door}")
