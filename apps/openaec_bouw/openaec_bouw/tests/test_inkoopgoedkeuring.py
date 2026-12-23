"""Inkoop goedkeuren: de grenzen per bedrijf, wie tekent, niet indienen zonder akkoord, vragen en geven, het akkoord
dat vervalt, en de lijst nog te doen."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import bedrijfsinstellingen, inkoopgoedkeuring, nogtedoen
from openaec_bouw.tests import test_bank

G = inkoopgoedkeuring


class TestInkoopgoedkeuring(IntegrationTestCase):
	_artikel = test_bank.TestBank._artikel

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		G.na_migratie()
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		self.leider = self._gebruiker("projectleider", ["Projects Manager"])
		self.budget = self._gebruiker("budgethouder", ["Accounts Manager", "Purchase Manager", "Stock User"])
		self.inkoper = self._gebruiker("inkoper", ["Purchase User", "Purchase Manager"])
		medewerker = frappe.get_doc({"doctype": "Employee", "first_name": "Proef", "last_name": "Leider " + frappe.generate_hash(length=4), "gender": "Female", "date_of_birth": "1985-01-01", "date_of_joining": "2020-01-01",
			"company": self.bedrijf, "user_id": self.leider}).insert()
		self.project = frappe.get_doc({"doctype": "Project", "project_name": "Proef akkoord " + frappe.generate_hash(length=5), "company": self.bedrijf, "xyz_projectleider": medewerker.name}).insert().name
		self.leverancier = frappe.get_doc({"doctype": "Supplier", "supplier_name": "Proefleverancier " + frappe.generate_hash(length=5), "supplier_group": frappe.get_all("Supplier Group", pluck="name", limit=1)[0]}).insert().name
		self._stel_in(inkoop_akkoord_order=1, inkoop_akkoord_factuur=1, inkoop_grens_projectleider=1000, inkoop_grens_budgethouder=25000, inkoop_budgethouder=self.budget, inkoop_factuur_op_order_vrij=0)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _gebruiker(self, naam, rollen):
		adres = f"{naam}-{frappe.generate_hash(length=5)}@noorderkade.example"
		frappe.get_doc({"doctype": "User", "email": adres, "first_name": naam.capitalize(), "send_welcome_email": 0, "roles": [{"role": r} for r in rollen]}).insert(ignore_permissions=True)
		return adres

	def _stel_in(self, **waarden):
		bedrijfsinstellingen.voor(self.bedrijf)
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf, waarden)

	def _order(self, bedrag=5000, aantal=1, **velden):
		return frappe.get_doc(
			{"doctype": "Purchase Order", "company": self.bedrijf, "supplier": self.leverancier, "transaction_date": today(), "schedule_date": add_days(today(), 14), "currency": "EUR", "conversion_rate": 1, "project": self.project,
			 "items": [{"item_code": self._artikel(), "qty": aantal, "rate": bedrag / aantal, "schedule_date": add_days(today(), 14)}], **velden}
		).insert()

	def _factuur(self, bedrag=5000, **velden):
		return frappe.get_doc(
			{"doctype": "Purchase Invoice", "company": self.bedrijf, "supplier": self.leverancier, "posting_date": today(), "due_date": add_days(today(), 30), "bill_no": "PROEF-" + frappe.generate_hash(length=6), "bill_date": today(),
			 "currency": "EUR", "conversion_rate": 1, "project": self.project, "items": [{"item_code": self._artikel(), "qty": 1, "rate": bedrag}], **velden}
		).insert()

	def test_velden_staan_in_de_laag(self):
		for doctype, velden in G.VELDEN.items():
			for veld in velden:
				self.assertTrue(frappe.get_meta(doctype).has_field(veld["fieldname"]), f"{doctype}.{veld['fieldname']}")

	def test_de_grenzen_bepalen_wie_tekent(self):
		self.assertEqual(self._order(999).xyz_akkoord_status, G.NIET_NODIG)
		order = self._order(1000)
		self.assertEqual((order.xyz_akkoord_status, order.xyz_akkoord_van), (G.NODIG, self.leider))
		self.assertEqual(self._order(25000).xyz_akkoord_van, self.budget)
		# Zonder project, of met een project zonder projectleider, tekent de budgethouder.
		self.assertEqual(self._order(5000, project=None).xyz_akkoord_van, self.budget)
		# Een factuur volgt dezelfde grenzen.
		factuur = self._factuur(5000)
		self.assertEqual((factuur.xyz_akkoord_status, factuur.xyz_akkoord_van), (G.NODIG, self.leider))
		# Zonder eerste grens heeft elk bedrag akkoord nodig; zonder tweede grens tekent de projectleider alles.
		self._stel_in(inkoop_grens_projectleider=0, inkoop_grens_budgethouder=0)
		self.assertEqual(self._order(10).xyz_akkoord_status, G.NODIG)
		self.assertEqual(self._order(900000).xyz_akkoord_van, self.leider)

	def test_uit_is_niet_nodig(self):
		self._stel_in(inkoop_akkoord_order=0)
		order = self._order(50000)
		self.assertEqual(order.xyz_akkoord_status, G.NIET_NODIG)
		order.submit()
		self.assertEqual(order.docstatus, 1)
		# De factuur staat los van de order aan of uit.
		self.assertEqual(self._factuur(50000).xyz_akkoord_status, G.NODIG)

	def test_niet_indienen_zonder_akkoord(self):
		order = self._order(5000)
		self.assertRaises(frappe.ValidationError, order.submit)
		order.reload()
		uit = G.vraag("Purchase Order", order.name)
		self.assertEqual((uit["status"], uit["van"]), (G.WACHT, self.leider))
		self.assertTrue(frappe.db.exists("Notification Log", {"for_user": self.leider, "document_name": order.name}))
		# Wachten is nog geen akkoord.
		order.reload()
		self.assertRaises(frappe.ValidationError, order.submit)
		# Een ander dan de goedkeurder of de budgethouder tekent niet.
		frappe.set_user(self.inkoper)
		self.assertRaises(frappe.PermissionError, G.keur, "Purchase Order", order.name)
		frappe.set_user(self.leider)
		self.assertEqual(G.keur("Purchase Order", order.name)["status"], G.GOED)
		frappe.set_user("Administrator")
		order.reload()
		self.assertEqual((order.xyz_akkoord_door, order.xyz_akkoord_bedrag), (self.leider, 5000))
		order.submit()
		self.assertEqual(order.docstatus, 1)

	def test_factuur_wordt_gedeeld_met_de_projectleider(self):
		factuur = self._factuur(5000)
		self.assertFalse(frappe.has_permission("Purchase Invoice", "read", doc=factuur.name, user=self.leider))
		G.vraag("Purchase Invoice", factuur.name)
		self.assertTrue(frappe.has_permission("Purchase Invoice", "read", doc=factuur.name, user=self.leider))
		frappe.set_user(self.leider)
		self.assertTrue(G.stand("Purchase Invoice", factuur.name)["mag_keuren"])
		G.keur("Purchase Invoice", factuur.name)
		frappe.set_user("Administrator")
		factuur.reload()
		factuur.submit()
		self.assertEqual((factuur.docstatus, factuur.xyz_akkoord_status), (1, G.GOED))

	def test_budgethouder_tekent_in_plaats_van_de_projectleider(self):
		order = self._order(5000)
		frappe.set_user(self.budget)
		self.assertEqual(G.keur("Purchase Order", order.name)["door"], self.budget)
		frappe.set_user("Administrator")
		order.reload()
		order.save()
		self.assertEqual((order.xyz_akkoord_status, order.xyz_akkoord_van, order.xyz_akkoord_door), (G.GOED, self.leider, self.budget))

	def test_afkeuren_vraagt_een_reden(self):
		order = self._order(5000)
		frappe.db.set_value("Purchase Order", order.name, "owner", self.inkoper)
		G.vraag("Purchase Order", order.name)
		frappe.set_user(self.leider)
		self.assertRaises(frappe.ValidationError, G.keur, "Purchase Order", order.name, 0)
		G.keur("Purchase Order", order.name, 0, "De prijs klopt niet met de offerte.")
		frappe.set_user("Administrator")
		order.reload()
		self.assertEqual((order.xyz_akkoord_status, order.xyz_akkoord_opmerking), (G.AF, "De prijs klopt niet met de offerte."))
		self.assertRaises(frappe.ValidationError, order.submit)
		# De aanvrager ziet het terug in Nog te doen; de goedkeurder is het kwijt.
		groep = next(g for g in nogtedoen.lijst(self.inkoper)["groepen"] if g["sleutel"] == "inkoopakkoord")
		self.assertIn(f"/desk/purchase-order/{order.name}", [p["route"] for p in groep["punten"]])
		self.assertNotIn("inkoopakkoord", [g["sleutel"] for g in nogtedoen.lijst(self.leider)["groepen"]])

	def test_het_akkoord_is_niet_zelf_in_te_vullen(self):
		order = self._order(5000)
		order.update({"xyz_akkoord_status": G.GOED, "xyz_akkoord_door": self.leider, "xyz_akkoord_bedrag": 999999})
		order.save()
		self.assertEqual((order.xyz_akkoord_status, order.xyz_akkoord_door, order.xyz_akkoord_bedrag), (G.NODIG, None, 0))
		self.assertRaises(frappe.ValidationError, order.submit)
		# Ook een nieuw document met een meegestuurd akkoord begint zonder.
		self.assertEqual(self._order(5000, xyz_akkoord_status=G.GOED, xyz_akkoord_bedrag=5000).xyz_akkoord_status, G.NODIG)

	def test_hoger_bedrag_laat_het_akkoord_vervallen(self):
		order = self._order(5000)
		frappe.set_user(self.leider)
		G.keur("Purchase Order", order.name)
		frappe.set_user("Administrator")
		order.reload()
		# Lager of gelijk houdt het akkoord.
		order.items[0].rate = 4000
		order.save()
		self.assertEqual(order.xyz_akkoord_status, G.GOED)
		order.items[0].rate = 6000
		order.save()
		self.assertEqual((order.xyz_akkoord_status, order.xyz_akkoord_door), (G.NODIG, None))
		self.assertRaises(frappe.ValidationError, order.submit)

	def test_goedkeurder_die_zelf_indient_geeft_akkoord(self):
		order = self._order(30000)
		self.assertEqual(order.xyz_akkoord_van, self.budget)
		frappe.set_user(self.budget)
		order = frappe.get_doc("Purchase Order", order.name)
		order.submit()
		self.assertEqual((order.docstatus, order.xyz_akkoord_status, order.xyz_akkoord_door, order.xyz_akkoord_bedrag), (1, G.GOED, self.budget, 30000))

	def test_niemand_ingesteld(self):
		self._stel_in(inkoop_budgethouder=None)
		order = self._order(5000, project=None)
		self.assertEqual((order.xyz_akkoord_status, order.xyz_akkoord_van), (G.NODIG, None))
		self.assertRaises(frappe.ValidationError, G.vraag, "Purchase Order", order.name)
		self.assertRaises(frappe.ValidationError, order.submit)

	def test_factuur_binnen_een_goedgekeurde_order(self):
		from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_invoice

		order = self._order(5000, aantal=10)
		frappe.set_user(self.leider)
		G.keur("Purchase Order", order.name)
		frappe.set_user("Administrator")
		order.reload()
		order.submit()

		def factuur(aantal):
			doc = make_purchase_invoice(order.name)
			doc.update({"bill_no": "PROEF-" + frappe.generate_hash(length=6), "bill_date": today()})
			doc.items[0].qty = aantal
			return doc.insert()

		# Zonder de instelling gaat ook deze factuur langs de projectleider.
		self.assertEqual(factuur(10).xyz_akkoord_status, G.NODIG)
		frappe.db.delete("Purchase Invoice", {"supplier": self.leverancier})
		frappe.db.delete("Purchase Invoice Item", {"purchase_order": order.name})
		self._stel_in(inkoop_factuur_op_order_vrij=1)
		eerste = factuur(6)
		self.assertEqual(eerste.xyz_akkoord_status, G.NIET_NODIG)
		# Met de eerste factuur erbij (ook als concept) komt de tweede boven de order: die heeft wel akkoord nodig.
		self.assertEqual(factuur(5).xyz_akkoord_status, G.NODIG)
		# Een factuur zonder order heeft het altijd nodig.
		self.assertEqual(self._factuur(5000).xyz_akkoord_status, G.NODIG)

	def test_wacht_in_nog_te_doen(self):
		order, factuur = self._order(5000), self._factuur(7000)
		self.assertNotIn("inkoopakkoord", [g["sleutel"] for g in nogtedoen.lijst(self.leider)["groepen"]])
		G.vraag("Purchase Order", order.name)
		G.vraag("Purchase Invoice", factuur.name)
		groep = next(g for g in nogtedoen.lijst(self.leider)["groepen"] if g["sleutel"] == "inkoopakkoord")
		self.assertEqual({p["route"] for p in groep["punten"]}, {f"/desk/purchase-order/{order.name}", f"/desk/purchase-invoice/{factuur.name}"})
		frappe.set_user(self.leider)
		G.keur("Purchase Order", order.name)
		frappe.set_user("Administrator")
		groep = next(g for g in nogtedoen.lijst(self.leider)["groepen"] if g["sleutel"] == "inkoopakkoord")
		self.assertEqual([p["route"] for p in groep["punten"]], [f"/desk/purchase-invoice/{factuur.name}"])
