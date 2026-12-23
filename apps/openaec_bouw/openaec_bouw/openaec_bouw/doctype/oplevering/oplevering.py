from frappe.model.document import Document

from openaec_bouw import oplevering


class Oplevering(Document):
	def validate(self):
		oplevering.reken(self)

	def on_update(self):
		oplevering.na(self)

	def on_trash(self):
		oplevering.weg(self)
