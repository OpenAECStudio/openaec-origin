from frappe.model.document import Document

from openaec_bouw import kam_systeem


class Leveranciersbeoordeling(Document):
	def validate(self):
		kam_systeem.reken_leverancier(self)

	def on_update(self):
		kam_systeem.leverancier_bijgewerkt(self)

	def after_delete(self):
		kam_systeem.leverancier_bijgewerkt(self)
