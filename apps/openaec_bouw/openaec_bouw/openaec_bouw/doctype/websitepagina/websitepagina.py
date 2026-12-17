from frappe.model.document import Document

from openaec_bouw import website


class Websitepagina(Document):
	def validate(self):
		website.reken_pagina(self)
