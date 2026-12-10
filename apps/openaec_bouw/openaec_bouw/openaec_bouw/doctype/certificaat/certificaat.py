from frappe.model.document import Document

from openaec_bouw import veiligheid


class Certificaat(Document):
	def validate(self):
		veiligheid.reken_certificaat(self)
