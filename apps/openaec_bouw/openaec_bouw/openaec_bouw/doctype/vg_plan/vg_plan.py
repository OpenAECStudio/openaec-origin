from frappe.model.document import Document

from openaec_bouw import kam_systeem


class VGPlan(Document):
	def validate(self):
		kam_systeem.reken_vg_plan(self)
