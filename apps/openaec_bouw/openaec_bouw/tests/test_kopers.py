"""Kopersbegeleiding: opties kiezen, een eigen wens, de prijs, het akkoord van meerdere partijen en wat definitief is."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import kopers


class TestKopers(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		kopers.na_migratie()
		frappe.db.delete("Goedkeuringsregel")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		self.project = frappe.get_doc({"doctype": "Project", "project_name": "Proefwijk " + frappe.generate_hash(length=5), "company": self.bedrijf}).insert().name
		self.type = frappe.get_doc({"doctype": "Woningtype", "typenaam": "C", "project": self.project, "basisprijs": 400000}).insert().name
		self.koper = frappe.get_doc({"doctype": "Customer", "customer_name": "Proefkoper " + frappe.generate_hash(length=5)}).insert().name
		self.bn = frappe.get_doc({"doctype": "Bouwnummer", "nummer": "102", "project": self.project, "woningtype": self.type, "koper": self.koper}).insert()
		self.uitbouw = self._optie("Uitbouw 2,40 m", 28500, categorie="Uitbouw")
		self.keuken_a = self._optie("Keuken basis", 0, keuzegroep="Keuken")
		self.keuken_b = self._optie("Keuken luxe", 9800, keuzegroep="Keuken")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _optie(self, titel, prijs, **velden):
		return frappe.get_doc({"doctype": "Kopersoptie", "titel": titel, "woningtype": self.type, "prijs": prijs, **velden}).insert().name

	def _regel(self, soort, partijen, **velden):
		return frappe.get_doc({"doctype": "Goedkeuringsregel", "titel": f"Regel {soort}", "soort": soort, "partijen": [{"partij": p, "verplicht": 1} if isinstance(p, str) else p for p in partijen], **velden}).insert().name

	def _stand(self):
		self.bn.reload()
		return (self.bn.opties_bedrag, self.bn.wensen_bedrag, self.bn.totaal, self.bn.in_behandeling, self.bn.open_wijzigingen)

	def test_bouwnummer_volgt_het_type(self):
		self.assertEqual((self.bn.koopsom, self.bn.totaal, self.bn.status), (400000, 400000, "Verkocht"))
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Bouwnummer", "nummer": "102", "project": self.project, "woningtype": self.type}).insert()
		ander = frappe.get_doc({"doctype": "Project", "project_name": "Andere wijk " + frappe.generate_hash(length=5), "company": self.bedrijf}).insert().name
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Bouwnummer", "nummer": "1", "project": ander, "woningtype": self.type}).insert()

	def test_optie_zonder_regel_is_meteen_definitief(self):
		uit = kopers.kies_optie(self.bn.name, self.uitbouw)
		self.assertEqual((uit["gekozen"], uit["status"]), (True, "Goedgekeurd"))
		self.assertEqual(self._stand(), (28500, 0, 428500, 0, 0))
		lijst = {o.name: o for o in kopers.opties(self.bn.name)}
		self.assertEqual((lijst[self.uitbouw].status, lijst[self.keuken_a].status), ("Goedgekeurd", None))
		# Nog een keer kiezen maakt niets dubbel.
		self.assertEqual(kopers.kies_optie(self.bn.name, self.uitbouw)["wijziging"], uit["wijziging"])
		self.assertEqual(frappe.db.count("Wijziging", {"bouwnummer": self.bn.name}), 1)

	def test_keuzegroep_en_sluitingsdatum(self):
		kopers.kies_optie(self.bn.name, self.keuken_b)
		with self.assertRaises(frappe.ValidationError):
			kopers.kies_optie(self.bn.name, self.keuken_a)
		# Wie de verkoop beheert, haalt een definitieve keuze weg; daarna kan de andere.
		kopers.kies_optie(self.bn.name, self.keuken_b, aan=0)
		self.assertEqual(self._stand()[0], 0)
		self.assertTrue(kopers.kies_optie(self.bn.name, self.keuken_a)["gekozen"])
		gesloten = self._optie("Dakkapel", 12000, sluitingsdatum=add_days(today(), -1))
		begeleider = frappe.get_doc({"doctype": "User", "email": f"begeleider-{frappe.generate_hash(length=5)}@voorbeeld.test", "first_name": "Begeleider", "send_welcome_email": 0, "roles": [{"role": kopers.ROL}]}).insert().name
		frappe.set_user(begeleider)
		with self.assertRaises(frappe.ValidationError):
			kopers.kies_optie(self.bn.name, gesloten)
		frappe.set_user("Administrator")
		self.assertTrue(kopers.kies_optie(self.bn.name, gesloten)["gekozen"])
		# Een optie van een ander type hoort hier niet.
		ander_type = frappe.get_doc({"doctype": "Woningtype", "typenaam": "D", "project": self.project}).insert().name
		vreemd = frappe.get_doc({"doctype": "Kopersoptie", "titel": "Erker", "woningtype": ander_type, "prijs": 1}).insert().name
		with self.assertRaises(frappe.ValidationError):
			kopers.kies_optie(self.bn.name, vreemd)

	def test_wens_met_prijs_en_akkoord_van_twee_partijen(self):
		self._regel("Koperswens", ["Koper", "Projectleider", {"partij": "Architect", "verplicht": 0}], prijs_nodig=1)
		uit = kopers.wens(self.bn.name, "Wandcontactdoos woonkamer verplaatsen", element_globalid="2O2Fr$t4X7Zf8NOew3FLOH", element_naam="Wandcontactdoos", dx=600)
		w = frappe.get_doc("Wijziging", uit["wijziging"])
		self.assertEqual((uit["status"], w.prijs_nodig, [g.partij for g in w.goedkeuringen]), ("Wacht op prijs", 1, ["Koper", "Projectleider", "Architect"]))
		self.assertEqual(self._stand(), (0, 0, 400000, 0, 1))
		with self.assertRaises(frappe.ValidationError):
			kopers.keur(w.name, partij="Koper")
		self.assertEqual(kopers.zet_prijs(w.name, 185), "In goedkeuring")
		self.assertEqual(self._stand(), (0, 0, 400000, 185, 1))
		# Onderweg verandert de inhoud niet meer.
		w.reload()
		w.dx = 900
		with self.assertRaises(frappe.ValidationError):
			w.save()
		self.assertEqual(kopers.keur(w.name, partij="Koper"), "In goedkeuring")
		# De prijs verandert: het akkoord begint opnieuw.
		self.assertEqual(kopers.zet_prijs(w.name, 210), "In goedkeuring")
		w.reload()
		self.assertEqual([g.status for g in w.goedkeuringen], ["Open", "Open", "Open"])
		kopers.keur(w.name, partij="Koper")
		# De architect is niet verplicht: met de projectleider erbij is het rond.
		self.assertEqual(kopers.keur(w.name, partij="Projectleider"), "Goedgekeurd")
		w.reload()
		self.assertTrue(w.definitief_op)
		self.assertIn("namens", w.goedkeuringen[0].door)
		self.assertEqual(self._stand(), (0, 210, 400210, 0, 0))
		for actie in (lambda: kopers.zet_prijs(w.name, 1), lambda: kopers.keur(w.name, partij="Architect"), w.delete):
			with self.assertRaises(frappe.ValidationError):
				actie()

	def test_afwijzen_vraagt_een_reden_en_sluit_de_wijziging(self):
		self._regel("Koperswens", ["Koper", "Projectleider"])
		w = kopers.wens(self.bn.name, "Extra dakraam", prijs=1450)["wijziging"]
		self.assertEqual(frappe.db.get_value("Wijziging", w, "status"), "In goedkeuring")
		with self.assertRaises(frappe.ValidationError):
			kopers.keur(w, akkoord=0, partij="Projectleider")
		self.assertEqual(kopers.keur(w, akkoord=0, partij="Projectleider", opmerking="Past niet in de kap"), "Afgewezen")
		self.assertEqual(self._stand(), (0, 0, 400000, 0, 0))
		with self.assertRaises(frappe.ValidationError):
			kopers.trek_in(w)

	def test_wie_bij_naam_staat_tekent_zelf(self):
		constructeur = frappe.get_doc({"doctype": "User", "email": f"constructeur-{frappe.generate_hash(length=5)}@voorbeeld.test", "first_name": "Constructeur", "send_welcome_email": 0, "roles": [{"role": "Projects User"}]}).insert().name
		self._regel("Koperswens", [{"partij": "Constructeur", "wie": constructeur, "verplicht": 1}])
		w = kopers.wens(self.bn.name, "Sparing in de vloer", prijs=900)["wijziging"]
		# Een ander kan niet namens hem tekenen, ook niet wie het project beheert.
		with self.assertRaises(frappe.PermissionError):
			kopers.keur(w, partij="Constructeur")
		self.assertTrue(frappe.db.exists("Notification Log", {"for_user": constructeur, "document_type": "Wijziging", "document_name": w}))
		frappe.set_user(constructeur)
		self.assertEqual(kopers.keur(w), "Goedgekeurd")

	def test_regel_van_het_project_gaat_voor(self):
		algemeen = self._regel("Kopersoptie", ["Koper"])
		self.assertEqual(kopers.regel_voor("Kopersoptie", self.project), algemeen)
		eigen = self._regel("Kopersoptie", ["Koper", "Projectleider"], project=self.project)
		self.assertEqual(kopers.regel_voor("Kopersoptie", self.project), eigen)
		self.assertIsNone(kopers.regel_voor("Modelwijziging", self.project))
		uit = kopers.kies_optie(self.bn.name, self.uitbouw)
		self.assertEqual(uit["status"], "In goedkeuring")
		self.assertEqual(self._stand(), (0, 0, 400000, 28500, 1))
		# Weghalen zolang het loopt mag de begeleider zelf.
		kopers.kies_optie(self.bn.name, self.uitbouw, aan=0)
		self.assertEqual((frappe.db.get_value("Wijziging", uit["wijziging"], "status"), self._stand()[3]), ("Vervallen", 0))

	def test_model_van_een_leverancier_wordt_het_model_na_goedkeuring(self):
		from openaec_bouw import vastgoed

		vastgoed.na_migratie()
		gebouw = frappe.get_doc({"doctype": "Location", "location_name": "Proefblok " + frappe.generate_hash(length=5), "is_group": 1, "xyz_soort_locatie": "Gebouw"}).insert().name
		self._regel("Modelwijziging", ["Constructeur", "Architect"])
		w = frappe.get_doc({"doctype": "Wijziging", "soort": "Modelwijziging", "titel": "Prefab wanden, versie 2", "project": self.project, "model": "/files/proef-wanden.ifc", "doel": gebouw, "linked_doctype": "Project", "linked_name": self.project}).insert()
		self.assertEqual(kopers.dien_in(w.name), "In goedkeuring")
		kopers.keur(w.name, partij="Constructeur")
		self.assertFalse(frappe.db.get_value("Location", gebouw, "xyz_model"))
		self.assertEqual(kopers.keur(w.name, partij="Architect"), "Goedgekeurd")
		self.assertEqual(frappe.db.get_value("Location", gebouw, "xyz_model"), "/files/proef-wanden.ifc")
		self.assertTrue(frappe.db.exists("Comment", {"reference_doctype": "Project", "reference_name": self.project, "comment_type": "Info", "content": ("like", "%Prefab wanden%")}))
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Wijziging", "soort": "Koperswens", "titel": "Zonder bouwnummer"}).insert()

	def test_scherm_en_overzicht(self):
		kopers.kies_optie(self.bn.name, self.uitbouw)
		kopers.wens(self.bn.name, "Buitenkraan achtergevel", dien=0)
		s = kopers.scherm(self.bn.name)
		self.assertEqual((s["bouwnummer"]["nummer"], s["woningtype"]["typenaam"], len(s["opties"]), [w.status for w in s["wijzigingen"]]), ("102", "C", 3, ["Goedgekeurd", "Concept"]))
		self.assertIsNone(s["vorm"])
		rij = next(r for r in kopers.wijk(self.project)["bouwnummers"] if r.name == self.bn.name)
		self.assertEqual((rij.type, rij.totaal, rij.open_wijzigingen), ("C", 428500, 1))

	def test_meerwerk_op_een_conceptfactuur(self):
		if not frappe.get_cached_value("Company", self.bedrijf, "default_income_account"):
			self.skipTest("Het bedrijf heeft geen opbrengstrekening")
		with self.assertRaises(frappe.ValidationError):
			kopers.factureer_meerwerk(self.bn.name)  # nog niets goedgekeurd
		uitbouw = kopers.kies_optie(self.bn.name, self.uitbouw)["wijziging"]
		keuken = kopers.kies_optie(self.bn.name, self.keuken_b)["wijziging"]
		self.assertEqual(kopers.scherm(self.bn.name)["te_factureren"], 38300)
		factuur = kopers.factureer_meerwerk(self.bn.name)
		si = frappe.get_doc("Sales Invoice", factuur)
		self.assertEqual((si.customer, si.project, si.docstatus, sorted(r.rate for r in si.items)), (self.koper, self.project, 0, [9800, 28500]))
		self.assertTrue(all(r.description.startswith("Bouwnummer 102:") for r in si.items))
		self.assertEqual({frappe.db.get_value("Wijziging", w, "factuur") for w in (uitbouw, keuken)}, {factuur})
		# Wat al op een factuur staat, komt er niet nog een keer op.
		self.assertEqual(kopers.scherm(self.bn.name)["te_factureren"], 0)
		with self.assertRaises(frappe.ValidationError):
			kopers.factureer_meerwerk(self.bn.name)
		# Vervalt meerwerk van een conceptfactuur, dan gaat die factuur weg en staat de rest weer open.
		kopers.trek_in(keuken)
		self.assertFalse(frappe.db.exists("Sales Invoice", factuur))
		self.assertIsNone(frappe.db.get_value("Wijziging", uitbouw, "factuur"))
		self.assertEqual(kopers.scherm(self.bn.name)["te_factureren"], 28500)
		# Een verwijderde factuur geeft het meerwerk ook weer vrij.
		tweede = kopers.factureer_meerwerk(self.bn.name)
		frappe.delete_doc("Sales Invoice", tweede)
		self.assertIsNone(frappe.db.get_value("Wijziging", uitbouw, "factuur"))
