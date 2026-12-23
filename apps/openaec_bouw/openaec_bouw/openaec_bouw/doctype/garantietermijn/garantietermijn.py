from frappe.model.document import Document

from openaec_bouw import nazorg


class Garantietermijn(Document):
	def validate(self):
		nazorg.reken_termijn(self)
