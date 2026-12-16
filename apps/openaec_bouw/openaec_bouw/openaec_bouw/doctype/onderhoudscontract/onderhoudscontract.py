from frappe.model.document import Document

from openaec_bouw import service


class Onderhoudscontract(Document):
	def validate(self):
		service.reken_contract(self)
