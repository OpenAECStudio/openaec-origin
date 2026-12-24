import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from openaec_bouw import goedkeuring


class Goedkeuringsstroom(Document):
	def validate(self):
		if self.soort not in goedkeuring.SOORTEN:
			frappe.throw(_("Een goedkeuringsstroom kan voor: {0}.").format(", ".join(_(s) for s in goedkeuring.SOORTEN)))
		if flt(self.bedrag_tot) and flt(self.bedrag_tot) <= flt(self.bedrag_vanaf):
			frappe.throw(_("Het bedrag tot moet hoger zijn dan het bedrag vanaf."))
		if not self.stappen:
			frappe.throw(_("Een goedkeuringsstroom heeft ten minste één stap."))
		for stap in self.stappen:
			if stap.wie == goedkeuring.VAST and not stap.gebruiker:
				frappe.throw(_("Stap {0}: kies de gebruiker die tekent.").format(stap.idx))
			if stap.wie == goedkeuring.ROL and not stap.rol:
				frappe.throw(_("Stap {0}: kies de rol die tekent.").format(stap.idx))
			if stap.wie != goedkeuring.VAST:
				stap.gebruiker = None
			if stap.wie != goedkeuring.ROL:
				stap.rol = None
			if flt(stap.vanaf_bedrag) < 0:
				frappe.throw(_("Stap {0}: het bedrag kan niet negatief zijn.").format(stap.idx))
