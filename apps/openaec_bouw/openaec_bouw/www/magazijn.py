"""/magazijn: de scanner. Een pagina die zich als app op de telefoon laat zetten; het werk doet `openaec_bouw.voorraad`."""

import frappe
from frappe import _

import openaec_bouw
from openaec_bouw import vertaling

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/magazijn"
		raise frappe.Redirect
	context.csrf_token = frappe.sessions.get_csrf_token()
	context.versie = openaec_bouw.__version__
	# De scanner is in het Nederlands geschreven; in een andere taal krijgt hij de vertaling van zijn teksten mee.
	context.teksten = frappe.as_json({t: _(t) for t in vertaling.scanner_teksten() if _(t) != t})
	return context
