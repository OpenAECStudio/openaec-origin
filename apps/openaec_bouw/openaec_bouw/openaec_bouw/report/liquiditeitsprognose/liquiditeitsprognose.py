"""Liquiditeitsprognose: per week het beginsaldo van de bank, wat er te ontvangen en te betalen is, lonen en vaste
lasten, de btw en het eindsaldo. Het rekenwerk en de uitleg van de bronnen staan in `openaec_bouw.liquiditeit`."""

import frappe
from frappe import _
from frappe.utils import cint, formatdate

from openaec_bouw import liquiditeit


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.company:
		frappe.throw(_("Kies een bedrijf"))
	uit = liquiditeit.voor_bedrijf(filters.company, cint(filters.weken) or liquiditeit.WEKEN, cint(filters.met_concepten))
	rijen = uit["weken"]
	melding = "<br>".join([_("Een benadering om op te sturen: wat over de vervaldatum is, staat in de eerste week."), *uit["opmerkingen"]])
	grafiek = {
		"data": {"labels": [formatdate(r["van"], "d MMM") for r in rijen], "datasets": [{"name": _("Eindsaldo"), "values": [r["eind"] for r in rijen]}]},
		"type": "line",
		"fieldtype": "Currency",
	}
	return kolommen(), rijen, melding, grafiek


def kolommen() -> list[dict]:
	geld = {"fieldtype": "Currency", "width": 150}
	return [
		{"fieldname": "week", "label": _("Week"), "fieldtype": "Data", "width": 90},
		{"fieldname": "van", "label": _("Van"), "fieldtype": "Date", "width": 110},
		{"fieldname": "tot", "label": _("Tot en met"), "fieldtype": "Date", "width": 110},
		{"fieldname": "begin", "label": _("Beginsaldo"), **geld},
		{"fieldname": "ontvangen", "label": _("Te ontvangen"), **geld},
		{"fieldname": "betalen", "label": _("Te betalen"), **geld},
		{"fieldname": "lonen", "label": _("Lonen en vaste lasten"), **geld},
		{"fieldname": "btw", "label": _("Btw"), **geld},
		{"fieldname": "eind", "label": _("Eindsaldo"), **geld},
	]
