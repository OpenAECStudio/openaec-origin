from frappe.model.document import Document

from openaec_bouw import uren


class Kilometerregistratie(Document):
	def validate(self):
		uren.reken_rit(self)
