"""/woning/d/<sleutel>: wat een leverancier van de woning van een koper ziet. Alleen bekijken, zonder account."""

import frappe
from frappe import _

from openaec_bouw import woning

no_cache = 1


def get_context(context):
	context.no_breadcrumbs = True
	gegevens = woning.gedeeld(frappe.form_dict.get("sleutel"))
	if not gegevens:
		frappe.local.response["http_status_code"] = 404
		context.geen_toegang = True
		context.title = _("Niet gevonden")
		return context
	woning.bekeken(gegevens.deling.name)
	context.update(gegevens)
	context.onderdelen = woning.ONDERDELEN
	context.title = _("Bouwnummer {0}").format(gegevens.nummer)
	# Een leverancier is geen zoekmachine: de pagina hoort niet in een index.
	context.metatags = {"robots": "noindex, nofollow"}
	return context
