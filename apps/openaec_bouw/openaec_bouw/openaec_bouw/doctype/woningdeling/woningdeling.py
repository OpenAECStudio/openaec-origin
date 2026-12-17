from frappe.model.document import Document


class Woningdeling(Document):
	def validate(self):
		import frappe

		self.project = frappe.db.get_value("Bouwnummer", self.bouwnummer, "project")
