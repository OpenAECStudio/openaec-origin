"""/intranet/h/<naam>: één pagina van het handboek, op het intranet waar de bezoeker bij mag."""

import frappe
from frappe import _

from openaec_bouw import handboek, intranet

no_cache = 1


def get_context(context):
	naam = frappe.form_dict.get("naam")
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = f"/login?redirect-to=/intranet/h/{naam or ''}"
		raise frappe.Redirect
	context.no_breadcrumbs = True
	try:
		t = intranet.toegang(frappe.form_dict.get("bedrijf"))
		# Een pagina voor de groep opent op het eigen intranet; een pagina van een ander bedrijf alleen voor wie daar bij mag.
		eigenaar = frappe.db.get_value("Handboekpagina", naam, "bedrijf")
		bedrijf = eigenaar if eigenaar in t.bedrijven and not frappe.form_dict.get("bedrijf") else t.bedrijf
		context.pagina = handboek.pagina(naam, bedrijf)
	except frappe.PermissionError:
		frappe.local.response["http_status_code"] = 404
		context.geen_toegang = True
		context.title = _("Niet gevonden")
		return context
	context.bedrijf = bedrijf
	context.huisstijl = intranet.huisstijl(bedrijf)
	context.csrf_token = frappe.sessions.get_csrf_token()
	context.title = context.pagina.titel
	return context
