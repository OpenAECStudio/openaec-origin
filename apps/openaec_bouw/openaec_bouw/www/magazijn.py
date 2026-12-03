"""/magazijn: de scanner. Een pagina die zich als app op de telefoon laat zetten; het werk doet `openaec_bouw.voorraad`."""

import frappe

import openaec_bouw

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/magazijn"
		raise frappe.Redirect
	context.csrf_token = frappe.sessions.get_csrf_token()
	context.versie = openaec_bouw.__version__
	return context
