from frappe.model.document import Document

from openaec_bouw import inhoudingen


class Bankgarantie(Document):
	def validate(self):
		inhoudingen.reken(self)
