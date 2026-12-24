"""Goedkeuringsstromen: stappen achter elkaar, de bedragstrap, afwijzen, opnieuw beginnen bij een ander bedrag, vier
ogen, de vervanger, het spoor dat niet te vervalsen is, de herinnering, Nog te doen en de andere soorten documenten."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import bedrijfsinstellingen, goedkeuring, inkoopgoedkeuring, nogtedoen
from openaec_bouw.tests import test_bank

G = goedkeuring


class TestGoedkeuring(IntegrationTestCase):
	_artikel = test_bank.TestBank._artikel

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		G.na_migratie()
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		frappe.db.delete("Goedkeuringsstroom", {"bedrijf": self.bedrijf})
		self.leider = self._gebruiker("projectleider", ["Projects Manager"])
		self.budget = self._gebruiker("budgethouder", ["Accounts Manager", "Purchase Manager", "Stock User"])
		self.directie = self._gebruiker("directie", ["Accounts Manager", "Purchase Manager", "Sales Manager"])
		self.inkoper = self._gebruiker("inkoper", ["Purchase User", "Purchase Manager", "Stock User"])
		self.medewerker = self._medewerker("Leider", self.leider)
		self.project = frappe.get_doc({"doctype": "Project", "project_name": "Proef stroom " + frappe.generate_hash(length=5), "company": self.bedrijf, "xyz_projectleider": self.medewerker}).insert().name
		self.leverancier = frappe.get_doc({"doctype": "Supplier", "supplier_name": "Proefleverancier " + frappe.generate_hash(length=5), "supplier_group": frappe.get_all("Supplier Group", pluck="name", limit=1)[0]}).insert().name
		bedrijfsinstellingen.voor(self.bedrijf)
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf, {"inkoop_akkoord_order": 0, "inkoop_akkoord_factuur": 0, "inkoop_budgethouder": self.budget, "inkoop_factuur_op_order_vrij": 0, "inkoop_grens_projectleider": 0, "inkoop_grens_budgethouder": 0})

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _gebruiker(self, naam, rollen):
		adres = f"{naam}-{frappe.generate_hash(length=5)}@noorderkade.example"
		frappe.get_doc({"doctype": "User", "email": adres, "first_name": naam.capitalize(), "send_welcome_email": 0, "roles": [{"role": r} for r in rollen]}).insert(ignore_permissions=True)
		return adres

	def _medewerker(self, achternaam, gebruiker=None, **velden):
		return frappe.get_doc({"doctype": "Employee", "first_name": "Proef", "last_name": f"{achternaam} {frappe.generate_hash(length=4)}", "gender": "Female", "date_of_birth": "1985-01-01", "date_of_joining": "2020-01-01",
			"company": self.bedrijf, "user_id": gebruiker, **velden}).insert().name

	def _stroom(self, soort="Purchase Invoice", stappen=None, **velden):
		stappen = stappen or [{"wie": G.PROJECTLEIDER}, {"wie": G.BUDGETHOUDER, "vanaf_bedrag": 10000}, {"wie": G.VAST, "gebruiker": self.directie, "vanaf_bedrag": 50000, "omschrijving": "Directie"}]
		return frappe.get_doc({"doctype": "Goedkeuringsstroom", "titel": "Proefstroom " + frappe.generate_hash(length=4), "bedrijf": self.bedrijf, "soort": soort, "actief": 1, "stappen": stappen, **velden}).insert()

	def _factuur(self, bedrag=5000, **velden):
		return frappe.get_doc(
			{"doctype": "Purchase Invoice", "company": self.bedrijf, "supplier": self.leverancier, "posting_date": today(), "due_date": add_days(today(), 30), "bill_no": "PROEF-" + frappe.generate_hash(length=6), "bill_date": today(),
			 "currency": "EUR", "conversion_rate": 1, "project": self.project, "items": [{"item_code": self._artikel(), "qty": 1, "rate": bedrag}], **velden}
		).insert()

	def _order(self, bedrag=5000, **velden):
		return frappe.get_doc(
			{"doctype": "Purchase Order", "company": self.bedrijf, "supplier": self.leverancier, "transaction_date": today(), "schedule_date": add_days(today(), 14), "currency": "EUR", "conversion_rate": 1, "project": self.project,
			 "items": [{"item_code": self._artikel(), "qty": 1, "rate": bedrag, "schedule_date": add_days(today(), 14)}], **velden}
		).insert()

	def _keur(self, gebruiker, doc, akkoord=1, opmerking=None):
		frappe.set_user(gebruiker)
		try:
			return G.keur(doc.doctype, doc.name, akkoord, opmerking)
		finally:
			frappe.set_user("Administrator")

	def _besluiten(self, doc):
		return [(s.besluit, s.door, s.namens) for s in G.spoor(doc.doctype, doc.name)]

	def test_velden_staan_in_de_laag(self):
		for doctype, velden in {**inkoopgoedkeuring.VELDEN, **G.VELDEN}.items():
			for veld in velden:
				self.assertTrue(frappe.get_meta(doctype).has_field(veld["fieldname"]), f"{doctype}.{veld['fieldname']}")
		for doctype in G.SOORTEN:
			self.assertTrue(frappe.get_meta(doctype).has_field("xyz_akkoord_status"), doctype)

	def test_stappen_achter_elkaar(self):
		stroom = self._stroom()
		# Een klein bedrag slaat de latere stappen over.
		klein = self._factuur(5000)
		self.assertEqual((klein.xyz_akkoord_status, klein.xyz_akkoord_van, klein.xyz_akkoord_stroom), (G.NODIG, self.leider, stroom.name))
		self.assertEqual(len(G.regel(klein).stappen), 1)
		factuur = self._factuur(20000)
		self.assertEqual(len(G.regel(factuur).stappen), 2)
		self.assertRaises(frappe.ValidationError, factuur.submit)
		factuur.reload()
		uit = G.vraag("Purchase Invoice", factuur.name)
		self.assertEqual((uit["status"], uit["wie"]), (G.WACHT, [self.leider]))
		self.assertTrue(frappe.db.exists("Notification Log", {"for_user": self.leider, "document_name": factuur.name}))
		# De tweede stap is nog niet aan de beurt.
		self.assertRaises(frappe.PermissionError, self._keur, self.budget, factuur)
		self.assertEqual(self._keur(self.leider, factuur)["status"], G.WACHT)
		factuur.reload()
		self.assertEqual((factuur.xyz_akkoord_status, factuur.xyz_akkoord_van, factuur.xyz_akkoord_wacht_op), (G.WACHT, self.budget, "2/2 Budgethouder"))
		# De volgende krijgt bericht, en na één akkoord kan het document nog niet ingediend worden.
		self.assertTrue(frappe.db.exists("Notification Log", {"for_user": self.budget, "document_name": factuur.name}))
		self.assertRaises(frappe.ValidationError, factuur.submit)
		self.assertRaises(frappe.PermissionError, self._keur, self.leider, factuur)
		self.assertEqual(self._keur(self.budget, factuur)["status"], G.GOED)
		factuur.reload()
		factuur.submit()
		self.assertEqual((factuur.docstatus, factuur.xyz_akkoord_status), (1, G.GOED))
		self.assertEqual(self._besluiten(factuur), [(G.GEVRAAGD, "Administrator", None), (G.GOEDGEKEURD, self.leider, None), (G.GOEDGEKEURD, self.budget, None)])
		# Boven de hoogste grens tekent ook de directie.
		self.assertEqual([s.omschrijving or s.wie for s in G.regel(self._factuur(60000)).stappen], [G.PROJECTLEIDER, G.BUDGETHOUDER, "Directie"])

	def test_afwijzen_stopt_de_stroom(self):
		self._stroom()
		factuur = self._factuur(20000)
		frappe.db.set_value("Purchase Invoice", factuur.name, "owner", self.inkoper)
		G.vraag("Purchase Invoice", factuur.name)
		self.assertRaises(frappe.ValidationError, self._keur, self.leider, factuur, 0)
		self._keur(self.leider, factuur, 0, "Het meerwerk is niet opgedragen.")
		factuur.reload()
		self.assertEqual((factuur.xyz_akkoord_status, factuur.xyz_akkoord_opmerking), (G.AF, "Het meerwerk is niet opgedragen."))
		self.assertRaises(frappe.ValidationError, factuur.submit)
		# Afgewezen is afgewezen: de volgende stap komt niet, en goedkeuren kan pas na een nieuwe vraag.
		self.assertRaises(frappe.ValidationError, self._keur, self.leider, factuur)
		groep = next(g for g in nogtedoen.lijst(self.inkoper)["groepen"] if g["sleutel"] == "inkoopakkoord")
		self.assertIn(f"/desk/purchase-invoice/{factuur.name}", [p["route"] for p in groep["punten"]])
		factuur.reload()
		self.assertEqual(G.vraag("Purchase Invoice", factuur.name)["status"], G.WACHT)
		self.assertEqual(self._keur(self.leider, factuur)["status"], G.WACHT)

	def test_ander_bedrag_begint_opnieuw(self):
		self._stroom()
		factuur = self._factuur(20000)
		G.vraag("Purchase Invoice", factuur.name)
		self._keur(self.leider, factuur)
		factuur.reload()
		# Opslaan zonder ander bedrag laat de stroom lopen.
		factuur.remarks = "Proef"
		factuur.save()
		self.assertEqual((factuur.xyz_akkoord_status, factuur.xyz_akkoord_van), (G.WACHT, self.budget))
		factuur.items[0].rate = 21000
		factuur.save()
		self.assertEqual((factuur.xyz_akkoord_status, factuur.xyz_akkoord_van, factuur.xyz_akkoord_door), (G.NODIG, self.leider, None))
		self.assertEqual(self._besluiten(factuur)[-1][0], G.VERVALLEN)
		# Ook een lager bedrag na het laatste akkoord: de stroom begint opnieuw.
		G.vraag("Purchase Invoice", factuur.name)
		self._keur(self.leider, factuur)
		self._keur(self.budget, factuur)
		factuur.reload()
		self.assertEqual(factuur.xyz_akkoord_status, G.GOED)
		factuur.items[0].rate = 15000
		factuur.save()
		self.assertEqual(factuur.xyz_akkoord_status, G.NODIG)
		self.assertRaises(frappe.ValidationError, factuur.submit)

	def test_vier_ogen(self):
		self._stroom(stappen=[{"wie": G.ROL, "rol": "Purchase Manager"}], vier_ogen=1)
		factuur = self._factuur(5000)
		frappe.db.set_value("Purchase Invoice", factuur.name, "owner", self.inkoper)
		G.vraag("Purchase Invoice", factuur.name)
		# Wie het maakte, tekent niet, ook al heeft hij de rol; indienen is dan ook geen akkoord.
		self.assertRaises(frappe.PermissionError, self._keur, self.inkoper, factuur)
		vers = frappe.get_doc("Purchase Invoice", factuur.name)
		self.assertNotIn(self.inkoper, G.tekenaars(vers, *self._stap(vers)))
		self.assertIn(self.budget, G.tekenaars(vers, *self._stap(vers)))
		frappe.set_user(self.inkoper)
		self.assertFalse(G.stand("Purchase Invoice", factuur.name)["mag_keuren"])
		frappe.set_user("Administrator")
		# Ook wie om akkoord vroeg, tekent niet.
		ander = self._factuur(5000)
		frappe.db.set_value("Purchase Invoice", ander.name, "owner", self.inkoper)
		frappe.set_user(self.directie)
		G.vraag("Purchase Invoice", ander.name)
		self.assertRaises(frappe.PermissionError, G.keur, "Purchase Invoice", ander.name)
		frappe.set_user("Administrator")
		self.assertEqual(self._keur(self.budget, factuur)["status"], G.GOED)
		# Zonder vier ogen mag het wel.
		frappe.db.delete("Goedkeuringsstroom", {"bedrijf": self.bedrijf})
		self._stroom(stappen=[{"wie": G.ROL, "rol": "Purchase Manager"}])
		eigen = self._factuur(5000)
		frappe.db.set_value("Purchase Invoice", eigen.name, "owner", self.inkoper)
		self.assertEqual(self._keur(self.inkoper, eigen)["status"], G.GOED)

	def _stap(self, doc):
		doc = frappe.get_doc(doc.doctype, doc.name)
		r = G.regel(doc)
		return r.stroom, G._huidige(doc, r)

	def test_vervanger_tekent_voor_de_afwezige(self):
		self._stroom()
		factuur = self._factuur(5000)
		G.vraag("Purchase Invoice", factuur.name)
		self.assertRaises(frappe.PermissionError, self._keur, self.inkoper, factuur)
		# Een vervanging die voorbij is, telt niet.
		frappe.get_doc({"doctype": "Vervanging", "gebruiker": self.leider, "vervanger": self.directie, "afwezig_van": add_days(today(), -20), "afwezig_tot": add_days(today(), -10)}).insert()
		self.assertRaises(frappe.PermissionError, self._keur, self.directie, factuur)
		frappe.get_doc({"doctype": "Vervanging", "gebruiker": self.leider, "vervanger": self.inkoper, "afwezig_van": add_days(today(), -1), "afwezig_tot": add_days(today(), 5)}).insert()
		self.assertEqual(G.tekenaars(factuur, *self._stap(factuur)), {self.leider: None, self.inkoper: self.leider})
		# De vervanger ziet het in Nog te doen, met voor wie.
		groep = next(g for g in nogtedoen.lijst(self.inkoper)["groepen"] if g["sleutel"] == "inkoopakkoord")
		punt = next(p for p in groep["punten"] if p["route"] == f"/desk/purchase-invoice/{factuur.name}")
		self.assertIn("als vervanger van", punt["uitleg"])
		self.assertTrue(frappe.has_permission("Purchase Invoice", "read", doc=factuur.name, user=self.leider))
		uit = self._keur(self.inkoper, factuur)
		self.assertEqual((uit["status"], uit["namens"]), (G.GOED, self.leider))
		self.assertEqual(self._besluiten(factuur)[-1], (G.GOEDGEKEURD, self.inkoper, self.leider))

	def test_vervanger_alleen_voor_jezelf(self):
		frappe.set_user(self.inkoper)
		self.assertRaises(frappe.PermissionError, frappe.get_doc({"doctype": "Vervanging", "gebruiker": self.directie, "vervanger": self.inkoper, "afwezig_van": today(), "afwezig_tot": today()}).insert)
		eigen = frappe.get_doc({"doctype": "Vervanging", "gebruiker": self.inkoper, "vervanger": self.directie, "afwezig_van": today(), "afwezig_tot": add_days(today(), 3)}).insert()
		self.assertEqual(G.vervangers(self.inkoper), [self.directie])
		self.assertEqual(G.vervangt(self.directie), [self.inkoper])
		eigen.vervanger = self.inkoper
		self.assertRaises(frappe.ValidationError, eigen.save)

	def test_het_spoor_is_niet_te_vervalsen(self):
		self._stroom()
		factuur = self._factuur(20000)
		# Een akkoord meesturen bij het opslaan helpt niet.
		factuur.update({"xyz_akkoord_status": G.GOED, "xyz_akkoord_door": self.leider, "xyz_akkoord_bedrag": 20000, "xyz_akkoord_stap": 2})
		factuur.save()
		self.assertEqual((factuur.xyz_akkoord_status, factuur.xyz_akkoord_door), (G.NODIG, None))
		self.assertRaises(frappe.ValidationError, factuur.submit)
		self.assertEqual(self._factuur(20000, xyz_akkoord_status=G.GOED, xyz_akkoord_bedrag=20000).xyz_akkoord_status, G.NODIG)
		# Een besluit maken, wijzigen of weggooien kan niemand, ook de beheerder niet via een formulier of de API.
		regel = {"doctype": "Goedkeuringsbesluit", "soort_document": "Purchase Invoice", "document": factuur.name, "besluit": G.GOEDGEKEURD, "door": self.leider, "stap": 1}
		self.assertRaises(frappe.PermissionError, frappe.get_doc(regel).insert, ignore_permissions=True)
		G.vraag("Purchase Invoice", factuur.name)
		besluit = frappe.get_doc("Goedkeuringsbesluit", {"document": factuur.name})
		besluit.besluit = G.GOEDGEKEURD
		self.assertRaises(frappe.PermissionError, besluit.save, ignore_permissions=True)
		self.assertRaises(frappe.PermissionError, besluit.delete, ignore_permissions=True)
		for rol in ("Accounts Manager", "Purchase Manager", "System Manager"):
			rechten = [p for p in frappe.get_meta("Goedkeuringsbesluit").permissions if p.role == rol]
			self.assertTrue(rechten and not any(p.write or p.create or p.delete for p in rechten), rol)
		# Het spoor staat op het formulier voor wie het document mag lezen.
		self.assertEqual([s["besluit"] for s in G.stand("Purchase Invoice", factuur.name)["spoor"]], [G.GEVRAAGD])
		# Met het concept verdwijnt het spoor.
		factuur.reload()
		factuur.delete()
		self.assertFalse(frappe.db.exists("Goedkeuringsbesluit", {"document": factuur.name}))

	def test_zonder_stroom_gelden_de_grenzen(self):
		# Een stroom voor de factuur laat de order met rust: daar gelden de grenzen van de Bedrijfsinstellingen.
		self._stroom()
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf, {"inkoop_akkoord_order": 1, "inkoop_akkoord_factuur": 1, "inkoop_grens_projectleider": 1000, "inkoop_grens_budgethouder": 25000})
		order = self._order(5000)
		self.assertEqual((order.xyz_akkoord_status, order.xyz_akkoord_van, order.xyz_akkoord_stroom), (G.NODIG, self.leider, None))
		self.assertEqual(G.vraag("Purchase Order", order.name)["van"], self.leider)
		self.assertEqual(self._keur(self.leider, order)["status"], G.GOED)
		# Ook zonder stroom staat elke vraag en elk besluit in het spoor.
		self.assertEqual([b[0] for b in self._besluiten(order)], [G.GEVRAAGD, G.GOEDGEKEURD])
		order.reload()
		order.submit()
		self.assertEqual(order.docstatus, 1)
		# De factuur volgt de stroom, niet de tweede grens: boven de 25.000 tekent eerst de projectleider.
		self.assertEqual(self._factuur(30000).xyz_akkoord_van, self.leider)
		# Zet je de stroom uit, dan gelden de grenzen weer.
		frappe.db.set_value("Goedkeuringsstroom", {"bedrijf": self.bedrijf}, "actief", 0)
		self.assertEqual(self._factuur(30000).xyz_akkoord_van, self.budget)

	def test_de_meest_bepaalde_stroom_wint(self):
		algemeen = self._stroom(stappen=[{"wie": G.BUDGETHOUDER}])
		project = self._stroom(stappen=[{"wie": G.PROJECTLEIDER}], project=self.project)
		groot = self._stroom(stappen=[{"wie": G.VAST, "gebruiker": self.directie}], bedrag_vanaf=100000)
		self.assertEqual(self._factuur(5000).xyz_akkoord_stroom, project.name)
		self.assertEqual(self._factuur(5000, project=None).xyz_akkoord_stroom, algemeen.name)
		self.assertEqual(self._factuur(150000, project=None).xyz_akkoord_stroom, groot.name)
		# Een stroom die pas boven een bedrag geldt: daaronder is er niets nodig als er geen andere is.
		frappe.db.delete("Goedkeuringsstroom", {"name": ("in", (algemeen.name, project.name))})
		self.assertEqual(self._factuur(5000).xyz_akkoord_status, G.NIET_NODIG)
		klein = self._factuur(5000)
		klein.submit()
		self.assertEqual(klein.docstatus, 1)

	def test_wie_alles_tekent_dient_in(self):
		self._stroom(stappen=[{"wie": G.BUDGETHOUDER}, {"wie": G.ROL, "rol": "Accounts Manager", "vanaf_bedrag": 10000}])
		factuur = self._factuur(20000)
		frappe.set_user(self.budget)
		doc = frappe.get_doc("Purchase Invoice", factuur.name)
		doc.submit()
		self.assertEqual((doc.docstatus, doc.xyz_akkoord_status), (1, G.GOED))
		frappe.set_user("Administrator")
		self.assertEqual(self._besluiten(factuur), [(G.GOEDGEKEURD, self.budget, None), (G.GOEDGEKEURD, self.budget, None)])

	def test_stap_zonder_iemand(self):
		stroom = self._stroom(stappen=[{"wie": G.PROJECTLEIDER}])
		factuur = self._factuur(5000, project=None)
		self.assertEqual((factuur.xyz_akkoord_status, factuur.xyz_akkoord_van), (G.NODIG, None))
		self.assertRaises(frappe.ValidationError, G.vraag, "Purchase Invoice", factuur.name)
		self.assertRaises(frappe.ValidationError, factuur.submit)
		# Met een terugval in de stroom tekent die.
		stroom.terugval = self.directie
		stroom.save()
		factuur.reload()
		self.assertEqual(G.vraag("Purchase Invoice", factuur.name)["wie"], [self.directie])

	def test_stroom_controleert_zijn_stappen(self):
		self.assertRaises(frappe.ValidationError, self._stroom, soort="Sales Invoice")
		self.assertRaises(frappe.ValidationError, self._stroom, stappen=[{"wie": G.VAST}])
		self.assertRaises(frappe.ValidationError, self._stroom, stappen=[{"wie": G.ROL}])
		self.assertRaises(frappe.ValidationError, self._stroom, bedrag_vanaf=5000, bedrag_tot=1000)

	def test_herinnering(self):
		self._stroom(herinnering_dagen=3)
		factuur = self._factuur(5000)
		G.vraag("Purchase Invoice", factuur.name)
		self.assertEqual(G.dagelijks(), 0)
		frappe.db.set_value("Goedkeuringsbesluit", {"document": factuur.name}, "op", add_days(frappe.utils.now_datetime(), -4), update_modified=False)
		frappe.db.delete("Notification Log", {"document_name": factuur.name})
		self.assertEqual(G.dagelijks(), 1)
		self.assertTrue(frappe.db.exists("Notification Log", {"for_user": self.leider, "document_name": factuur.name, "subject": ("like", "Herinnering%")}))
		self.assertEqual(self._besluiten(factuur)[-1][0], G.HERINNERD)
		# De volgende komt pas na weer zoveel dagen.
		self.assertEqual(G.dagelijks(), 0)

	def test_rol_in_nog_te_doen(self):
		self._stroom(stappen=[{"wie": G.ROL, "rol": "Purchase Manager", "omschrijving": "Inkoop"}])
		factuur = self._factuur(5000)

		def staat_bij(gebruiker):
			return any(p["route"] == f"/desk/purchase-invoice/{factuur.name}" for g in nogtedoen.lijst(gebruiker)["groepen"] if g["sleutel"] == "inkoopakkoord" for p in g["punten"])

		self.assertFalse(staat_bij(self.budget))
		G.vraag("Purchase Invoice", factuur.name)
		self.assertTrue(staat_bij(self.budget) and staat_bij(self.inkoper))
		self.assertFalse(staat_bij(self.leider))
		self._keur(self.budget, factuur)
		self.assertFalse(staat_bij(self.budget) or staat_bij(self.inkoper))

	def test_offerte_en_aanvraag(self):
		self._stroom("Quotation", stappen=[{"wie": G.VAST, "gebruiker": self.directie, "vanaf_bedrag": 10000}])
		klant = frappe.get_doc({"doctype": "Customer", "customer_name": "Proefklant " + frappe.generate_hash(length=5), "customer_group": frappe.get_all("Customer Group", filters={"is_group": 0}, pluck="name", limit=1)[0],
			"territory": frappe.get_all("Territory", filters={"is_group": 0}, pluck="name", limit=1)[0]}).insert().name

		def offerte(bedrag):
			return frappe.get_doc({"doctype": "Quotation", "quotation_to": "Customer", "party_name": klant, "company": self.bedrijf, "transaction_date": today(), "currency": "EUR", "conversion_rate": 1,
				"items": [{"item_code": self._artikel(), "qty": 1, "rate": bedrag}]}).insert()

		klein = offerte(500)
		self.assertEqual(klein.xyz_akkoord_status, G.NIET_NODIG)
		klein.submit()
		groot = offerte(40000)
		self.assertEqual((groot.xyz_akkoord_status, groot.xyz_akkoord_van), (G.NODIG, self.directie))
		self.assertRaises(frappe.ValidationError, groot.submit)
		self._keur(self.directie, groot)
		groot.reload()
		groot.submit()
		self.assertEqual((groot.docstatus, groot.xyz_akkoord_status), (1, G.GOED))
		# Een aanvraag heeft geen totaal: het bedrag is de som van de regels.
		self._stroom("Material Request", stappen=[{"wie": G.PROJECTLEIDER}, {"wie": G.BUDGETHOUDER, "vanaf_bedrag": 2000}])
		magazijn = frappe.db.get_value("Warehouse", {"company": self.bedrijf, "is_group": 0}, "name")
		aanvraag = frappe.get_doc({"doctype": "Material Request", "material_request_type": "Purchase", "company": self.bedrijf, "transaction_date": today(), "schedule_date": add_days(today(), 7),
			"items": [{"item_code": self._artikel(), "qty": 3, "rate": 1000, "schedule_date": add_days(today(), 7), "warehouse": magazijn, "project": self.project}]}).insert()
		self.assertEqual((G.bedrag(aanvraag), aanvraag.xyz_akkoord_van, len(G.regel(aanvraag).stappen)), (3000, self.leider, 2))
		self.assertRaises(frappe.ValidationError, aanvraag.submit)
		self._keur(self.leider, aanvraag)
		self._keur(self.budget, aanvraag)
		aanvraag.reload()
		aanvraag.submit()
		self.assertEqual(aanvraag.docstatus, 1)

	def test_declaratie_langs_de_leidinggevende(self):
		if not frappe.db.exists("DocType", "Expense Claim"):
			self.skipTest("Frappe HR staat er niet")
		self._stroom("Expense Claim", stappen=[{"wie": G.LEIDINGGEVENDE}, {"wie": G.AFDELINGSHOOFD, "vanaf_bedrag": 500}], vier_ogen=1)
		afdeling = frappe.get_doc({"doctype": "Department", "department_name": "Proefafdeling " + frappe.generate_hash(length=4), "company": self.bedrijf}).insert()
		hoofd = self._medewerker("Hoofd", self.directie)
		frappe.db.set_value("Department", afdeling.name, "xyz_hoofd", hoofd)
		declarant = self._gebruiker("declarant", ["Employee"])
		wie = self._medewerker("Declarant", declarant, reports_to=self.medewerker, department=afdeling.name)
		doc = frappe.new_doc("Expense Claim")
		doc.update({"employee": wie, "company": self.bedrijf, "department": afdeling.name, "posting_date": today(), "total_claimed_amount": 800, "base_total_claimed_amount": 800})
		r = G.regel(doc)
		self.assertEqual([s.wie for s in r.stappen], [G.LEIDINGGEVENDE, G.AFDELINGSHOOFD])
		self.assertEqual(G.tekenaars(doc, r.stroom, r.stappen[0]), {self.leider: None})
		self.assertEqual(G.tekenaars(doc, r.stroom, r.stappen[1]), {self.directie: None})
		# Vier ogen: de medewerker van de declaratie tekent niet, ook niet als hij zelf het afdelingshoofd is.
		frappe.db.set_value("Department", afdeling.name, "xyz_hoofd", wie)
		self.assertEqual(G.tekenaars(doc, r.stroom, r.stappen[1]), {})
