from frappe.model.document import Document

from openaec_bouw import kam


class Toolbox(Document):
	def validate(self):
		kam.reken_toolbox(self)
