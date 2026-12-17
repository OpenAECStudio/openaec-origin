from frappe.model.document import Document

from openaec_bouw import loonkoppeling


class Loonaanlevering(Document):
	def validate(self):
		loonkoppeling.reken(self)
