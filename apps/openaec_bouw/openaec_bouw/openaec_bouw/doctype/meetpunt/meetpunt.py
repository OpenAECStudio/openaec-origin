from frappe.model.document import Document

from openaec_bouw import meetpunten


class Meetpunt(Document):
	def validate(self):
		meetpunten.reken(self)

	def on_trash(self):
		meetpunten.bij_verwijderen(self)
