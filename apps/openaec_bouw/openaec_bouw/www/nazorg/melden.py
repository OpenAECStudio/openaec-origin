"""/nazorg/<sleutel>: de bewoner meldt zonder account een gebrek bij zijn woning. De pagina toont niets van de woning:
alleen het bedrijf en het formulier."""

import frappe
from frappe import _

from openaec_bouw import intranet, nazorg

no_cache = 1


def get_context(context):
	context.no_breadcrumbs = True
	context.sleutel = frappe.form_dict.get("sleutel")
	bn = nazorg.woning_bij_sleutel(context.sleutel)
	if not bn:
		frappe.local.response["http_status_code"] = 404
		context.geen_toegang = True
		context.title = _("Niet gevonden")
		return context
	bedrijf = frappe.db.get_value("Project", bn.project, "company")
	context.bedrijf = intranet.huisstijl(bedrijf).naam if bedrijf else None
	context.title = _("Een gebrek melden")
	return context
