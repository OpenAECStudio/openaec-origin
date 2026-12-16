"""/werkbon en /werkbon/<naam>: de werkbonnen van de monteur op zijn telefoon. Het werk doet `openaec_bouw.service`."""

from urllib.parse import quote

import frappe
from frappe import _

from openaec_bouw import service

no_cache = 1


def get_context(context):
	naam = frappe.form_dict.get("naam")
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=" + quote(f"/werkbon/{naam}" if naam else "/werkbon", safe="")
		raise frappe.Redirect
	context.no_breadcrumbs = True
	context.csrf_token = frappe.sessions.get_csrf_token()
	context.title = _("Werkbonnen")
	context.mag = bool(service.MONTEUR & set(frappe.get_roles()))
	context.bon, context.bonnen = None, []
	if not context.mag:
		frappe.local.response["http_status_code"] = 403
		return context
	if not naam:
		context.bonnen = service.mijn()
		return context
	try:
		doc = service._mijn_bon(naam)
	except (frappe.DoesNotExistError, frappe.PermissionError):
		frappe.clear_messages()
		frappe.local.response["http_status_code"] = 404
		return context
	context.bon = service._kaart(doc)
	context.bon.update({"bevindingen": doc.bevindingen, "begonnen_op": doc.begonnen_op, "open": doc.status in service.OPEN, "uren": doc.uren, "materiaal": [m.as_dict() for m in doc.materiaal], "ondertekenaar": doc.ondertekenaar})
	context.title = _("Werkbon {0}").format(doc.name)
	return context
