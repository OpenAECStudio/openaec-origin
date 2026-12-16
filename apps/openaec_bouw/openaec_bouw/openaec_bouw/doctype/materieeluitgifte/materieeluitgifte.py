from frappe.model.document import Document

from openaec_bouw import materieel


class Materieeluitgifte(Document):
	def validate(self):
		materieel.reken_uitgifte(self)

	def on_update(self):
		materieel.werk_stuk_bij(self.materieel)

	def on_trash(self):
		materieel.werk_stuk_bij(self.materieel, zonder=self.name)
