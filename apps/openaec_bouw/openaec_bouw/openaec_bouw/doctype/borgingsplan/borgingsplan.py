from frappe.model.document import Document

from openaec_bouw import borging


class Borgingsplan(Document):
	def validate(self):
		borging.valideer_plan(self)

	def on_update(self):
		borging.bijgewerkt(self)

	def on_trash(self):
		borging.weg(self)
