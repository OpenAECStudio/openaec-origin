from frappe.model.document import Document

from openaec_bouw import magazijn


class Telronde(Document):
	def validate(self):
		magazijn.reken_telronde(self)
