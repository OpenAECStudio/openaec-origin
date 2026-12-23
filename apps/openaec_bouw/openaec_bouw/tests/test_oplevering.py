"""Oplevering: de stappen, ondertekenen legt vast, de onderhoudstermijn, de woning op Opgeleverd, de volgende stap met
de open punten, het proces-verbaal en de lijst nog te doen."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, getdate, today

from openaec_bouw import bedrijfsinstellingen, inhoudingen, kopers, nogtedoen, oplevering

# Een punt van één pixel: genoeg voor een handtekening in een test.
KRABBEL = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="


class TestOplevering(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		kopers.na_migratie()
		inhoudingen.na_migratie()
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		bedrijfsinstellingen.voor(self.bedrijf)
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf, "onderhoudstermijn_maanden", 0)
		self.project = self._project()
		self.type = frappe.get_doc({"doctype": "Woningtype", "typenaam": "A", "project": self.project, "basisprijs": 350000}).insert().name
		self.koper = frappe.get_doc({"doctype": "Customer", "customer_name": "Proefkoper " + frappe.generate_hash(length=5)}).insert().name
		self.bn = frappe.get_doc({"doctype": "Bouwnummer", "nummer": "7", "project": self.project, "woningtype": self.type, "koper": self.koper, "adres": "Proeflaan 7"}).insert()
		self.onderaannemer = frappe.get_doc({"doctype": "Supplier", "supplier_name": "Proefschilder " + frappe.generate_hash(length=5), "supplier_group": frappe.get_all("Supplier Group", pluck="name", limit=1)[0]}).insert().name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _project(self, **velden):
		return frappe.get_doc({"doctype": "Project", "project_name": "Proefwijk " + frappe.generate_hash(length=5), "company": self.bedrijf, **velden}).insert().name

	def _opname(self, stap="Oplevering", **velden):
		basis = {"doctype": "Oplevering", "project": self.project, "bouwnummer": self.bn.name, "stap": stap, "datum": today()}
		return frappe.get_doc({**basis, **velden}).insert()

	def _teken(self, doc, **velden):
		doc.update({"ondertekenaar_klant": "De koper", "handtekening_klant": KRABBEL, "ondertekenaar_bedrijf": "De uitvoerder", "handtekening_bedrijf": KRABBEL, "status": "Getekend", **velden})
		doc.save()
		return doc

	def _punten(self):
		return [
			{"omschrijving": "Kras in de voordeur", "ruimte": "Hal", "soort": "Gebrek", "onderaannemer": self.onderaannemer},
			{"omschrijving": "Plint ontbreekt", "ruimte": "Slaapkamer 2", "soort": "Nog uit te voeren"},
			{"omschrijving": "De koper wil de sleutel van de berging later", "soort": "Opmerking"},
		]

	def test_woning_vult_de_opname(self):
		doc = self._opname("Voorschouw", punten=self._punten(), meterstanden=[{"meter": "Water", "stand": 3}, {"meter": "Elektra normaal", "stand": 120, "meternummer": "E-001"}])
		self.assertEqual((doc.klant, doc.adres, doc.bedrijf, doc.titel), (self.koper, "Proeflaan 7", self.bedrijf, "Voorschouw bouwnummer 7"))
		self.assertTrue(doc.klant_naam.startswith("Proefkoper"))
		# Een opmerking is geen open punt; de eenheid volgt de meter.
		self.assertEqual(doc.open_punten, 2)
		self.assertEqual([m.eenheid for m in doc.meterstanden], ["m³", "kWh"])
		# Een voorschouw heeft geen uitkomst en geen onderhoudstermijn.
		self.assertEqual((doc.uitkomst, doc.onderhoudstermijn_tot), (None, None))
		# Een bouwnummer van een ander project past niet.
		self.assertRaises(frappe.ValidationError, self._opname, project=self._project())
		self.assertRaises(frappe.ValidationError, self._opname, meterstanden=[{"meter": "Gas", "stand": -1}])
		self.assertRaises(frappe.ValidationError, frappe.get_doc({"doctype": "Oplevering", "stap": "Oplevering", "datum": today()}).insert)

	def test_tekenen_vraagt_handtekeningen_en_een_uitkomst(self):
		doc = self._opname(punten=self._punten())
		doc.status = "Getekend"
		self.assertRaises(frappe.ValidationError, doc.save)
		doc.reload()
		# Wel getekend, geen uitkomst.
		self.assertRaises(frappe.ValidationError, self._teken, doc)
		doc.reload()
		# Aanvaard kan niet met open punten.
		self.assertRaises(frappe.ValidationError, self._teken, doc, uitkomst="Aanvaard")
		doc.reload()
		# Een opname in de toekomst is niet te tekenen.
		self.assertRaises(frappe.ValidationError, self._teken, doc, uitkomst="Aanvaard met punten", datum=add_days(today(), 3))
		doc.reload()
		doc = self._teken(doc, uitkomst="Aanvaard met punten")
		self.assertEqual(doc.status, "Getekend")
		self.assertTrue(doc.getekend_op)
		# Een vooroplevering tekent alleen het bedrijf.
		voor = self._opname("Vooroplevering")
		voor.update({"ondertekenaar_bedrijf": "De uitvoerder", "handtekening_bedrijf": KRABBEL, "status": "Getekend"})
		voor.save()
		self.assertEqual(voor.status, "Getekend")

	def test_oplevering_start_de_onderhoudstermijn(self):
		datum = add_days(today(), -10)
		doc = self._teken(self._opname(datum=datum, punten=self._punten()), uitkomst="Aanvaard met punten")
		tot = add_days(add_months(getdate(datum), 6), -1)
		self.assertEqual((doc.onderhoudstermijn_maanden, getdate(doc.onderhoudstermijn_tot)), (6, tot))
		self.bn.reload()
		self.assertEqual((self.bn.status, getdate(self.bn.opgeleverd_op), getdate(self.bn.onderhoudstermijn_tot)), ("Opgeleverd", getdate(datum), tot))
		self.assertEqual(oplevering.opgeleverd(self.project, self.bn.name).name, doc.name)
		# Dezelfde woning wordt niet twee keer opgeleverd.
		self.assertRaises(frappe.ValidationError, self._teken, self._opname(), uitkomst="Aanvaard")

	def test_termijn_van_het_bedrijf_en_van_de_opname(self):
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf, "onderhoudstermijn_maanden", 3)
		self.assertEqual(self._opname(uitkomst="Aanvaard").onderhoudstermijn_maanden, 3)
		doc = self._opname(uitkomst="Aanvaard", onderhoudstermijn_maanden=12)
		self.assertEqual(getdate(doc.onderhoudstermijn_tot), add_days(add_months(getdate(today()), 12), -1))
		# Niet aanvaard: geen termijn, en de woning is niet opgeleverd.
		geweigerd = self._teken(self._opname(punten=self._punten()), uitkomst="Niet aanvaard")
		self.assertIsNone(geweigerd.onderhoudstermijn_tot)
		self.bn.reload()
		self.assertEqual((self.bn.status, self.bn.opgeleverd_op), ("Verkocht", None))

	def test_oplevering_van_het_project(self):
		project = self._project(customer=self.koper)
		datum = add_days(today(), -3)
		doc = self._teken(frappe.get_doc({"doctype": "Oplevering", "project": project, "stap": "Oplevering", "datum": datum}).insert(), uitkomst="Aanvaard")
		self.assertEqual((doc.klant, doc.titel.startswith("Oplevering Proefwijk")), (self.koper, True))
		self.assertEqual(getdate(frappe.db.get_value("Project", project, "xyz_inhouding_vrijval")), getdate(doc.onderhoudstermijn_tot))
		# De opleverdatum op het project is een veld uit de laag van Z; het staat er niet op elke omgeving.
		if frappe.db.has_column("Project", "xyz_opleverdatum"):
			self.assertEqual(getdate(frappe.db.get_value("Project", project, "xyz_opleverdatum")), getdate(datum))
		# Een datum van vrijval die er al stond, blijft staan.
		ander = self._project(xyz_inhouding_vrijval=add_days(today(), 400))
		self._teken(frappe.get_doc({"doctype": "Oplevering", "project": ander, "stap": "Oplevering", "datum": datum, "klant_naam": "Een opdrachtgever"}).insert(), uitkomst="Aanvaard")
		self.assertEqual(getdate(frappe.db.get_value("Project", ander, "xyz_inhouding_vrijval")), getdate(add_days(today(), 400)))

	def test_getekend_ligt_vast_behalve_het_herstel(self):
		doc = self._teken(self._opname(punten=self._punten(), sleutels=[{"omschrijving": "Voordeur", "aantal": 3}]), uitkomst="Aanvaard met punten")
		for wijziging in ({"opmerking": "Achteraf erbij"}, {"datum": add_days(today(), -1)}, {"status": "Opgenomen"}, {"handtekening_klant": None}):
			doc.reload()
			doc.update(wijziging)
			self.assertRaises(frappe.ValidationError, doc.save)
		doc.reload()
		doc.punten[0].omschrijving = "Iets anders"
		self.assertRaises(frappe.ValidationError, doc.save)
		doc.reload()
		doc.append("punten", {"omschrijving": "Achteraf een punt", "soort": "Gebrek"})
		self.assertRaises(frappe.ValidationError, doc.save)
		doc.reload()
		doc.sleutels[0].aantal = 2
		self.assertRaises(frappe.ValidationError, doc.save)
		# Het herstel van een punt wel.
		doc.reload()
		doc.punten[0].status = "Hersteld"
		doc.save()
		self.assertEqual((doc.open_punten, getdate(doc.punten[0].hersteld_op)), (1, getdate(today())))
		self.assertRaises(frappe.ValidationError, doc.delete)

	def test_volgende_stap_neemt_open_punten_mee(self):
		schouw = self._opname("Voorschouw", punten=self._punten())
		self.assertRaises(frappe.ValidationError, oplevering.volgende_stap, schouw.name)
		self._teken(schouw)
		schouw.punten[1].status = "Hersteld"
		schouw.save()
		voor = frappe.get_doc("Oplevering", oplevering.volgende_stap(schouw.name))
		self.assertEqual((voor.stap, voor.status, voor.bouwnummer), ("Vooroplevering", "Gepland", self.bn.name))
		self.assertEqual([(p.omschrijving, p.onderaannemer) for p in voor.punten], [("Kras in de voordeur", self.onderaannemer)])
		voor.update({"ondertekenaar_bedrijf": "De uitvoerder", "handtekening_bedrijf": KRABBEL, "status": "Getekend"})
		voor.save()
		eind = frappe.get_doc("Oplevering", oplevering.volgende_stap(voor.name))
		self.assertEqual(eind.stap, "Oplevering")
		# Na een oplevering die niet is aanvaard, volgt een nieuwe oplevering; na een aanvaarde niets meer.
		self._teken(eind, uitkomst="Niet aanvaard")
		tweede = frappe.get_doc("Oplevering", oplevering.volgende_stap(eind.name))
		self.assertEqual((tweede.stap, len(tweede.punten)), ("Oplevering", 1))
		self._teken(tweede, uitkomst="Aanvaard met punten")
		self.assertRaises(frappe.ValidationError, oplevering.volgende_stap, tweede.name)

	def test_overzicht_per_woning_en_onderaannemer(self):
		ander = frappe.get_doc({"doctype": "Bouwnummer", "nummer": "8", "project": self.project, "woningtype": self.type}).insert()
		self._teken(self._opname(punten=self._punten(), datum=add_days(today(), -2)), uitkomst="Aanvaard met punten")
		self._opname("Voorschouw", bouwnummer=ander.name, punten=[{"omschrijving": "Tegel los", "soort": "Gebrek"}])
		uit = oplevering.overzicht(self.project)
		per = {w["nummer"]: w for w in uit["woningen"]}
		self.assertEqual((uit["opgeleverd"], uit["open_punten"]), (1, 3))
		self.assertEqual((per["7"]["open_punten"], per["7"]["stappen"]["Oplevering"]["status"], per["7"]["status"]), (2, "Getekend", "Opgeleverd"))
		self.assertEqual((per["8"]["open_punten"], list(per["8"]["stappen"])), (1, ["Voorschouw"]))
		self.assertEqual({r["onderaannemer"]: r["open"] for r in uit["per_onderaannemer"]}, {self.onderaannemer: 1, None: 2})

	def test_proces_verbaal_volgt_uit_de_opname(self):
		doc = self._opname(punten=self._punten(), meterstanden=[{"meter": "Water", "stand": 12, "meternummer": "W-4411"}], sleutels=[{"omschrijving": "Voordeur", "aantal": 3, "nummer": "S-77"}], aanwezig="De koper en de uitvoerder")
		concept = oplevering.proces_verbaal(doc.name)
		self.assertIn("concept, niet getekend", concept)
		self.assertNotIn("<img", concept)
		self._teken(doc, uitkomst="Aanvaard met punten", herstel_voor=add_days(today(), 14))
		html = oplevering.proces_verbaal(doc.name)
		for tekst in ("Proces-verbaal van oplevering", "Proeflaan 7", "Kras in de voordeur", "W-4411", "S-77", "Aanvaard met punten", "De onderhoudstermijn van 6 maanden", doc.name):
			self.assertIn(tekst, html)
		self.assertNotIn("concept, niet getekend", html)
		self.assertEqual(html.count("<img"), 2)
		self.assertIn("Verslag van de voorschouw", oplevering.proces_verbaal(self._opname("Voorschouw").name))

	def test_open_punten_in_nog_te_doen(self):
		doc = self._teken(self._opname(punten=self._punten()), uitkomst="Aanvaard met punten", herstel_voor=add_days(today(), 3))
		ver = frappe.get_doc({"doctype": "Bouwnummer", "nummer": "9", "project": self.project, "woningtype": self.type, "koper": self.koper}).insert()
		self._teken(self._opname(bouwnummer=ver.name, punten=self._punten()), uitkomst="Aanvaard met punten", herstel_voor=add_days(today(), 30))
		groep = next(g for g in nogtedoen.lijst()["groepen"] if g["sleutel"] == "opleveringen")
		eigen = [p for p in groep["punten"] if p["route"] == f"/desk/oplevering/{doc.name}"]
		self.assertEqual((len(eigen), eigen[0]["dringend"]), (1, "deze-week"))
		self.assertEqual(len([p for p in groep["punten"] if "bouwnummer 9" in p["titel"]]), 0)
		# Alles hersteld: van de lijst af.
		for punt in doc.punten:
			punt.status = "Hersteld"
		doc.save()
		groepen = [g for g in nogtedoen.lijst()["groepen"] if g["sleutel"] == "opleveringen"]
		self.assertFalse([p for g in groepen for p in g["punten"] if p["route"] == f"/desk/oplevering/{doc.name}"])
