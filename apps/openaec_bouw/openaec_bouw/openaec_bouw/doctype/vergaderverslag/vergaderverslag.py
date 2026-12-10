from frappe.model.document import Document

from openaec_bouw import vergaderingen


class Vergaderverslag(Document):
	def validate(self):
		vergaderingen.valideer(self)

	def after_insert(self):
		vergaderingen.meld_koppeling(self)

	def on_update(self):
		vergaderingen.zet_agenda(self)

	def on_trash(self):
		vergaderingen.haal_agenda_weg(self)
