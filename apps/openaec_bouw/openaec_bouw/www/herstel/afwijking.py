"""/herstel/<sleutel>: één afwijking voor de onderaannemer, zonder account; hij meldt het herstel met een foto."""

import frappe
from frappe import _

from openaec_bouw import borging

no_cache = 1


def get_context(context):
	context.no_breadcrumbs = True
	context.sleutel = frappe.form_dict.get("sleutel")
	doc = borging.afwijking_bij_sleutel(context.sleutel)
	if not doc:
		frappe.local.response["http_status_code"] = 404
		context.geen_toegang = True
		context.title = _("Niet gevonden of verlopen")
		return context
	context.afwijking = doc
	context.project = frappe.db.get_value("Project", doc.project, "project_name") if doc.project else ""
	context.adres = borging.adres(frappe.get_doc("Borgingsplan", doc.plan))
	context.title = _("Herstel: {0}").format(doc.omschrijving)
	return context
