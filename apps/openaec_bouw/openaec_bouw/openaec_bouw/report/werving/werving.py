"""Werving: per vacature de sollicitanten met hun status, de match met het functieprofiel, de gesprekken, de uitslag
van het laatste assessment en de open vervolgacties met bij wie ze liggen; de beste match bovenaan. Het werk doet
`werving.overzicht`; een klik op de sollicitant opent hem."""

import frappe
from frappe import _

from openaec_bouw import werving


def execute(filters=None):
	filters = frappe._dict(filters or {})
	rijen = werving.overzicht(bedrijf=filters.company or None, vacature=filters.vacature or None, functie=filters.functie or None, status=filters.status or None)
	for r in rijen:
		r["status_tekst"] = _(r["status"]) if r["status"] else ""
	met_match = [r["match"] for r in rijen if r["match"] is not None]
	samenvatting = [
		{"label": _("Sollicitanten"), "value": len(rijen), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Vacatures"), "value": len({r["vacature"] for r in rijen if r["vacature"]}), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Gemiddelde match"), "value": round(sum(met_match) / len(met_match), 1) if met_match else 0, "datatype": "Percent", "indicator": "Green"},
		{"label": _("Open vervolgacties"), "value": sum(r["open_acties"] for r in rijen), "datatype": "Int", "indicator": "Orange" if any(r["open_acties"] for r in rijen) else "Green"},
	]
	return _kolommen(), rijen, None, None, samenvatting


def _kolommen():
	return [
		{"fieldname": "vacature", "label": _("Vacature"), "fieldtype": "Link", "options": "Job Opening", "width": 200},
		{"fieldname": "functie", "label": _("Functie"), "fieldtype": "Link", "options": "Designation", "width": 170},
		{"fieldname": "sollicitant", "label": _("Sollicitant"), "fieldtype": "Link", "options": "Job Applicant", "width": 190},
		{"fieldname": "naam", "label": _("Naam"), "fieldtype": "Data", "width": 160},
		{"fieldname": "status_tekst", "label": _("Status"), "fieldtype": "Data", "width": 100},
		{"fieldname": "match", "label": _("Match"), "fieldtype": "Percent", "width": 90},
		{"fieldname": "beoordeeld", "label": _("Beoordeeld"), "fieldtype": "Data", "width": 90},
		{"fieldname": "niet_beoordeeld", "label": _("Nog niet beoordeeld"), "fieldtype": "Data", "width": 180},
		{"fieldname": "gesprekken", "label": _("Gesprekken"), "fieldtype": "Int", "width": 90},
		{"fieldname": "laatste_gesprek", "label": _("Laatste gesprek"), "fieldtype": "Date", "width": 110},
		{"fieldname": "volgend_gesprek", "label": _("Volgend gesprek"), "fieldtype": "Date", "width": 110},
		{"fieldname": "assessment", "label": _("Assessment"), "fieldtype": "Data", "width": 170},
		{"fieldname": "open_acties", "label": _("Open acties"), "fieldtype": "Int", "width": 90},
		{"fieldname": "bij_wie", "label": _("Bij wie"), "fieldtype": "Data", "width": 200},
		{"fieldname": "bedrijf", "label": _("Bedrijf"), "fieldtype": "Link", "options": "Company", "width": 170},
	]
