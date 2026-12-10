from frappe.model.document import Document

from openaec_bouw import keuringen


class Keuring(Document):
	def validate(self):
		keuringen.reken(self)

	def on_update(self):
		keuringen.werk_element_bij(self.element)

	def on_trash(self):
		keuringen.werk_element_bij(self.element, zonder=self.name)
