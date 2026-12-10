from frappe.model.document import Document

from openaec_bouw import magazijn


class Bestelregel(Document):
	def validate(self):
		magazijn.reken_bestelregel(self)
