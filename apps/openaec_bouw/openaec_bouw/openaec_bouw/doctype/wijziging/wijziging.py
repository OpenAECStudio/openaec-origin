from frappe.model.document import Document

from openaec_bouw import kopers


class Wijziging(Document):
	def validate(self):
		kopers.reken_wijziging(self)

	def on_update(self):
		kopers.na_wijziging(self)

	def on_trash(self):
		kopers.wijziging_weg(self)
