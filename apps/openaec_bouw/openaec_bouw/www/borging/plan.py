"""/borging/<sleutel>: het borgingsplan voor de kwaliteitsborger, alleen lezen, zonder account. De sleutel verloopt."""

import frappe
from frappe import _

from openaec_bouw import borging

no_cache = 1


def get_context(context):
	context.sleutel = frappe.form_dict.get("sleutel")
	doc = borging.plan_bij_sleutel(context.sleutel)
	context.no_breadcrumbs = True
	if not doc:
		frappe.local.response["http_status_code"] = 404
		context.geen_toegang = True
		context.title = _("Niet gevonden of verlopen")
		return context
	# Zonder account: lezen gaat namens niemand, dus alleen wat deze pagina zelf ophaalt, zonder rechtencontrole.
	context.plan = doc
	context.adres = borging.adres(doc)
	context.momenten = frappe.get_all(
		"Borgingsmoment", filters={"plan": doc.name, "status": ("!=", "Vervallen")},
		fields=["name", "omschrijving", "bouwdeel", "bouwnummer", "status", "gepland", "uitgevoerd", "stoppunt", "akkoord_borger", "eis"],
		order_by="gepland asc",
	)
	bewijs = frappe.get_all("Borgingswaarneming", filters={"parent": ("in", [m.name for m in context.momenten] or [""])},
		fields=["parent", "soort", "omschrijving", "meetwaarde", "eenheid", "voldoet", "datum"], order_by="idx")
	per = {}
	for w in bewijs:
		per.setdefault(w.parent, []).append(w)
	for m in context.momenten:
		m.bewijs = per.get(m.name, [])
	context.afwijkingen = frappe.get_all("Borgingsafwijking", filters={"plan": doc.name},
		fields=["name", "omschrijving", "status", "ernst", "uiterlijk", "herstel"], order_by="creation desc")
	context.title = doc.titel
	return context
