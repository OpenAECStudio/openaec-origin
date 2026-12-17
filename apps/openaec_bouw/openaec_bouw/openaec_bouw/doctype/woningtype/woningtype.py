from frappe.model.document import Document

from openaec_bouw import woning


class Woningtype(Document):
	def validate(self):
		woning.reken_type(self)
