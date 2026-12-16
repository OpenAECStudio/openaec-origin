from frappe.model.document import Document

from openaec_bouw import materieel


class Materieel(Document):
	def validate(self):
		materieel.reken(self)
