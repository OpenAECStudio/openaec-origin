import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

BEHEER = {"System Manager", "HR Manager", "Accounts Manager"}


class Vervanging(Document):
	"""Wie afwezig is, wijst voor een periode een vervanger aan voor wat op zijn akkoord wacht (`goedkeuring.py`)."""

	def validate(self):
		if self.gebruiker == self.vervanger:
			frappe.throw(_("Kies een ander als vervanger."))
		if getdate(self.afwezig_tot) < getdate(self.afwezig_van):
			frappe.throw(_("De afwezigheid eindigt voor zij begint."))
		# Een vervanger aanwijzen doe je voor jezelf; anders zou iemand zich het tekenrecht van een ander geven.
		if self.gebruiker != frappe.session.user and frappe.session.user != "Administrator" and not BEHEER & set(frappe.get_roles()):
			frappe.throw(_("Je wijst alleen voor jezelf een vervanger aan."), frappe.PermissionError)
