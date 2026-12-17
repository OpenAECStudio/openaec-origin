from frappe.model.document import Document

from openaec_bouw import incasso


class Incassobatch(Document):
	def validate(self):
		incasso.reken(self)

	def on_trash(self):
		incasso.bij_verwijderen(self)
