from frappe.model.document import Document

from openaec_bouw import onderaanneming


class Mandagenregister(Document):
	def validate(self):
		onderaanneming.reken_register(self)
