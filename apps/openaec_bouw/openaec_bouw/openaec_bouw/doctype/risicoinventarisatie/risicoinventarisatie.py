from frappe.model.document import Document

from openaec_bouw import kam


class Risicoinventarisatie(Document):
	def validate(self):
		kam.reken_rie(self)
