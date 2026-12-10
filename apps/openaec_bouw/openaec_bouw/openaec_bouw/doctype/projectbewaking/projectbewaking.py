from frappe.model.document import Document

from openaec_bouw import projectbewaking


class Projectbewaking(Document):
	def validate(self):
		projectbewaking.reken(self)
