import frappe
from frappe.model.document import Document
from frappe.utils import getdate


class Gebouwelement(Document):
	def validate(self):
		from openaec_bouw import vastgoed

		self.gebouw = vastgoed.gebouw_van(self.locatie)
		if not self.bedrijf:
			self.bedrijf = vastgoed.bedrijf_van(self.locatie)
		self.vervangen_in = getdate(self.installatiedatum).year + self.levensduur if self.installatiedatum and self.levensduur else None
		if self.status != "Niet meer in het model":
			self.niet_in_model_sinds = None
