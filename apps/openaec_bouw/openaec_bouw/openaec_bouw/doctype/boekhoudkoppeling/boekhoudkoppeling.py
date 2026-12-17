from frappe.model.document import Document

from openaec_bouw import boekhoudpakket


class Boekhoudkoppeling(Document):
	def validate(self):
		boekhoudpakket.reken(self)
