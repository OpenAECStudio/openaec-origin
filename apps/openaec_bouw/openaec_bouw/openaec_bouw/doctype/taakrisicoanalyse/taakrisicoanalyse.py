from frappe.model.document import Document

from openaec_bouw import kam_systeem


class Taakrisicoanalyse(Document):
	def validate(self):
		kam_systeem.reken_tra(self)
