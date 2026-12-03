import frappe
from frappe import _
from frappe.model.document import Document


class Standaardvoorraad(Document):
	def validate(self):
		gezien = set()
		for regel in self.regels:
			if regel.artikel in gezien:
				frappe.throw(_("Regel {0}: artikel {1} staat er al in").format(regel.idx, regel.artikel))
			gezien.add(regel.artikel)
			if not frappe.db.get_value("Item", regel.artikel, "is_stock_item"):
				frappe.throw(_("Regel {0}: {1} is geen voorraadartikel").format(regel.idx, regel.artikel))
