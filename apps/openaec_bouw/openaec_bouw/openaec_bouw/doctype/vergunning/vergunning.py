from frappe.model.document import Document

from openaec_bouw import vergunningen


class Vergunning(Document):
	def validate(self):
		vergunningen.reken(self)

	def on_update(self):
		vergunningen.zet_agenda(self)

	def on_trash(self):
		vergunningen.haal_agenda_weg(self.name)
