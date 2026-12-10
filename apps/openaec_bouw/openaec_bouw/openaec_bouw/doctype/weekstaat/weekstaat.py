from frappe.model.document import Document

from openaec_bouw import uren


class Weekstaat(Document):
	def validate(self):
		uren.reken(self)

	def on_trash(self):
		uren.bij_verwijderen(self)
