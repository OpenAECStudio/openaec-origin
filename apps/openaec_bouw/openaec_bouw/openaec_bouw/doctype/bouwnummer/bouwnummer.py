from frappe.model.document import Document

from openaec_bouw import kopers


class Bouwnummer(Document):
	def validate(self):
		kopers.reken_bouwnummer(self)
