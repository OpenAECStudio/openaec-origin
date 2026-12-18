from frappe.model.document import Document

from openaec_bouw import kam


class Afvalafvoer(Document):
	def validate(self):
		kam.reken_afval(self)
