from frappe.model.document import Document

from openaec_bouw import iso9001


class Contextanalyse(Document):
	def validate(self):
		iso9001.reken_context(self)
