from frappe.model.document import Document

from openaec_bouw import website


class Websitevariant(Document):
	def validate(self):
		website.reken_variant(self)
