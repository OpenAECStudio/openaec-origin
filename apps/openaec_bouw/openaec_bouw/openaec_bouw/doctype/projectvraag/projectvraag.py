from frappe.model.document import Document

from openaec_bouw import projectvragen


class Projectvraag(Document):
	def autoname(self):
		projectvragen.nummer(self)

	def validate(self):
		projectvragen.reken(self)
