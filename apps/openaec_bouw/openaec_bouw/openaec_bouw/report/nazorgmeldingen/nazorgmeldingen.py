"""De meldingen na de oplevering, over alle woningen die de gebruiker mag zien: de plek, de stand, de termijn waar de
melding onder valt, naar wie zij is doorgezet en wanneer het hersteld moet zijn. Het werk doet `nazorg.overzicht`; een
melding openen, doorzetten en oplossen kan vanuit de lijst, ook zonder rechten op de Issues van ERPNext."""

from frappe import _

from openaec_bouw import nazorg


def execute(filters=None):
	kolommen = [
		{"fieldname": "subject", "label": _("Melding"), "fieldtype": "Data", "width": 280},
		{"fieldname": "bouwnummer", "label": _("Bouwnummer"), "fieldtype": "Link", "options": "Bouwnummer", "width": 110},
		{"fieldname": "project", "label": _("Project"), "fieldtype": "Link", "options": "Project", "width": 130},
		{"fieldname": "ruimte", "label": _("Plek in de woning"), "fieldtype": "Data", "width": 120},
		{"fieldname": "stand", "label": _("Stand"), "fieldtype": "Data", "width": 100},
		{"fieldname": "gemeld_op", "label": _("Gemeld op"), "fieldtype": "Date", "width": 100},
		{"fieldname": "termijn", "label": _("Valt onder"), "fieldtype": "Data", "width": 140},
		{"fieldname": "bron", "label": _("Gemeld via"), "fieldtype": "Data", "width": 90},
		{"fieldname": "onderaannemer_naam", "label": _("Doorgezet naar"), "fieldtype": "Data", "width": 160},
		{"fieldname": "herstel_voor", "label": _("Herstel vóór"), "fieldtype": "Date", "width": 100},
		{"fieldname": "te_laat", "label": _("Te laat"), "fieldtype": "Check", "width": 70},
		{"fieldname": "name", "label": _("Nummer"), "fieldtype": "Data", "width": 130},
	]
	rijen = nazorg.overzicht(filters)
	for r in rijen:
		r.stand, r.termijn, r.bron = _(r.stand), _(r.termijn or ""), _(r.bron or "")
	return kolommen, rijen
