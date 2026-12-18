from frappe.model.document import Document

from openaec_bouw import kam_systeem


class CO2Emissie(Document):
	def validate(self):
		kam_systeem.reken_emissie(self)
