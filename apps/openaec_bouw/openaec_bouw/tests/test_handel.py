"""Handel: zaag- en bezorgkosten op de order, het dagoverzicht van de balie, klaarzetten, meegeven en de zaagstaat."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, flt, today

from openaec_bouw import bedrijfsinstellingen, handel, voorraad


class TestHandel(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		handel.na_migratie()
		self.bedrijf = frappe.db.get_value("Company", {"default_inventory_account": ("is", "set")}, "name") or frappe.get_all("Company", pluck="name", order_by="name")[0]
		self.klant = (frappe.get_all("Customer", pluck="name", limit=1) or [frappe.get_doc({"doctype": "Customer", "customer_name": "Proefklant handel"}).insert().name])[0]
		self.plaat = self._dienst("Proefplaat", voorraad_=False)
		self.zagen, self.bezorgen = self._dienst("Zaagkosten proef"), self._dienst("Bezorgkosten proef")
		bedrijfsinstellingen.voor(self.bedrijf)
		frappe.db.set_value(
			"Bedrijfsinstellingen", self.bedrijf, {"zaagkosten_artikel": self.zagen, "zaagkosten_per_snede": 1.5, "bezorgkosten_artikel": self.bezorgen, "bezorgkosten": 45, "gratis_bezorgen_vanaf": 500}
		)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _dienst(self, naam, voorraad_=False):
		groep = frappe.get_all("Item Group", filters={"is_group": 0}, pluck="name", limit=1)[0]
		return frappe.get_doc({"doctype": "Item", "item_code": f"{naam} {frappe.generate_hash(length=5)}", "item_name": naam, "item_group": groep, "stock_uom": "Nos", "is_stock_item": int(voorraad_)}).insert().name

	def _order(self, regels, **velden):
		return frappe.get_doc(
			{"doctype": "Sales Order", "company": self.bedrijf, "customer": self.klant, "delivery_date": today(), "items": [{"item_code": self.plaat, "delivery_date": today(), **r} for r in regels], **velden}
		)

	def _kosten(self, order):
		return {i.item_code: (i.qty, i.rate) for i in order.items if i.item_code in (self.zagen, self.bezorgen)}

	def test_zaagkosten_per_snede(self):
		o = self._order([{"qty": 2, "rate": 60, "xyz_zaaglengte": 1200, "xyz_zaagbreedte": 600, "xyz_zaagstuks": 4}, {"qty": 1, "rate": 40, "xyz_zaaglengte": 2000, "xyz_zaagstuks": 3}, {"qty": 1, "rate": 10}]).insert()
		# Vier stukken met lengte en breedte: acht sneden; drie stukken op lengte: drie sneden.
		self.assertEqual([i.xyz_zaagsneden or 0 for i in o.items[:3]], [8, 3, 0])
		self.assertEqual(self._kosten(o), {self.zagen: (11, 1.5)})
		self.assertEqual(flt(o.net_total), 2 * 60 + 40 + 10 + 16.5)
		# Minder zaagwerk: de regel volgt; geen zaagwerk: de regel verdwijnt.
		o.items[0].xyz_zaagsneden = 2
		o.save()
		self.assertEqual(self._kosten(o), {self.zagen: (5, 1.5)})
		for i in o.items:
			i.xyz_zaagsneden = i.xyz_zaagstuks = 0
		o.save()
		self.assertEqual(self._kosten(o), {})

	def test_bezorgkosten_tot_de_grens(self):
		o = self._order([{"qty": 2, "rate": 60}], xyz_levering="Bezorgen").insert()
		self.assertEqual(self._kosten(o), {self.bezorgen: (1, 45)})
		o.items[0].qty = 10
		o.save()
		self.assertEqual(self._kosten(o), {})
		afhalen = self._order([{"qty": 2, "rate": 60}], xyz_levering="Afhalen").insert()
		self.assertEqual(self._kosten(afhalen), {})

	def test_zonder_artikel_in_de_instellingen_gebeurt_er_niets(self):
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf, {"zaagkosten_artikel": None, "bezorgkosten_artikel": None})
		o = self._order([{"qty": 1, "rate": 60, "xyz_zaagstuks": 2}], xyz_levering="Bezorgen").insert()
		self.assertEqual(len(o.items), 1)
		self.assertEqual(o.items[0].xyz_zaagsneden, 2)

	def test_dagoverzicht_klaarzetten_en_zaagstaat(self):
		afhalen = self._order([{"qty": 1, "rate": 60, "xyz_zaaglengte": 900, "xyz_zaagstuks": 2}], xyz_levering="Afhalen", xyz_dagdeel="Ochtend")
		afhalen.insert()
		afhalen.submit()
		morgen = self._order([{"qty": 1, "rate": 600}], xyz_levering="Bezorgen", delivery_date=add_days(today(), 1))
		morgen.items[0].delivery_date = add_days(today(), 1)
		morgen.insert()
		morgen.submit()
		concept = self._order([{"qty": 1, "rate": 60}], xyz_levering="Afhalen").insert()
		vandaag = handel.dagoverzicht(bedrijf=self.bedrijf)
		namen = {o.name: o for o in vandaag["afhalen"]}
		self.assertIn(afhalen.name, namen)
		self.assertNotIn(concept.name, namen)
		self.assertNotIn(morgen.name, [o.name for o in vandaag["bezorgen"]])
		self.assertEqual((namen[afhalen.name].zaagregels, namen[afhalen.name].xyz_klaargezet, namen[afhalen.name].te_laat), (1, 0, False))
		# Morgen staat de order van vandaag er nog, als te laat, naast die van morgen.
		dag = handel.dagoverzicht(add_days(today(), 1), self.bedrijf)
		self.assertTrue(next(o for o in dag["afhalen"] if o.name == afhalen.name).te_laat)
		self.assertIn(morgen.name, [o.name for o in dag["bezorgen"]])
		self.assertTrue(handel.zet_klaar(afhalen.name))
		self.assertEqual(frappe.db.get_value("Sales Order", afhalen.name, "xyz_klaargezet"), 1)
		with self.assertRaises(frappe.ValidationError):
			handel.zet_klaar(concept.name)
		staat = handel.zaagstaat(order=afhalen.name)
		self.assertEqual([(r.lengte, r.stuks, r.sneden) for r in staat], [(900, 2, 2)])
		self.assertIn(afhalen.name, [r.order for r in handel.zaagstaat(bedrijf=self.bedrijf)])

	def test_meegeven_maakt_de_pakbon(self):
		o = self._order([{"qty": 1, "rate": 60}], xyz_levering="Afhalen")
		o.insert()
		o.submit()
		uit = handel.geef_mee(o.name)
		self.assertTrue(uit["geboekt"], uit["melding"])
		self.assertEqual(frappe.db.get_value("Delivery Note", uit["pakbon"], "docstatus"), 1)
		self.assertEqual(flt(frappe.db.get_value("Sales Order", o.name, "per_delivered")), 100)
		self.assertNotIn(o.name, [x.name for x in handel.dagoverzicht(bedrijf=self.bedrijf)["afhalen"]])
		with self.assertRaises(frappe.ValidationError):
			handel.geef_mee(o.name)
