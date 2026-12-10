"""/etiketten: een vel met QR-stickers om af te drukken. Het werk doet `openaec_bouw.codes`."""

import frappe

from openaec_bouw import codes

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/etiketten"
		raise frappe.Redirect
	d = frappe.form_dict
	context.no_breadcrumbs = True
	context.soorten = [{"id": k, "titel": v["titel"]} for k, v in codes.SOORTEN.items()]
	context.soort = d.get("soort") if d.get("soort") in codes.SOORTEN else "m"
	context.title = codes.SOORTEN[context.soort]["titel"]
	context.fout = None
	try:
		namen = [n for n in (d.get("namen") or "").split("|") if n]
		context.etiketten = codes.etiketten(context.soort, d.get("bedrijf"), d.get("plek"), namen or None)
	except (frappe.PermissionError, frappe.ValidationError) as fout:
		frappe.clear_messages()
		context.etiketten, context.fout = [], str(fout)
	context.meeste = codes.MEESTE
	return context
