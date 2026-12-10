from frappe.model.document import Document

from openaec_bouw import handboek


class Handboekpagina(Document):
	def validate(self):
		handboek.reken(self)
