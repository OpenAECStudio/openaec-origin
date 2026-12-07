from frappe.model.document import Document

from openaec_bouw import borging


class Borgingsafwijking(Document):
	def validate(self):
		borging.valideer_afwijking(self)

	def on_update(self):
		borging.bijgewerkt(self)

	def on_trash(self):
		borging.weg(self)
