"""Assessment: een toets van buiten of een praktijkproef bij een sollicitant, met scores per competentie.

De scores staan in de tabel Skill Assessment van Frappe HR, dezelfde als in de beoordeling van een gesprek; ingediend
tellen ze mee in de match met het functieprofiel (`werving.match`). Indienen vraagt een uitslag.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from openaec_bouw import werving


class Assessment(Document):
	def validate(self):
		if not self.functie:
			self.functie = werving.functie_van(self.sollicitant)
		gezien = set()
		for r in self.scores:
			if r.skill in gezien:
				frappe.throw(_("Competentie {0} staat twee keer in de scores.").format(r.skill))
			gezien.add(r.skill)
		gegeven = [flt(r.rating) for r in self.scores if flt(r.rating) > 0]
		self.gemiddelde = flt(sum(gegeven) / len(gegeven) * 100, 1) if gegeven else 0

	def before_submit(self):
		if not self.uitslag:
			frappe.throw(_("Vul de uitslag in voordat je het assessment indient."))

	def on_submit(self):
		werving.bijwerken(self.sollicitant)

	def on_cancel(self):
		werving.bijwerken(self.sollicitant)


@frappe.whitelist()
def competenties(functie: str) -> list[str]:
	"""De competenties van de functie, om de scores mee te vullen."""
	frappe.has_permission("Designation", "read", functie, throw=True)
	return werving._profiel(functie)
