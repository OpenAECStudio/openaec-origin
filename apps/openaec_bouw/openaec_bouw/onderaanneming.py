"""Onderaanneming: wat de Wet ketenaansprakelijkheid van een aannemer vraagt.

Een aannemer is aansprakelijk voor de loonheffingen die zijn onderaannemer niet betaalt. Hij beperkt dat risico met:

- **een verklaring betalingsgedrag** van de Belastingdienst, niet ouder dan drie maanden (`VERKLARING_MAANDEN`);
- **storten op de G-rekening** van de onderaannemer: het loonkostendeel van de factuur (de G-rekening en het
  percentage staan al op de leverancier, het bedrag op de inkoopfactuur);
- **een mandagenregister**: wie er per week op het werk was, met het BSN en het gecontroleerde identiteitsbewijs.

`dossier` zegt per onderaannemer wat er ontbreekt. Een inkoopfactuur van een onderaannemer met een gat in het dossier
krijgt een waarschuwing, geen blokkade: de administrateur beslist. Een verklaring die verloopt, meldt zich vooraf
(`dagelijks`).
"""

import frappe
from frappe import _
from frappe.utils import add_days, add_months, date_diff, flt, getdate, today

VERKLARING_MAANDEN = 3
MELDEN = (14, 7, 0)  # dagen voordat de verklaring verloopt

VELDEN = {
	"Supplier": [
		{"fieldname": "xyz_sectie_onderaanneming", "fieldtype": "Section Break", "label": "Onderaanneming", "insert_after": "xyz_g_percentage", "collapsible": 1},
		{"fieldname": "xyz_onderaannemer", "fieldtype": "Check", "label": "Onderaannemer", "insert_after": "xyz_sectie_onderaanneming", "description": "Aan: voor deze leverancier geldt de ketenaansprakelijkheid. Het dossier wordt bewaakt."},
		{"fieldname": "xyz_loonheffingennummer", "fieldtype": "Data", "label": "Loonheffingennummer", "insert_after": "xyz_onderaannemer"},
		{"fieldname": "xyz_verklaring_betalingsgedrag", "fieldtype": "Date", "label": "Verklaring betalingsgedrag van", "insert_after": "xyz_loonheffingennummer", "description": "De datum op de verklaring van de Belastingdienst. Ze geldt drie maanden."},
		{"fieldname": "xyz_verklaring_bestand", "fieldtype": "Attach", "label": "Verklaring (bestand)", "insert_after": "xyz_verklaring_betalingsgedrag"},
	]
}


def na_migratie() -> None:
	if "erpnext" in frappe.get_installed_apps():
		from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

		create_custom_fields(VELDEN, update=True)


def verklaring_tot(datum):
	"""Tot en met wanneer een verklaring van deze datum geldt."""
	return getdate(add_days(add_months(datum, VERKLARING_MAANDEN), -1)) if datum else None


def dossier(leverancier: str, op=None) -> dict:
	"""Wat er van deze onderaannemer is en wat er ontbreekt. `compleet` als er niets ontbreekt."""
	l = frappe.db.get_value(
		"Supplier",
		leverancier,
		["name", "supplier_name", "xyz_onderaannemer", "xyz_kvk_nummer", "xyz_loonheffingennummer", "xyz_g_rekening_iban", "xyz_g_percentage", "xyz_verklaring_betalingsgedrag"],
		as_dict=True,
	)
	if not l:
		frappe.throw(_("Leverancier {0} bestaat niet").format(leverancier))
	vandaag, tot = getdate(op or today()), verklaring_tot(l.xyz_verklaring_betalingsgedrag)
	ontbreekt = []
	if not tot:
		ontbreekt.append(_("Geen verklaring betalingsgedrag"))
	elif tot < vandaag:
		ontbreekt.append(_("Verklaring betalingsgedrag verlopen op {0}").format(frappe.utils.formatdate(tot)))
	if not l.xyz_g_rekening_iban:
		ontbreekt.append(_("Geen G-rekening"))
	elif not flt(l.xyz_g_percentage):
		ontbreekt.append(_("Geen percentage voor de G-rekening"))
	if not l.xyz_kvk_nummer:
		ontbreekt.append(_("Geen KvK-nummer"))
	if not l.xyz_loonheffingennummer:
		ontbreekt.append(_("Geen loonheffingennummer"))
	return {
		"leverancier": l.name,
		"naam": l.supplier_name,
		"onderaannemer": bool(l.xyz_onderaannemer),
		"verklaring_tot": str(tot) if tot else None,
		"ontbreekt": ontbreekt,
		"compleet": not ontbreekt,
	}


@frappe.whitelist()
def dossier_van(leverancier: str) -> dict:
	frappe.has_permission("Supplier", "read", doc=leverancier, throw=True)
	return dossier(leverancier)


@frappe.whitelist()
def overzicht() -> list[dict]:
	"""Alle onderaannemers met hun dossier; wie iets mist eerst."""
	frappe.has_permission("Supplier", "read", throw=True)
	namen = frappe.get_list("Supplier", filters={"xyz_onderaannemer": 1, "disabled": 0}, pluck="name", limit_page_length=0)
	return sorted((dossier(n) for n in namen), key=lambda d: (d["compleet"], d["naam"]))


def inkoopfactuur(doc, method=None) -> None:
	"""Een factuur van een onderaannemer met een gat in het dossier: een waarschuwing, geen blokkade."""
	if not doc.supplier or not frappe.db.get_value("Supplier", doc.supplier, "xyz_onderaannemer"):
		return
	d = dossier(doc.supplier, doc.posting_date)
	if not d["compleet"]:
		frappe.msgprint(
			_("Onderaannemer {0}: {1}. Zonder compleet dossier ben je aansprakelijk voor zijn loonheffingen.").format(d["naam"], "; ".join(d["ontbreekt"])),
			title=_("Ketenaansprakelijkheid"),
			indicator="orange",
		)


def reken_register(doc) -> None:
	"""De uren en mandagen van de week, en elke dag binnen die week."""
	if not doc.get("regels"):
		frappe.throw(_("Zet er minstens één werknemer met zijn uren op"))
	week = getdate(doc.week_van)
	if week.weekday() != 0:
		frappe.throw(_("Week van hoort een maandag te zijn"))
	for regel in doc.regels:
		if not 0 <= date_diff(regel.datum, week) <= 6:
			frappe.throw(_("Rij {0}: {1} valt buiten de week").format(regel.idx, frappe.utils.formatdate(regel.datum)))
		if flt(regel.uren) <= 0 or flt(regel.uren) > 24:
			frappe.throw(_("Rij {0}: de uren kloppen niet").format(regel.idx))
	doc.uren = sum(flt(r.uren) for r in doc.regels)
	doc.mandagen = flt(doc.uren / 8, 2)


@frappe.whitelist()
def mandagen(project: str, leverancier: str | None = None) -> dict:
	"""De mandagen op een project, per onderaannemer: het register voor de Belastingdienst."""
	frappe.has_permission("Mandagenregister", "read", throw=True)
	filters = {"project": project}
	if leverancier:
		filters["leverancier"] = leverancier
	uit = {}
	for r in frappe.get_list("Mandagenregister", filters=filters, fields=["leverancier", "uren", "mandagen"], limit_page_length=0):
		rij = uit.setdefault(r.leverancier, {"leverancier": r.leverancier, "uren": 0.0, "mandagen": 0.0, "weken": 0})
		rij["uren"] += flt(r.uren)
		rij["mandagen"] += flt(r.mandagen)
		rij["weken"] += 1
	return {"project": project, "onderaannemers": sorted(uit.values(), key=lambda r: r["leverancier"])}


def _administratie() -> list[str]:
	return frappe.get_all("Has Role", filters={"role": "Accounts Manager", "parenttype": "User", "parent": ("not in", frappe.STANDARD_USERS)}, pluck="parent", distinct=True)


def meldingen(op=None) -> int:
	"""Een verklaring die binnen twee weken verloopt of vandaag verloopt: een melding aan de administratie."""
	vandaag, aantal = getdate(op or today()), 0
	for l in frappe.get_all("Supplier", filters={"xyz_onderaannemer": 1, "disabled": 0, "xyz_verklaring_betalingsgedrag": ("is", "set")}, fields=["name", "supplier_name", "xyz_verklaring_betalingsgedrag"]):
		over = date_diff(verklaring_tot(l.xyz_verklaring_betalingsgedrag), vandaag)
		if over not in MELDEN:
			continue
		tekst = (
			_("Verklaring betalingsgedrag van {0} verloopt vandaag").format(l.supplier_name)
			if over == 0
			else _("Verklaring betalingsgedrag van {0} verloopt over {1} dagen").format(l.supplier_name, over)
		)
		for gebruiker in _administratie():
			frappe.get_doc({"doctype": "Notification Log", "for_user": gebruiker, "type": "Alert", "document_type": "Supplier", "document_name": l.name, "subject": tekst}).insert(ignore_permissions=True)
			aantal += 1
	return aantal


def dagelijks() -> None:
	if frappe.db.has_column("Supplier", "xyz_onderaannemer"):
		meldingen()
