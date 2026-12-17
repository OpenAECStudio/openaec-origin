"""/portaal/w/<bouwnummer>: de woning van de koper. Opties kiezen, inrichten, de lijst met wat hij nog moet regelen en
delen met een leverancier, voor zover het bedrijf dat voor het project aan heeft staan."""

import frappe
from frappe import _

from openaec_bouw import intranet, woning

no_cache = 1


def get_context(context):
	bouwnummer = frappe.form_dict.get("bouwnummer")
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = f"/login?redirect-to=/portaal/w/{bouwnummer or ''}"
		raise frappe.Redirect
	context.no_breadcrumbs = True
	try:
		context.update(woning.scherm(bouwnummer))
	except frappe.PermissionError:
		frappe.local.response["http_status_code"] = 404
		context.geen_toegang = True
		context.title = _("Niet gevonden")
		return context
	project = frappe.db.get_value("Project", context.woning.project, ["project_name", "company"], as_dict=True)
	stijl = intranet.huisstijl(project.company) if project.company else None
	context.bedrijf = frappe._dict(company_name=stijl.naam, company_logo=stijl.logo, kleur=stijl.kleur) if stijl else None
	context.project_naam = project.project_name
	context.title = _("Bouwnummer {0}").format(context.woning.nummer)
	context.onderdelen = woning.ONDERDELEN
	context.valuta = frappe.defaults.get_global_default("currency")
	return context
