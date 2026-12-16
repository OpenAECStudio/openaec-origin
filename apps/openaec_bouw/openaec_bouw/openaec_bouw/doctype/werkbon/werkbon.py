from frappe.model.document import Document

from openaec_bouw import service


class Werkbon(Document):
	def validate(self):
		service.reken_werkbon(self)

	def on_trash(self):
		service.werkbon_weg(self)
