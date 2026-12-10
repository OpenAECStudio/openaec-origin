from frappe.model.document import Document

from openaec_bouw import veiligheid


class Incident(Document):
	def validate(self):
		veiligheid.reken_incident(self)
