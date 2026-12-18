"""Het functiehuis: per functie de sector, cao, functiegroep en schaal, of per medewerker de schaal, trede en het loon
met de periodieken die er nog in zitten (`functiehuis.py`)."""

import frappe
from frappe import _

from openaec_bouw import functiehuis


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if filters.weergave == "Medewerkers":
		kolommen = [
			{"fieldname": "medewerker", "label": _("Medewerker"), "fieldtype": "Link", "options": "Employee", "width": 120},
			{"fieldname": "medewerker_naam", "label": _("Naam"), "fieldtype": "Data", "width": 180},
			{"fieldname": "functie", "label": _("Functie"), "fieldtype": "Link", "options": "Designation", "width": 160},
			{"fieldname": "schaal", "label": _("Schaal"), "fieldtype": "Data", "width": 120},
			{"fieldname": "trede", "label": _("Trede"), "fieldtype": "Data", "width": 70},
			{"fieldname": "max_trede", "label": _("Hoogste trede"), "fieldtype": "Int", "width": 110},
			{"fieldname": "loon_per_maand", "label": _("Maandloon"), "fieldtype": "Currency", "width": 120},
			{"fieldname": "uurloon", "label": _("Uurloon"), "fieldtype": "Currency", "width": 100},
			{"fieldname": "periodiek", "label": _("Periodiek mogelijk"), "fieldtype": "Check", "width": 130},
			{"fieldname": "name", "label": _("Contract"), "fieldtype": "Link", "options": "Arbeidscontract", "width": 140},
		]
		return kolommen, functiehuis.medewerkers(filters.company)
	kolommen = [
		{"fieldname": "sector", "label": _("Sector"), "fieldtype": "Data", "width": 160},
		{"fieldname": "cao", "label": _("Cao"), "fieldtype": "Link", "options": "Cao", "width": 170},
		{"fieldname": "functiegroep", "label": _("Functiegroep"), "fieldtype": "Data", "width": 110},
		{"fieldname": "functie", "label": _("Functie"), "fieldtype": "Link", "options": "Designation", "width": 170},
		{"fieldname": "schaal", "label": _("Salarisschaal"), "fieldtype": "Link", "options": "Employee Grade", "width": 140},
		{"fieldname": "laagste", "label": _("Laagste maandloon"), "fieldtype": "Currency", "width": 140},
		{"fieldname": "hoogste", "label": _("Hoogste maandloon"), "fieldtype": "Currency", "width": 140},
		{"fieldname": "medewerkers", "label": _("Medewerkers"), "fieldtype": "Int", "width": 110},
	]
	return kolommen, functiehuis.functies(filters.company)
