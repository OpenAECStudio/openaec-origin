"""Verlofbewaking: per bedrijf de signalen over opbouw, stamgegevens, saldo en aanvragen, met bovenaan hoeveel er
fout staan, hoeveel aandacht vragen en wanneer de laatste opbouw en het laatste verval zijn geboekt. Het werk doet
`verlofbewaking.stand`; een klik op het aantal opent de medewerkers, aanvragen of boekingen waar het om gaat."""

import json

import frappe
from frappe import _

from openaec_bouw import verlofbewaking

KLEUR = {verlofbewaking.FOUT: "Red", verlofbewaking.LET_OP: "Orange", verlofbewaking.IN_ORDE: "Green"}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	stand = verlofbewaking.stand(filters.company or None)
	rijen = sorted(stand["signalen"], key=lambda s: (s.bedrijf, verlofbewaking.ERNST.index(s.ernst)))
	if filters.alleen_aandacht:
		rijen = [r for r in rijen if r.ernst != verlofbewaking.IN_ORDE]
	for r in rijen:
		# Een rij met de sleutel `doctype` ziet het raster aan voor een document en tekent het dan niet.
		r.ernst_code, r.ernst, r.namen, r.soort_record = r.ernst, verlofbewaking.ernst_tekst(r.ernst), json.dumps(r.namen[:500]), r.pop("doctype")
	s = stand["samenvatting"]
	dag = lambda d: frappe.format(d, "Date") if d else _("nog niet")  # noqa: E731
	samenvatting = [
		{"label": _("Fout"), "value": s[verlofbewaking.FOUT], "datatype": "Int", "indicator": "Red" if s[verlofbewaking.FOUT] else "Green"},
		{"label": _("Let op"), "value": s[verlofbewaking.LET_OP], "datatype": "Int", "indicator": "Orange" if s[verlofbewaking.LET_OP] else "Green"},
		{"label": _("In orde"), "value": s[verlofbewaking.IN_ORDE], "datatype": "Int", "indicator": "Green"},
		{"label": _("Laatste opbouw"), "value": dag(s["laatste_opbouw"]), "datatype": "Data", "indicator": "Blue"},
		{"label": _("Laatste verval"), "value": dag(s["laatste_verval"]), "datatype": "Data", "indicator": "Blue"},
	]
	return _kolommen(), rijen, None, None, samenvatting


def _kolommen():
	return [
		{"fieldname": "bedrijf", "label": _("Bedrijf"), "fieldtype": "Link", "options": "Company", "width": 200},
		{"fieldname": "signaal", "label": _("Signaal"), "fieldtype": "Data", "width": 320},
		{"fieldname": "ernst", "label": _("Ernst"), "fieldtype": "Data", "width": 90},
		{"fieldname": "aantal", "label": _("Aantal"), "fieldtype": "Int", "width": 80},
		{"fieldname": "toelichting", "label": _("Toelichting"), "fieldtype": "Data", "width": 620},
		{"fieldname": "ernst_code", "fieldtype": "Data", "hidden": 1},
		{"fieldname": "soort_record", "fieldtype": "Data", "hidden": 1},
		{"fieldname": "namen", "fieldtype": "Data", "hidden": 1},
	]
