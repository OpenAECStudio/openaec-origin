import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class Voorraadproduct(Document):
	def validate(self):
		from openaec_bouw import voorraad

		self.ean = voorraad.schoon(self.ean) or None
		if self.ean and not voorraad.ean_klopt(self.ean):
			frappe.msgprint(_("{0} is geen geldige EAN-code (het controlecijfer klopt niet). De code is wel bewaard.").format(self.ean), indicator="orange", alert=True)
		if flt(self.aantal_per_verpakking) <= 0:
			frappe.throw(_("Het aantal per verpakking hoort groter dan nul te zijn"))
		if not frappe.db.get_value("Item", self.artikel, "is_stock_item"):
			frappe.throw(_("{0} is geen voorraadartikel").format(self.artikel))

	def on_update(self):
		from openaec_bouw import voorraad

		voorraad.zet_streepjescode(self.artikel, self.ean)
