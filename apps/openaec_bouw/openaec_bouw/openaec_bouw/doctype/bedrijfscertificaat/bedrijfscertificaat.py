from frappe.model.document import Document

from openaec_bouw import kam


class Bedrijfscertificaat(Document):
	def validate(self):
		kam.reken_bedrijfscertificaat(self)
