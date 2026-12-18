from frappe.model.document import Document

from openaec_bouw import kam_systeem


class InterneAudit(Document):
	def validate(self):
		kam_systeem.reken_audit(self)

	def on_update(self):
		kam_systeem.audit_bijgewerkt(self)
