"""/c/<soort>/<naam>: het adres op een QR-sticker. Stuurt door naar het magazijn, de installatie of de ruimte."""

from urllib.parse import quote

import frappe

from openaec_bouw import codes

no_cache = 1


def get_context(context):
	soort, naam = frappe.form_dict.get("soort"), frappe.form_dict.get("naam")
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=" + quote(codes.pad(soort, naam or "") if soort in codes.SOORTEN else "/", safe="")
		raise frappe.Redirect
	doel = codes.doel(soort, naam)
	if doel:
		frappe.local.flags.redirect_location = doel
		raise frappe.Redirect
	frappe.local.response["http_status_code"] = 404
	context.no_breadcrumbs = True
	context.title = frappe._("Onbekende code")
	return context
