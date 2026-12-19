"""Afdelingen en het dashboard per afdeling.

Een afdeling is de `Department` van ERPNext, met in de laag de soort (`xyz_soort`: verkoop, uitvoering, financiën …) en
het afdelingshoofd (`xyz_hoofd`). De soort bepaalt wat het dashboard laat zien: het hoofd van verkoop ziet omzet, leads,
verkoopkansen en offertes; het hoofd van uitvoering de lopende werken en de uren; personeelszaken het verloop en de
contracten die aflopen; de directie het geheel. Een afdeling van de holding kijkt naar de hele groep.

`dashboard` rekent de cijfers van één afdeling over een periode uit, met dezelfde periode een jaar eerder ernaast en
de omzet of het belangrijkste getal per maand. De pagina `/desk/afdeling` toont het; zonder keuze opent ze de afdeling
waarvan de gebruiker hoofd is.
"""

import frappe
from frappe import _
from frappe.utils import add_days, add_months, add_years, date_diff, flt, get_first_day, getdate, today

SOORTEN = (
	"Directie", "Verkoop", "Marketing en communicatie", "Calculatie", "Werkvoorbereiding", "Uitvoering", "Engineering",
	"Service", "Inkoop", "Magazijn en logistiek", "Productie", "Financiën en administratie", "Personeelszaken", "KAM",
	"ICT", "Juridische zaken", "Facilitair",
)
# Naam van de afdeling → soort, als die niet is ingevuld (ook de Engelse standaardafdelingen van ERPNext).
NAAM_SOORT = {
	"directie": "Directie", "management": "Directie", "verkoop": "Verkoop", "sales": "Verkoop", "acquisitie": "Verkoop",
	"marketing": "Marketing en communicatie", "calculatie": "Calculatie", "werkvoorbereiding": "Werkvoorbereiding",
	"uitvoering": "Uitvoering", "timmerwerkplaats": "Productie", "projecten": "Uitvoering", "operations": "Uitvoering",
	"constructies": "Engineering", "bouwfysica": "Engineering", "bim": "Engineering", "projectleiding": "Engineering",
	"geotechnisch": "Engineering", "laboratorium": "Engineering", "veldwerk": "Uitvoering", "research": "Engineering",
	"service": "Service", "customer service": "Service", "inkoop": "Inkoop", "purchase": "Inkoop", "magazijn": "Magazijn en logistiek",
	"expeditie": "Magazijn en logistiek", "transport": "Magazijn en logistiek", "dispatch": "Magazijn en logistiek",
	"verhuur": "Verkoop", "zagerij": "Productie", "production": "Productie", "werkplaats": "Productie",
	"administratie": "Financiën en administratie", "financiën": "Financiën en administratie", "accounts": "Financiën en administratie",
	"personeelszaken": "Personeelszaken", "human resources": "Personeelszaken", "kam": "KAM", "kwaliteit": "KAM",
	"quality": "KAM", "ict": "ICT", "juridisch": "Juridische zaken", "legal": "Juridische zaken", "facilitair": "Facilitair",
	# De standaardafdelingen van ERPNext zoals ze in het Nederlands worden aangemaakt.
	"rekeningen": "Financiën en administratie", "inkopen": "Inkoop", "bewerkingen": "Uitvoering", "verzenden": "Magazijn en logistiek",
	"productie": "Productie", "beheer": "Directie", "onderzoek": "Engineering", "wettelijk": "Juridische zaken",
}

VELDEN = {
	"Department": [
		{"fieldname": "xyz_soort", "fieldtype": "Select", "label": "Soort afdeling", "options": "\n" + "\n".join(SOORTEN), "insert_after": "company", "in_list_view": 1, "in_standard_filter": 1,
		 "description": "Bepaalt wat het dashboard van de afdeling laat zien."},
		{"fieldname": "xyz_hoofd", "fieldtype": "Link", "options": "Employee", "label": "Afdelingshoofd", "insert_after": "xyz_soort", "in_list_view": 1},
		{"fieldname": "xyz_hoofd_naam", "fieldtype": "Data", "label": "Naam afdelingshoofd", "insert_after": "xyz_hoofd", "read_only": 1, "fetch_from": "xyz_hoofd.employee_name"},
	],
}


def na_migratie() -> None:
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(VELDEN, update=True)


def soort(afdeling) -> str | None:
	"""De soort van een afdeling: ingevuld, of afgeleid uit de naam."""
	if isinstance(afdeling, str):
		afdeling = frappe.db.get_value("Department", afdeling, ["name", "department_name", "xyz_soort"], as_dict=True)
	if not afdeling:
		return None
	if afdeling.get("xyz_soort"):
		return afdeling.xyz_soort
	naam = (afdeling.department_name or "").lower()
	return next((s for sleutel, s in NAAM_SOORT.items() if sleutel in naam), None)


def mijn_afdeling(gebruiker: str | None = None) -> str | None:
	"""De afdeling waarvan de gebruiker hoofd is, anders zijn eigen afdeling."""
	medewerker = frappe.db.get_value("Employee", {"user_id": gebruiker or frappe.session.user, "status": "Active"}, ["name", "department"], as_dict=True)
	if not medewerker:
		return None
	return frappe.db.get_value("Department", {"xyz_hoofd": medewerker.name, "disabled": 0}, "name") or medewerker.department


# --- cijfers -----------------------------------------------------------------------------------------------------


def _bedrijven(afdeling) -> list[str]:
	"""Een afdeling van de holding kijkt naar de hele groep; anders alleen naar het eigen bedrijf."""
	bedrijf = afdeling.company
	if bedrijf and frappe.db.get_value("Company", bedrijf, "is_group"):
		return [bedrijf] + frappe.get_all("Company", filters={"parent_company": bedrijf}, pluck="name")
	return [bedrijf] if bedrijf else frappe.get_all("Company", pluck="name")


def _som(doctype: str, veld: str, filters: dict) -> float:
	rij = frappe.get_all(doctype, filters=filters, fields=[{"SUM": veld, "as": "totaal"}])
	return flt(rij[0].totaal) if rij else 0.0


def _tel(doctype: str, filters: dict) -> int:
	return frappe.db.count(doctype, filters) if frappe.db.exists("DocType", doctype) else 0


def _omzet(bedrijven: list[str], van, tot) -> float:
	# Ook de concepten: in de demo zijn facturen nog niet geboekt, en het hoofd wil zien wat eraan komt.
	return _som("Sales Invoice", "base_net_total", {"company": ("in", bedrijven), "docstatus": ("<", 2), "is_return": 0, "posting_date": ("between", (van, tot))})


def _per_maand(bedrijven: list[str], doctype: str, veld: str, datumveld: str, tot, extra: dict | None = None, bedrijfveld: str = "company") -> dict:
	"""Twaalf maanden tot en met `tot`, en dezelfde maanden een jaar eerder."""
	labels, nu, vorig = [], [], []
	eerste = get_first_day(add_months(tot, -11))
	for i in range(12):
		begin = add_months(eerste, i)
		eind = add_days(add_months(begin, 1), -1)
		labels.append(frappe.utils.formatdate(begin, "MMM yy"))
		filters = {bedrijfveld: ("in", bedrijven), datumveld: ("between", (begin, eind)), **(extra or {})}
		vorige = {**filters, datumveld: ("between", (add_years(begin, -1), add_years(eind, -1)))}
		if veld == "count":
			nu.append(_tel(doctype, filters))
			vorig.append(_tel(doctype, vorige))
		else:
			nu.append(round(_som(doctype, veld, filters)))
			vorig.append(round(_som(doctype, veld, vorige)))
	return {"labels": labels, "reeksen": [{"name": _("Dit jaar"), "values": nu}, {"name": _("Vorig jaar"), "values": vorig}]}


def _kpi(label: str, waarde, vorig=None, soort: str = "getal", route: str | None = None, hoger_beter: bool | None = True) -> dict:
	return {"label": label, "waarde": waarde, "vorig": vorig, "soort": soort, "route": route, "hoger_beter": hoger_beter}


def _verkoop(bedrijven, van, tot) -> tuple[list, list]:
	jaar_terug = (add_years(van, -1), add_years(tot, -1))
	omzet, omzet_vorig = _omzet(bedrijven, van, tot), _omzet(bedrijven, *jaar_terug)
	leads = _tel("Lead", {"company": ("in", bedrijven), "creation": ("between", (f"{van} 00:00:00", f"{tot} 23:59:59"))})
	leads_vorig = _tel("Lead", {"company": ("in", bedrijven), "creation": ("between", (f"{jaar_terug[0]} 00:00:00", f"{jaar_terug[1]} 23:59:59"))})
	open_kansen = frappe.get_all("Opportunity", filters={"company": ("in", bedrijven), "status": ("in", ["Open", "Replied", "Quotation"])}, fields=["opportunity_amount", "probability"])
	pijplijn = sum(flt(k.opportunity_amount) for k in open_kansen)
	gewogen = sum(flt(k.opportunity_amount) * flt(k.probability) / 100 for k in open_kansen)
	offertes = _som("Quotation", "base_net_total", {"company": ("in", bedrijven), "docstatus": ("<", 2), "status": ("in", ["Draft", "Open", "Replied"])})
	gewonnen = _tel("Quotation", {"company": ("in", bedrijven), "status": "Ordered", "transaction_date": ("between", (van, tot))})
	verloren = _tel("Quotation", {"company": ("in", bedrijven), "status": "Lost", "transaction_date": ("between", (van, tot))})
	orders = _som("Sales Order", "base_net_total", {"company": ("in", bedrijven), "docstatus": 1, "status": ("not in", ["Completed", "Closed", "Cancelled"])})
	kpis = [
		_kpi(_("Omzet"), omzet, omzet_vorig, "bedrag", "/desk/sales-invoice"),
		_kpi(_("Nieuwe leads"), leads, leads_vorig, "getal", "/desk/lead"),
		_kpi(_("Open verkoopkansen"), len(open_kansen), None, "getal", "/desk/opportunity"),
		_kpi(_("Pijplijn (gewogen)"), gewogen, None, "bedrag", "/desk/opportunity", True),
		_kpi(_("Pijplijn (totaal)"), pijplijn, None, "bedrag", "/desk/opportunity"),
		_kpi(_("Offertes uitstaand"), offertes, None, "bedrag", "/desk/quotation"),
		_kpi(_("Scoringskans offertes"), round(100 * gewonnen / (gewonnen + verloren), 1) if gewonnen + verloren else None, None, "procent", "/desk/quotation"),
		_kpi(_("Orderportefeuille"), orders, None, "bedrag", "/desk/sales-order"),
	]
	fasen = frappe.get_all("Opportunity", filters={"company": ("in", bedrijven), "status": ("in", ["Open", "Replied", "Quotation"])}, fields=["sales_stage", {"SUM": "opportunity_amount", "as": "bedrag"}], group_by="sales_stage")
	grafieken = [
		{"titel": _("Omzet per maand"), "type": "bar", **_per_maand(bedrijven, "Sales Invoice", "base_net_total", "posting_date", tot, {"docstatus": ("<", 2), "is_return": 0})},
		{"titel": _("Leads per maand"), "type": "line", **_per_maand(bedrijven, "Lead", "count", "creation", tot)},
		{"titel": _("Pijplijn per fase"), "type": "bar", "labels": [_(f.sales_stage or "Zonder fase") for f in fasen], "reeksen": [{"name": _("Bedrag"), "values": [round(flt(f.bedrag)) for f in fasen]}]},
	]
	return kpis, grafieken


def _calculatie(bedrijven, van, tot) -> tuple[list, list]:
	uitgebracht = _tel("Quotation", {"company": ("in", bedrijven), "transaction_date": ("between", (van, tot)), "docstatus": ("<", 2)})
	waarde = _som("Quotation", "base_net_total", {"company": ("in", bedrijven), "transaction_date": ("between", (van, tot)), "docstatus": ("<", 2)})
	gewonnen = _tel("Quotation", {"company": ("in", bedrijven), "status": "Ordered", "transaction_date": ("between", (van, tot))})
	verloren = _tel("Quotation", {"company": ("in", bedrijven), "status": "Lost", "transaction_date": ("between", (van, tot))})
	kpis = [
		_kpi(_("Offertes uitgebracht"), uitgebracht, None, "getal", "/desk/quotation"),
		_kpi(_("Waarde uitgebracht"), waarde, None, "bedrag", "/desk/quotation"),
		_kpi(_("Gewonnen"), gewonnen, None, "getal", "/desk/quotation"),
		_kpi(_("Scoringskans"), round(100 * gewonnen / (gewonnen + verloren), 1) if gewonnen + verloren else None, None, "procent", "/desk/quotation"),
	]
	return kpis, [{"titel": _("Offertes per maand"), "type": "bar", **_per_maand(bedrijven, "Quotation", "count", "transaction_date", tot, {"docstatus": ("<", 2)})}]


def _uitvoering(bedrijven, van, tot) -> tuple[list, list]:
	lopend = frappe.get_all("Project", filters={"company": ("in", bedrijven), "status": "Open"}, fields=["name", "expected_end_date", "percent_complete"])
	te_laat = [p for p in lopend if p.expected_end_date and getdate(p.expected_end_date) < getdate(today())]
	uren = _som("Weekstaat", "uren", {"bedrijf": ("in", bedrijven), "week_van": ("between", (van, tot))}) if frappe.db.exists("DocType", "Weekstaat") else 0
	incidenten = _tel("Incident", {"bedrijf": ("in", bedrijven), "datum": ("between", (f"{van} 00:00:00", f"{tot} 23:59:59"))})
	opgeleverd = _tel("Project", {"company": ("in", bedrijven), "status": "Completed", "actual_end_date": ("between", (van, tot))})
	kpis = [
		_kpi(_("Lopende werken"), len(lopend), None, "getal", "/desk/project"),
		_kpi(_("Over de einddatum"), len(te_laat), None, "getal", "/desk/project", False),
		_kpi(_("Opgeleverd"), opgeleverd, None, "getal", "/desk/project"),
		_kpi(_("Uren geschreven"), uren, None, "uren", "/desk/weekstaat"),
		_kpi(_("Incidenten"), incidenten, None, "getal", "/desk/incident", False),
	]
	return kpis, [{"titel": _("Uren per maand"), "type": "bar", **_per_maand(bedrijven, "Weekstaat", "uren", "week_van", tot, bedrijfveld="bedrijf")} if frappe.db.exists("DocType", "Weekstaat") else None]


def _inkoop(bedrijven, van, tot) -> tuple[list, list]:
	volume = _som("Purchase Invoice", "base_net_total", {"company": ("in", bedrijven), "docstatus": ("<", 2), "posting_date": ("between", (van, tot))})
	open_orders = _tel("Purchase Order", {"company": ("in", bedrijven), "docstatus": 1, "status": ("in", ["To Receive and Bill", "To Receive"])})
	te_laat = _tel("Purchase Order", {"company": ("in", bedrijven), "docstatus": 1, "status": ("in", ["To Receive and Bill", "To Receive"]), "schedule_date": ("<", today())})
	oordeel = frappe.get_all("Leveranciersbeoordeling", filters={"bedrijf": ("in", bedrijven)}, fields=[{"AVG": "cijfer", "as": "gem"}]) if frappe.db.exists("DocType", "Leveranciersbeoordeling") else []
	kpis = [
		_kpi(_("Inkoopvolume"), volume, None, "bedrag", "/desk/purchase-invoice", None),
		_kpi(_("Open inkooporders"), open_orders, None, "getal", "/desk/purchase-order", None),
		_kpi(_("Te laat geleverd"), te_laat, None, "getal", "/desk/purchase-order", False),
		_kpi(_("Gemiddeld oordeel leveranciers"), round(flt(oordeel[0].gem), 1) if oordeel and oordeel[0].gem else None, None, "cijfer", "/desk/leveranciersbeoordeling"),
	]
	return kpis, [{"titel": _("Inkoop per maand"), "type": "bar", **_per_maand(bedrijven, "Purchase Invoice", "base_net_total", "posting_date", tot, {"docstatus": ("<", 2)})}]


def _financien(bedrijven, van, tot) -> tuple[list, list]:
	debiteuren = _som("Sales Invoice", "outstanding_amount", {"company": ("in", bedrijven), "docstatus": 1, "outstanding_amount": (">", 0)})
	achterstallig = _som("Sales Invoice", "outstanding_amount", {"company": ("in", bedrijven), "docstatus": 1, "outstanding_amount": (">", 0), "due_date": ("<", add_days(today(), -30))})
	crediteuren = _som("Purchase Invoice", "outstanding_amount", {"company": ("in", bedrijven), "docstatus": 1, "outstanding_amount": (">", 0)})
	omzet = _omzet(bedrijven, van, tot)
	dagen = max(1, date_diff(tot, van) + 1)
	kpis = [
		_kpi(_("Omzet"), omzet, _omzet(bedrijven, add_years(van, -1), add_years(tot, -1)), "bedrag", "/desk/sales-invoice"),
		_kpi(_("Debiteuren open"), debiteuren, None, "bedrag", "/desk/sales-invoice", False),
		_kpi(_("Meer dan 30 dagen over tijd"), achterstallig, None, "bedrag", "/desk/sales-invoice", False),
		_kpi(_("Crediteuren open"), crediteuren, None, "bedrag", "/desk/purchase-invoice", None),
		_kpi(_("Dagen debiteuren (DSO)"), round(debiteuren / (omzet / dagen), 0) if omzet else None, None, "dagen", "/desk/sales-invoice", False),
	]
	return kpis, [{"titel": _("Omzet per maand"), "type": "bar", **_per_maand(bedrijven, "Sales Invoice", "base_net_total", "posting_date", tot, {"docstatus": ("<", 2), "is_return": 0})}]


def _personeel(bedrijven, van, tot) -> tuple[list, list]:
	actief = _tel("Employee", {"company": ("in", bedrijven), "status": "Active"})
	instroom = _tel("Employee", {"company": ("in", bedrijven), "date_of_joining": ("between", (van, tot))})
	uitstroom = _tel("Employee", {"company": ("in", bedrijven), "relieving_date": ("between", (van, tot))})
	aflopend = _tel("Arbeidscontract", {"bedrijf": ("in", bedrijven), "status": "Lopend", "tot": ("between", (today(), add_days(today(), 90)))}) if frappe.db.exists("DocType", "Arbeidscontract") else 0
	scores = frappe.get_all("Appraisal", filters={"company": ("in", bedrijven), "end_date": ("between", (add_years(tot, -1), tot))}, fields=[{"AVG": "final_score", "as": "gem"}]) if frappe.db.exists("DocType", "Appraisal") else []
	kpis = [
		_kpi(_("Medewerkers"), actief, None, "getal", "/desk/employee"),
		_kpi(_("Instroom"), instroom, None, "getal", "/desk/employee"),
		_kpi(_("Uitstroom"), uitstroom, None, "getal", "/desk/employee", False),
		_kpi(_("Personeelsverloop"), round(100 * uitstroom / actief, 1) if actief else None, None, "procent", "/desk/employee", False),
		_kpi(_("Contracten die binnen 90 dagen aflopen"), aflopend, None, "getal", "/desk/arbeidscontract", None),
		_kpi(_("Gemiddelde beoordeling"), round(flt(scores[0].gem), 1) if scores and scores[0].gem else None, None, "cijfer", "/desk/appraisal"),
	]
	return kpis, [{"titel": _("Instroom per maand"), "type": "bar", **_per_maand(bedrijven, "Employee", "count", "date_of_joining", tot)}]


def _kam(bedrijven, van, tot) -> tuple[list, list]:
	from openaec_bouw import kam

	kpis = []
	totaal = {}
	for bedrijf in bedrijven:
		for sleutel, waarde in kam.meet(bedrijf, van, tot)["waarden"].items():
			if waarde is not None and "(%)" not in sleutel and sleutel != "LTIF":
				totaal[sleutel] = totaal.get(sleutel, 0) + waarde
	for sleutel in ("Ongevallen met verzuim", "Incidenten", "Werkplekinspecties", "Toolboxen", "Open maatregelen", "Interne audits", "Klachten"):
		if sleutel in totaal:
			kpis.append(_kpi(_(sleutel), totaal[sleutel], None, "getal", "/desk/kam", not kam.METINGEN.get(sleutel, False)))
	return kpis, [{"titel": _("Incidenten per maand"), "type": "bar", **_per_maand(bedrijven, "Incident", "count", "datum", tot, bedrijfveld="bedrijf")}] if frappe.db.exists("DocType", "Incident") else []


def _juridisch(bedrijven, van, tot) -> tuple[list, list]:
	if not frappe.db.exists("DocType", "Juridische Zaak"):
		return [], []
	open_ = frappe.get_all("Juridische Zaak", filters={"bedrijf": ("in", bedrijven), "status": ("not in", ["Afgehandeld", "Geschikt"])}, fields=["name", "vordering", "voorziening"])
	zittingen = frappe.db.sql(
		"""select count(*) from `tabZitting` z join `tabJuridische Zaak` j on j.name = z.parent
		where j.bedrijf in %s and z.status = 'Gepland' and z.datum between %s and %s""",
		(tuple(bedrijven), today(), add_days(today(), 90)),
	)[0][0]
	kpis = [
		_kpi(_("Lopende zaken"), len(open_), None, "getal", "/desk/juridische-zaak", False),
		_kpi(_("Zittingen komende 90 dagen"), zittingen, None, "getal", "/desk/juridische-zaak", None),
		_kpi(_("Gevorderd in lopende zaken"), sum(flt(z.vordering) for z in open_), None, "bedrag", "/desk/juridische-zaak", None),
		_kpi(_("Voorzieningen"), sum(flt(z.voorziening) for z in open_), None, "bedrag", "/desk/juridische-zaak", False),
	]
	return kpis, []


def _directie(bedrijven, van, tot) -> tuple[list, list]:
	verkoop, grafieken = _verkoop(bedrijven, van, tot)
	financien, _g = _financien(bedrijven, van, tot)
	personeel, _p = _personeel(bedrijven, van, tot)
	juridisch, _j = _juridisch(bedrijven, van, tot)
	kpis = [verkoop[0], verkoop[1], verkoop[3], financien[1], financien[2], personeel[0], personeel[3], *juridisch[:2]]
	return kpis, grafieken[:2]


PER_SOORT = {
	"Directie": _directie, "Verkoop": _verkoop, "Marketing en communicatie": _verkoop, "Calculatie": _calculatie,
	"Werkvoorbereiding": _inkoop, "Uitvoering": _uitvoering, "Engineering": _uitvoering, "Service": _uitvoering,
	"Inkoop": _inkoop, "Magazijn en logistiek": _inkoop, "Productie": _uitvoering, "Financiën en administratie": _financien,
	"Personeelszaken": _personeel, "KAM": _kam, "Juridische zaken": _juridisch, "ICT": _personeel, "Facilitair": _inkoop,
}


@frappe.whitelist()
def dashboard(afdeling: str | None = None, van: str | None = None, tot: str | None = None) -> dict:
	"""De cijfers van een afdeling over een periode (standaard dit jaar tot vandaag)."""
	frappe.has_permission("Department", "read", throw=True)
	afdeling = afdeling or mijn_afdeling()
	afdelingen = frappe.get_all("Department", filters={"disabled": 0, "is_group": 0}, fields=["name", "department_name", "company"], order_by="company, department_name")
	if not afdeling:
		return {"afdelingen": afdelingen, "afdeling": None}
	doc = frappe.get_doc("Department", afdeling)
	tot = getdate(tot or today())
	van = getdate(van or f"{tot.year}-01-01")
	s = soort(doc) or "Directie"
	bedrijven = _bedrijven(doc)
	kpis, grafieken = PER_SOORT.get(s, _directie)(bedrijven, van, tot)
	mensen = frappe.get_all("Employee", filters={"department": afdeling, "status": "Active"}, fields=["name", "employee_name", "designation", "date_of_joining"], order_by="employee_name")
	zaken, kansen = [], []
	if s in ("Juridische zaken", "Directie") and frappe.db.exists("DocType", "Juridische Zaak") and frappe.has_permission("Juridische Zaak", "read"):
		from openaec_bouw import juridisch

		zaken = [z for z in juridisch.overzicht()["zaken"] if z.bedrijf in bedrijven]
	if s in ("Verkoop", "Marketing en communicatie", "Directie"):
		kansen = frappe.get_all(
			"Opportunity", filters={"company": ("in", bedrijven), "status": ("in", ["Open", "Replied", "Quotation"])},
			fields=["name", "title", "customer_name", "party_name", "sales_stage", "probability", "opportunity_amount", "expected_closing", "company"], order_by="opportunity_amount desc", limit=15,
		)
	return {
		"afdelingen": afdelingen,
		"afdeling": afdeling,
		"naam": doc.department_name,
		"bedrijf": doc.company,
		"bedrijven": bedrijven,
		"soort": s,
		"hoofd": doc.get("xyz_hoofd"),
		"hoofd_naam": doc.get("xyz_hoofd_naam"),
		"van": str(van),
		"tot": str(tot),
		"kpis": kpis,
		"grafieken": [g for g in grafieken if g],
		"mensen": mensen,
		"zaken": zaken,
		"kansen": kansen,
	}
