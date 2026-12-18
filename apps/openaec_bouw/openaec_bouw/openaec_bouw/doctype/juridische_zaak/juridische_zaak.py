from frappe.model.document import Document

from openaec_bouw import juridisch


class JuridischeZaak(Document):
	def validate(self):
		juridisch.reken(self)

	def on_update(self):
		juridisch.agenda(self)
