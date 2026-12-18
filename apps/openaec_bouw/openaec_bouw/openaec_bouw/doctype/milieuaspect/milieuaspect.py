from frappe.model.document import Document

from openaec_bouw import kam_systeem


class Milieuaspect(Document):
	def validate(self):
		kam_systeem.reken_milieuaspect(self)
