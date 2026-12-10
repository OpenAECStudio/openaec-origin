"""/materieel/<naam>: een stuk materieel op de telefoon, na het scannen van de sticker. Het werk doet `openaec_bouw.materieel`."""

from urllib.parse import quote

import frappe
from frappe import _

from openaec_bouw import materieel

no_cache = 1


def get_context(context):
	naam = frappe.form_dict.get("naam") or ""
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=" + quote(f"/materieel/{naam}", safe="")
		raise frappe.Redirect
	context.no_breadcrumbs = True
	context.csrf_token = frappe.sessions.get_csrf_token()
	context.mag = bool(materieel.MEENEMEN & set(frappe.get_roles()))
	try:
		context.stuk = materieel.stand(naam) if context.mag else None
	except frappe.DoesNotExistError:
		frappe.clear_messages()
		context.stuk = None
	if not context.stuk:
		frappe.local.response["http_status_code"] = 404 if context.mag else 403
		context.title = _("Materieel")
		return context
	context.title = context.stuk.naam
	# Alle lopende projecten die je mag zien: in een groep staat het materieel van het ene bedrijf op het werk van het andere.
	context.projecten = frappe.get_list("Project", filters={"status": "Open"}, fields=["name", "project_name"], order_by="modified desc", limit_page_length=300)
	return context
