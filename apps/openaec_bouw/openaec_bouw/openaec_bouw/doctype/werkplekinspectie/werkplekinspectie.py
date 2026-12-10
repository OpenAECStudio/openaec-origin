from frappe.model.document import Document

from openaec_bouw import veiligheid


class Werkplekinspectie(Document):
	def before_insert(self):
		veiligheid.standaardpunten(self)

	def validate(self):
		veiligheid.reken_inspectie(self)
