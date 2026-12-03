"""/intranet: het intranet van het bedrijf van de ingelogde medewerker; wie meer mag zien, kiest met ?bedrijf=."""

import frappe
from frappe import _

from openaec_bouw import intranet

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/intranet"
		raise frappe.Redirect
	context.no_breadcrumbs = True
	try:
		t = intranet.toegang(frappe.form_dict.get("bedrijf"))
	except frappe.PermissionError:
		frappe.local.response["http_status_code"] = 403
		context.geen_toegang = True
		context.title = _("Intranet")
		return context
	context.update(intranet.gegevens(t))
	context.title = _("Intranet {0}").format(context.huisstijl.naam)
	return context
