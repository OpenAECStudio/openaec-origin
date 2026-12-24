import frappe
from frappe import _
from frappe.model.document import Document


class Goedkeuringsbesluit(Document):
	"""Eén regel in het spoor van een goedkeuring. Alleen `goedkeuring.schrijf_spoor` maakt haar; daarna verandert zij
	niet meer, wie het ook probeert en langs welke weg."""

	def before_insert(self):
		if not self.flags.xyz_goedkeuring:
			frappe.throw(_("Een besluit in het spoor komt alleen van de goedkeuring zelf."), frappe.PermissionError)

	def validate(self):
		if not self.is_new():
			frappe.throw(_("Het spoor van een goedkeuring is niet te wijzigen."), frappe.PermissionError)

	def on_trash(self):
		if not self.flags.xyz_goedkeuring:
			frappe.throw(_("Het spoor van een goedkeuring is niet te verwijderen."), frappe.PermissionError)
