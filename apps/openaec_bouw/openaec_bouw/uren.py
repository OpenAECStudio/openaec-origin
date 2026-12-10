"""Uren en weekstaat: een week per medewerker, indienen, goedkeuren en doorbelasten.

Een `Weekstaat` is één week van één medewerker: per regel een project en een activiteit, met de uren van maandag tot
en met zondag. Naast wat er gewerkt is, staat wat het rooster van het arbeidscontract vraagt, het goedgekeurde verlof
en de vrije dagen; het verschil laat zien of de week klopt.

- **Indienen** doet de medewerker; zijn leidinggevende (of, zonder leidinggevende, personeelszaken) krijgt een melding.
- **Goedkeuren** zet de uren in een urenstaat van ERPNext (`Timesheet`), ingediend. Daar rekent alles al mee: de kosten
  van het project, de projectbewaking, de opbouw van verlof per gewerkt uur en de factuur. De weekstaat is dus de
  invoer en de goedkeuring; de boekhouding van de uren blijft die van ERPNext.
- **Afkeuren** vraagt een reden; de medewerker past aan en dient opnieuw in.
- **Heropenen** van een goedgekeurde week annuleert de urenstaat, zolang er niets van gefactureerd is.
- **Doorbelasten**: een regel met het vinkje gaat als factureerbaar uur de urenstaat in, tegen het tarief van de
  activiteit. `door_te_belasten` zegt per project wat er nog open staat; `factuur` zet het op een conceptfactuur.

**Kilometers en onkosten** horen bij de week: de ritten en de onkosten van de medewerker in die week staan op de
weekstaat, met wat er te vergoeden is, en gaan mee met indienen, goedkeuren en afkeuren. Ze komen uit de
`Kilometerregistratie` en de `Onkosten`; op een site die de kilometers via de reisaanvraag van de maand boekt
(instelling `km-via-reisaanvraag`, zoals het scherm van Y en Z dat doen) uit de ritten van die reisaanvraag, en
declaraties van Frappe HR tellen mee. De weekstaat telt ze op; hij boekt ze niet opnieuw.

**Klaarzetten** kan vanzelf (`maak_weken`, elke dag): het bedrijf kiest in de bedrijfsinstellingen *Elke week* of
*Alleen als ingepland*, en per medewerker is daarvan af te wijken. Bij *Elke week* krijgt wie een nuluren- of
oproepcontract heeft alleen een week als hij is ingepland. Ingepland is: een planitem van het scherm van Z, een
dienst van Frappe HR of een toegewezen taak met een datum in die week (`ingepland`). Een klaargezette week begint met
de regels uit de planning, anders met die van de vorige week.

Wie op maandag over de week ervoor niets heeft ingediend, krijgt een herinnering (`herinner`); alleen in een bedrijf
dat de weekstaat gebruikt.
"""

from datetime import datetime, timedelta

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, get_datetime, getdate, now_datetime, time_diff_in_hours, today

from openaec_bouw import mogelijkheden, personeel

PAD = "personeel/uren"
DAGEN = ("ma", "di", "wo", "do", "vr", "za", "zo")
# Wie alle weekstaten ziet; een ander ziet de eigen weken en die van wie aan hem rapporteert.
RUIM = ("HR User", "HR Manager", "Projects Manager", "System Manager")
BEGIN = 7  # het uur waarop de dag in de urenstaat begint
KEUZES = ("Niet automatisch", "Elke week", "Alleen als ingepland")
KM_TARIEF = 0.23  # als de instelling `km-tarief` leeg is

VELDEN = {
	"Employee": [
		{
			"fieldname": "xyz_weekstaat",
			"fieldtype": "Select",
			"label": "Weekstaat klaarzetten",
			"options": "\n" + "\n".join(KEUZES),
			"insert_after": "xyz_cao",
			"description": "Leeg: zoals het bedrijf het heeft ingesteld. Alleen als ingepland is voor oproepkrachten.",
		},
	]
}


def na_migratie() -> None:
	if "erpnext" in frappe.get_installed_apps():
		from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

		create_custom_fields(VELDEN, update=True)


def maandag(datum=None):
	dag = getdate(datum or today())
	return dag - timedelta(days=dag.weekday())


# --- Wie mag wat ------------------------------------------------------------------------------------------------


def _ruim(gebruiker: str) -> bool:
	return gebruiker == "Administrator" or bool(set(RUIM) & set(frappe.get_roles(gebruiker)))


def medewerker_van(gebruiker: str | None = None) -> str | None:
	return frappe.db.get_value("Employee", {"user_id": gebruiker or frappe.session.user, "status": "Active"}, "name")


def _eigen_en_team(gebruiker: str) -> list[str]:
	eigen = medewerker_van(gebruiker)
	if not eigen:
		return []
	return [eigen, *frappe.get_all("Employee", filters={"reports_to": eigen}, pluck="name")]


def query(user: str | None = None) -> str:
	gebruiker = user or frappe.session.user
	if _ruim(gebruiker):
		return ""
	namen = _eigen_en_team(gebruiker)
	if not namen:
		return "1 = 0"
	return "`tabWeekstaat`.medewerker in ({})".format(", ".join(frappe.db.escape(n) for n in namen))


def has_permission(doc, ptype=None, user=None) -> bool:
	gebruiker = user or frappe.session.user
	if _ruim(gebruiker) or not doc.get("medewerker"):
		return True
	eigen = medewerker_van(gebruiker)
	if doc.medewerker == eigen:
		return True
	# De week van iemand uit het team: lezen, niet wijzigen. Beoordelen gaat met de knoppen.
	return ptype in ("read", "print") and doc.medewerker in _eigen_en_team(gebruiker)


def beoordelaars(medewerker: str) -> list[str]:
	"""Wie de week beoordeelt: de leidinggevende, en zonder leidinggevende personeelszaken."""
	chef = frappe.db.get_value("Employee", medewerker, "reports_to")
	gebruiker = frappe.db.get_value("Employee", chef, "user_id") if chef else None
	if gebruiker:
		return [gebruiker]
	return frappe.get_all("Has Role", filters={"role": "HR Manager", "parenttype": "User", "parent": ("not in", frappe.STANDARD_USERS)}, pluck="parent", distinct=True)


def mag_beoordelen(doc, gebruiker: str | None = None) -> bool:
	gebruiker = gebruiker or frappe.session.user
	rollen = set(frappe.get_roles(gebruiker))
	if gebruiker == "Administrator" or rollen & {"HR Manager", "System Manager"}:
		return True
	eigen = medewerker_van(gebruiker)
	# Niemand keurt zijn eigen week goed.
	if doc.medewerker == eigen:
		return False
	return "Projects Manager" in rollen or (bool(eigen) and frappe.db.get_value("Employee", doc.medewerker, "reports_to") == eigen)


# --- De week ----------------------------------------------------------------------------------------------------


def rooster(medewerker: str, week_van) -> frappe._dict:
	"""Wat de week volgens het contract vraagt, wat daarvan op een vrije dag valt en het goedgekeurde verlof."""
	begin = maandag(week_van)
	eind = begin + timedelta(days=6)
	contracturen = vrij = 0.0
	for n in range(7):
		dag = begin + timedelta(days=n)
		contract = personeel.contract_op(medewerker, dag)
		uren = personeel.uren_op_dag(contract, dag) if contract else 0.0
		contracturen += uren
		if uren and personeel.vrij_op(medewerker, dag):
			vrij += uren
	verlof = 0.0
	velden = ["name", "from_date", "to_date", "half_day"] + (["xyz_uren"] if frappe.db.has_column("Leave Application", "xyz_uren") else [])
	for a in frappe.get_all("Leave Application", filters={"employee": medewerker, "docstatus": 1, "status": "Approved", "from_date": ("<=", eind), "to_date": (">=", begin)}, fields=velden):
		binnen = getdate(a.from_date) >= begin and getdate(a.to_date) <= eind
		if binnen and flt(a.get("xyz_uren")):
			verlof += flt(a.xyz_uren)
			continue
		uren = personeel.uren_voor_aanvraag(medewerker, max(getdate(a.from_date), begin), min(getdate(a.to_date), eind))
		verlof += uren / 2 if a.half_day and a.from_date == a.to_date else uren
	return frappe._dict(contracturen=flt(contracturen, 2), feestdagen=flt(vrij, 2), verlof=flt(verlof, 2))


def _elders(medewerker: str, begin, zonder: str | None) -> float:
	rij = frappe.db.sql(
		"""select coalesce(sum(d.hours), 0) from `tabTimesheet Detail` d join `tabTimesheet` t on t.name = d.parent
		where t.employee = %s and t.docstatus < 2 and t.name != %s and date(d.from_time) between %s and %s""",
		(medewerker, zonder or "", begin, begin + timedelta(days=6)),
	)
	return flt(rij[0][0], 2)


def reken(doc) -> None:
	"""Bij het opslaan: de week op maandag, de totalen en het verschil met het rooster."""
	doc.week_van = maandag(doc.week_van)
	jaar, week, _dag = doc.week_van.isocalendar()
	doc.week = f"{jaar}-{week:02d}"
	if frappe.db.exists("Weekstaat", {"medewerker": doc.medewerker, "week_van": doc.week_van, "name": ("!=", doc.name or "")}):
		frappe.throw(_("Van deze medewerker is er al een weekstaat van week {0}.").format(doc.week))
	if doc.is_new():
		doc.status = "Concept"
	elif not doc.flags.stap:
		vorig = frappe.db.get_value("Weekstaat", doc.name, "status")
		if vorig in ("Ingediend", "Goedgekeurd"):
			frappe.throw(_("Een ingediende weekstaat verandert niet meer; laat hem afkeuren of heropenen."))
		doc.status = vorig
	per_dag = dict.fromkeys(DAGEN, 0.0)
	for regel in doc.get("regels") or []:
		for dag in DAGEN:
			uren = flt(regel.get(dag))
			if uren < 0:
				frappe.throw(_("Regel {0}: uren kunnen niet negatief zijn.").format(regel.idx))
			per_dag[dag] += uren
		regel.totaal = sum(flt(regel.get(dag)) for dag in DAGEN)
	if max(per_dag.values()) > 24:
		frappe.throw(_("Op één dag staan meer dan 24 uur."))
	doc.uren = sum(per_dag.values())
	doc.doorbelastbaar = sum(r.totaal for r in doc.get("regels") or [] if r.doorbelasten)
	r = rooster(doc.medewerker, doc.week_van)
	doc.contracturen, doc.verlof, doc.feestdagen = r.contracturen, r.verlof, r.feestdagen
	doc.verschil = flt(doc.uren + doc.verlof + doc.feestdagen - doc.contracturen, 2)
	doc.elders = _elders(doc.medewerker, doc.week_van, doc.urenstaat)
	v = vergoedingen(doc.medewerker, doc.week_van)
	doc.kilometers, doc.kilometervergoeding, doc.onkosten = v.kilometers, v.kilometervergoeding, v.onkosten
	doc.vergoeding = flt(v.kilometervergoeding + v.onkosten, 2)


def bij_verwijderen(doc) -> None:
	if doc.status == "Goedgekeurd":
		frappe.throw(_("Een goedgekeurde weekstaat is niet te verwijderen; heropen hem eerst."))


@frappe.whitelist()
def voorstel(medewerker: str | None = None, week_van: str | None = None) -> dict:
	"""Voor een nieuwe weekstaat: de medewerker van de gebruiker, de eerste week zonder weekstaat en de regels van de
	vorige week (zonder uren)."""
	frappe.has_permission("Weekstaat", "create", throw=True)
	medewerker = medewerker or medewerker_van()
	if not medewerker:
		return {}
	vorige = frappe.get_all("Weekstaat", filters={"medewerker": medewerker}, fields=["name", "week_van"], order_by="week_van desc", limit=1)
	if vorige and not frappe.get_doc("Weekstaat", vorige[0].name).has_permission("read"):
		frappe.throw(_("Je mag de weekstaten van deze medewerker niet zien."), frappe.PermissionError)
	begin = maandag(week_van) if week_van else (min(vorige[0].week_van + timedelta(days=7), maandag()) if vorige else maandag())
	regels = []
	if vorige:
		regels = frappe.get_all("Weekstaat Regel", filters={"parent": vorige[0].name, "parenttype": "Weekstaat"}, fields=["project", "taak", "activiteit", "doorbelasten"], order_by="idx")
	return {"medewerker": medewerker, "week_van": str(begin), "regels": regels}


# --- Kilometers en onkosten -------------------------------------------------------------------------------------


def km_via_reisaanvraag() -> bool:
	"""Of deze site de kilometers in de reisaanvraag van de maand boekt (Frappe HR en de keuze van de beheerder)."""
	if "hrms" not in frappe.get_installed_apps() or not frappe.db.has_column("Travel Itinerary", "xyz_afstand"):
		return False
	return str(frappe.db.get_value("Instelling", "km-via-reisaanvraag", "setting_value") or "").strip().lower() in ("1", "true", "ja")


def km_tarief() -> float:
	return flt(frappe.db.get_value("Instelling", "km-tarief", "setting_value")) or KM_TARIEF


def reken_rit(doc) -> None:
	"""Een rit zonder tarief of bedrag krijgt ze: het tarief van de instelling, een retour telt dubbel."""
	if not flt(doc.tarief_per_km):
		doc.tarief_per_km = km_tarief()
	if not flt(doc.bedrag) and flt(doc.kilometers):
		doc.bedrag = flt(flt(doc.kilometers) * (2 if cint(doc.retour) else 1) * flt(doc.tarief_per_km), 2)


def vergoedingen(medewerker: str, week_van) -> frappe._dict:
	"""De ritten en onkosten van een medewerker in een week, uit elke bron die de site gebruikt."""
	begin = maandag(week_van)
	eind = begin + timedelta(days=6)
	ritten, kosten = [], []
	for r in frappe.get_all(
		"Kilometerregistratie",
		filters={"employee": medewerker, "datum": ("between", (begin, eind)), "status": ("!=", "Afgewezen")},
		fields=["name", "datum", "van", "naar", "kilometers", "retour", "tarief_per_km", "bedrag", "project", "status"],
		order_by="datum",
	):
		# Het bedrag is leidend: daaruit volgen de kilometers, ook als de rit een retour is.
		km = flt(r.bedrag) / flt(r.tarief_per_km) if flt(r.bedrag) and flt(r.tarief_per_km) else flt(r.kilometers) * (2 if r.retour else 1)
		ritten.append(frappe._dict(doctype="Kilometerregistratie", name=r.name, datum=r.datum, omschrijving=f"{r.van or ''} – {r.naar or ''}", kilometers=flt(km, 1), bedrag=flt(r.bedrag), project=r.project, status=r.status))
	reis = km_via_reisaanvraag()
	if reis:
		for r in frappe.db.sql(
			"""select t.name, i.departure_date, i.travel_from, i.travel_to, i.xyz_afstand, i.xyz_reiskosten, t.docstatus
			from `tabTravel Itinerary` i join `tabTravel Request` t on t.name = i.parent and i.parenttype = 'Travel Request'
			where t.employee = %s and t.docstatus < 2 and date(i.departure_date) between %s and %s order by i.departure_date""",
			(medewerker, begin, eind),
			as_dict=True,
		):
			ritten.append(
				frappe._dict(doctype="Travel Request", name=r.name, datum=getdate(r.departure_date), omschrijving=f"{r.travel_from or ''} – {r.travel_to or ''}", kilometers=flt(r.xyz_afstand), bedrag=flt(r.xyz_reiskosten), project=None, status="Ingediend" if r.docstatus else "Concept")
			)
	for r in frappe.get_all(
		"Onkosten",
		filters={"employee": medewerker, "datum": ("between", (begin, eind)), "status": ("!=", "Afgewezen")},
		fields=["name", "datum", "soort", "omschrijving", "bedrag", "project", "status"],
		order_by="datum",
	):
		kosten.append(frappe._dict(doctype="Onkosten", name=r.name, datum=r.datum, omschrijving=" – ".join(x for x in (r.soort, r.omschrijving) if x), bedrag=flt(r.bedrag), project=r.project, status=r.status))
	if "hrms" in frappe.get_installed_apps():
		# Declaraties van Frappe HR. De reiskosten van de reisaanvraag staan hierboven al.
		for r in frappe.db.sql(
			"""select c.name, d.expense_date, d.expense_type, d.amount, d.project, c.docstatus, c.approval_status
			from `tabExpense Claim Detail` d join `tabExpense Claim` c on c.name = d.parent
			where c.employee = %s and c.docstatus < 2 and c.approval_status != 'Rejected' and d.expense_date between %s and %s order by d.expense_date""",
			(medewerker, begin, eind),
			as_dict=True,
		):
			if reis and r.expense_type == "Travel":
				continue
			kosten.append(frappe._dict(doctype="Expense Claim", name=r.name, datum=r.expense_date, omschrijving=r.expense_type, bedrag=flt(r.amount), project=r.project, status="Goedgekeurd" if r.docstatus else "Concept"))
	return frappe._dict(
		ritten=ritten,
		kosten=kosten,
		kilometers=flt(sum(r.kilometers for r in ritten), 1),
		kilometervergoeding=flt(sum(r.bedrag for r in ritten), 2),
		onkosten=flt(sum(r.bedrag for r in kosten), 2),
		via_reisaanvraag=reis,
		tarief=km_tarief(),
	)


@frappe.whitelist()
def bij_week(naam: str) -> dict:
	"""De ritten en onkosten van de week, voor het formulier."""
	doc = frappe.get_doc("Weekstaat", naam)
	doc.check_permission("read")
	return vergoedingen(doc.medewerker, doc.week_van)


def _zet_vergoedingen(doc, van: tuple, naar: str) -> None:
	"""De ritten en onkosten van de week gaan mee met de week. Reisaanvragen en declaraties van Frappe HR hebben hun
	eigen goedkeuring en blijven zoals ze zijn."""
	eind = doc.week_van + timedelta(days=6)
	waarden = {"status": naar, "goedgekeurd_door": frappe.session.user if naar == "Goedgekeurd" else None, "goedgekeurd_op": now_datetime() if naar == "Goedgekeurd" else None}
	for doctype in ("Kilometerregistratie", "Onkosten"):
		for naam in frappe.get_all(doctype, filters={"employee": doc.medewerker, "datum": ("between", (doc.week_van, eind)), "status": ("in", van)}, pluck="name"):
			frappe.db.set_value(doctype, naam, waarden)


# --- Klaarzetten ------------------------------------------------------------------------------------------------


def wijze(medewerker, datum=None) -> str:
	"""Hoe de weekstaat van deze medewerker klaargezet wordt: zijn eigen keuze, anders die van het bedrijf. Bij
	*Elke week* krijgt een nuluren- of oproepcontract *Alleen als ingepland*."""
	eigen = medewerker.get("xyz_weekstaat")
	if eigen in KEUZES:
		return eigen
	bedrijf = frappe.db.get_value("Bedrijfsinstellingen", medewerker.company, "weekstaat_maken") or KEUZES[0]
	if bedrijf == "Elke week":
		contract = personeel.contract_op(medewerker.name, datum or today())
		if contract and contract.soort in personeel.ZONDER_ROOSTER:
			return "Alleen als ingepland"
	return bedrijf if bedrijf in KEUZES else KEUZES[0]


def _werkdagen(medewerker: str, begin, van, tot) -> list[int]:
	"""De dagen van de week (0 = maandag) tussen twee datums waarop gewerkt wordt: volgens het rooster, anders
	maandag tot en met vrijdag."""
	uit = []
	for n in range(7):
		dag = begin + timedelta(days=n)
		if dag < getdate(van) or dag > getdate(tot):
			continue
		contract = personeel.contract_op(medewerker, dag)
		rooster_ = contract and contract.soort not in personeel.ZONDER_ROOSTER and contract.werkpatroon
		if (personeel.uren_op_dag(contract, dag) > 0) if rooster_ else n < 5:
			uit.append(n)
	return uit


def ingepland(medewerker: str, week_van) -> list[dict]:
	"""Waar de medewerker in een week is ingepland: per project (en taak) de uren per dag, voor zover de planning
	uren kent. Een lege lijst: niet ingepland."""
	begin = maandag(week_van)
	eind = begin + timedelta(days=6)
	regels: dict[tuple, dict] = {}

	def zet(project, taak, dagen, uren_per_dag):
		regel = regels.setdefault((project or "", taak or ""), {"project": project, "taak": taak})
		for n in dagen:
			regel[DAGEN[n]] = flt(regel.get(DAGEN[n])) + flt(uren_per_dag)

	# De planning van het scherm van Z: een planitem per medewerker of per ploeg.
	if frappe.db.table_exists("Zapp Planitem"):
		for p in frappe.db.sql(
			"""select distinct p.name, p.project, p.date_from, coalesce(p.date_to, p.date_from) as date_to, p.hours_per_day from `tabZapp Planitem` p
			left join `tabZapp Planitem Medewerker` m on m.parent = p.name
			where (p.employee = %s or m.employee = %s) and p.date_from <= %s and coalesce(p.date_to, p.date_from) >= %s""",
			(medewerker, medewerker, eind, begin),
			as_dict=True,
		):
			zet(p.project, None, _werkdagen(medewerker, begin, p.date_from, p.date_to), flt(p.hours_per_day) or 8)
	# Een dienst van Frappe HR.
	if frappe.db.table_exists("Shift Assignment"):
		for d in frappe.get_all(
			"Shift Assignment",
			filters={"employee": medewerker, "docstatus": 1, "status": "Active", "start_date": ("<=", eind)},
			or_filters=[["end_date", "is", "not set"], ["end_date", ">=", begin]],
			fields=["shift_type", "start_date", "end_date"],
		):
			tijden = frappe.db.get_value("Shift Type", d.shift_type, ["start_time", "end_time"]) if d.shift_type else None
			duur = time_diff_in_hours(tijden[1], tijden[0]) if tijden and tijden[0] and tijden[1] else 8
			zet(None, None, _werkdagen(medewerker, begin, d.start_date, d.end_date or eind), duur if 0 < duur <= 24 else 8)
	# Een toegewezen taak met een datum in de week: wel waar, niet hoeveel uur.
	gebruiker = frappe.db.get_value("Employee", medewerker, "user_id")
	if gebruiker:
		taken = frappe.get_all("ToDo", filters={"reference_type": "Task", "allocated_to": gebruiker, "status": "Open"}, pluck="reference_name")
		for t in frappe.get_all(
			"Task",
			filters={"name": ("in", taken or [""]), "status": ("not in", ("Completed", "Cancelled", "Template")), "exp_start_date": ("<=", eind), "exp_end_date": (">=", begin)},
			fields=["name", "project"],
		):
			regels.setdefault((t.project or "", t.name), {"project": t.project, "taak": t.name})
	return list(regels.values())


def _activiteit(medewerker: str, bedrijf: str, project: str | None) -> str | None:
	"""De activiteit voor een regel uit de planning: wat de medewerker het laatst op dat project schreef, dan wat hij
	het laatst schreef, dan de keuze van het bedrijf."""
	for filters in ({"project": project}, {}) if project else ({},):
		rij = frappe.db.sql(
			"""select r.activiteit from `tabWeekstaat Regel` r join `tabWeekstaat` w on w.name = r.parent
			where w.medewerker = %(mw)s {} order by w.week_van desc, r.idx limit 1""".format("and r.project = %(project)s" if filters else ""),
			{"mw": medewerker, **filters},
		)
		if rij:
			return rij[0][0]
	return frappe.db.get_value("Bedrijfsinstellingen", bedrijf, "weekstaat_activiteit") or frappe.db.get_value("Activity Type", {"disabled": 0}, "name")


def maak_weken(week_van=None, bedrijf: str | None = None) -> dict:
	"""Zet de weekstaat van een week klaar voor wie dat vanzelf krijgt. Opnieuw draaien maakt niets dubbel: wie later
	in de week wordt ingepland, krijgt zijn week dan."""
	begin = maandag(week_van)
	velden = ["name", "employee_name", "company", "user_id"] + (["xyz_weekstaat"] if frappe.db.has_column("Employee", "xyz_weekstaat") else [])
	filters = {"status": "Active", **({"company": bedrijf} if bedrijf else {})}
	al = set(frappe.get_all("Weekstaat", filters={"week_van": begin}, pluck="medewerker"))
	uit = {"gemaakt": 0, "niet_ingepland": 0}
	for mw in frappe.get_all("Employee", filters=filters, fields=velden):
		if mw.name in al or not mogelijkheden.staat_aan(PAD, mw.company):
			continue
		keuze = wijze(mw, begin)
		if keuze == "Niet automatisch":
			continue
		plan = ingepland(mw.name, begin)
		if keuze == "Alleen als ingepland" and not plan:
			uit["niet_ingepland"] += 1
			continue
		if plan:
			regels = [{**regel, "activiteit": _activiteit(mw.name, mw.company, regel.get("project"))} for regel in plan]
		else:
			regels = voorstel_regels(mw.name)
		doc = frappe.get_doc({"doctype": "Weekstaat", "medewerker": mw.name, "week_van": begin, "klaargezet": 1, "regels": [r for r in regels if r.get("activiteit")]})
		doc.insert(ignore_permissions=True)
		uit["gemaakt"] += 1
		if mw.user_id:
			frappe.get_doc({"doctype": "Notification Log", "for_user": mw.user_id, "type": "Alert", "document_type": "Weekstaat", "document_name": doc.name, "subject": _("Je weekstaat van week {0} staat klaar").format(doc.week)}).insert(ignore_permissions=True)
	return uit


@frappe.whitelist(methods=["POST"])
def klaarzetten(week_van: str | None = None, bedrijf: str | None = None) -> dict:
	"""Met de hand: de weken klaarzetten volgens de instellingen, voor deze of een andere week."""
	frappe.only_for(("HR Manager", "HR User", "System Manager"))
	return maak_weken(week_van, bedrijf)


def voorstel_regels(medewerker: str) -> list[dict]:
	"""De regels van de laatste week van de medewerker, zonder uren."""
	vorige = frappe.get_all("Weekstaat", filters={"medewerker": medewerker}, pluck="name", order_by="week_van desc", limit=1)
	if not vorige:
		return []
	return frappe.get_all("Weekstaat Regel", filters={"parent": vorige[0], "parenttype": "Weekstaat"}, fields=["project", "taak", "activiteit", "doorbelasten"], order_by="idx")


# --- Indienen en beoordelen -------------------------------------------------------------------------------------


def _meld(gebruikers, tekst: str, naam: str) -> None:
	for gebruiker in set(gebruikers) - {frappe.session.user, None}:
		frappe.get_doc({"doctype": "Notification Log", "for_user": gebruiker, "type": "Alert", "document_type": "Weekstaat", "document_name": naam, "subject": tekst}).insert(ignore_permissions=True)


def _stap(doc, **velden) -> None:
	doc.update(velden)
	doc.flags.stap = True
	doc.save(ignore_permissions=True)


def _eigen_of_beoordelaar(doc) -> None:
	if doc.medewerker != medewerker_van() and not mag_beoordelen(doc):
		frappe.throw(_("Dit is niet jouw weekstaat."), frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def indien(naam: str) -> str:
	doc = frappe.get_doc("Weekstaat", naam)
	_eigen_of_beoordelaar(doc)
	if doc.status not in ("Concept", "Afgekeurd"):
		frappe.throw(_("Deze weekstaat is al ingediend."))
	_zet_vergoedingen(doc, ("Concept",), "Ingediend")
	_stap(doc, status="Ingediend", ingediend_op=now_datetime(), reden=None, beoordeeld_door=None, beoordeeld_op=None)
	_meld(beoordelaars(doc.medewerker), _("Weekstaat van {0}, week {1}: ter beoordeling").format(doc.medewerker_naam, doc.week), doc.name)
	return doc.status


def maak_urenstaat(doc) -> str | None:
	"""De uren van de week als ingediende urenstaat van ERPNext: per regel en per dag één tijdregel."""
	logs = []
	for n, dag in enumerate(DAGEN):
		datum = doc.week_van + timedelta(days=n)
		regels = [r for r in doc.regels if flt(r.get(dag)) > 0]
		if not regels:
			continue
		# Na wat er die dag al elders geboekt is: ERPNext weigert tijdregels die elkaar overlappen.
		al = frappe.db.sql(
			"""select max(d.to_time) from `tabTimesheet Detail` d join `tabTimesheet` t on t.name = d.parent
			where t.employee = %s and t.docstatus < 2 and date(d.from_time) = %s""",
			(doc.medewerker, datum),
		)[0][0]
		totaal = sum(flt(r.get(dag)) for r in regels)
		start = datetime.combine(datum, datetime.min.time()) + timedelta(hours=max(min(BEGIN, 24 - totaal), 0))
		if al and get_datetime(al) > start:
			start = get_datetime(al)
		for r in regels:
			eind = start + timedelta(hours=flt(r.get(dag)))
			logs.append(
				{
					"activity_type": r.activiteit,
					"from_time": start,
					"to_time": eind,
					"hours": flt(r.get(dag)),
					"project": r.project,
					"task": r.taak,
					"is_billable": 1 if r.doorbelasten and r.project else 0,
					"billing_hours": flt(r.get(dag)) if r.doorbelasten and r.project else 0,
					"description": r.omschrijving,
				}
			)
			start = eind
	if not logs:
		return None
	urenstaat = frappe.get_doc({"doctype": "Timesheet", "company": doc.bedrijf, "employee": doc.medewerker, "note": _("Weekstaat {0}, week {1}").format(doc.name, doc.week), "time_logs": logs})
	urenstaat.flags.ignore_permissions = True
	urenstaat.insert()
	urenstaat.submit()
	return urenstaat.name


@frappe.whitelist(methods=["POST"])
def keur_goed(naam: str) -> str:
	doc = frappe.get_doc("Weekstaat", naam)
	if not mag_beoordelen(doc):
		frappe.throw(_("Je mag deze weekstaat niet beoordelen."), frappe.PermissionError)
	if doc.status != "Ingediend":
		frappe.throw(_("Alleen een ingediende weekstaat is goed te keuren."))
	_zet_vergoedingen(doc, ("Concept", "Ingediend"), "Goedgekeurd")
	_stap(doc, status="Goedgekeurd", urenstaat=maak_urenstaat(doc), beoordeeld_door=frappe.session.user, beoordeeld_op=now_datetime())
	_meld([frappe.db.get_value("Employee", doc.medewerker, "user_id")], _("Je weekstaat van week {0} is goedgekeurd").format(doc.week), doc.name)
	return doc.status


@frappe.whitelist(methods=["POST"])
def keur_af(naam: str, reden: str | None = None) -> str:
	doc = frappe.get_doc("Weekstaat", naam)
	if not mag_beoordelen(doc):
		frappe.throw(_("Je mag deze weekstaat niet beoordelen."), frappe.PermissionError)
	if doc.status != "Ingediend":
		frappe.throw(_("Alleen een ingediende weekstaat is af te keuren."))
	if not (reden or "").strip():
		frappe.throw(_("Zeg erbij wat er anders moet."))
	_zet_vergoedingen(doc, ("Ingediend",), "Concept")
	_stap(doc, status="Afgekeurd", reden=reden.strip(), beoordeeld_door=frappe.session.user, beoordeeld_op=now_datetime())
	_meld([frappe.db.get_value("Employee", doc.medewerker, "user_id")], _("Je weekstaat van week {0} is afgekeurd: {1}").format(doc.week, doc.reden), doc.name)
	return doc.status


@frappe.whitelist(methods=["POST"])
def heropen(naam: str) -> str:
	"""Terug naar concept. Een ingediende week mag de medewerker zelf terughalen; een goedgekeurde week heropent de
	beoordelaar, en dan vervalt de urenstaat."""
	doc = frappe.get_doc("Weekstaat", naam)
	if doc.status == "Ingediend":
		_eigen_of_beoordelaar(doc)
	elif doc.status == "Goedgekeurd":
		if not mag_beoordelen(doc):
			frappe.throw(_("Je mag deze weekstaat niet beoordelen."), frappe.PermissionError)
		if doc.urenstaat and frappe.db.get_value("Timesheet", doc.urenstaat, "docstatus") == 1:
			extra = " or coalesce(xyz_gefactureerd, 0) = 1" if frappe.db.has_column("Timesheet Detail", "xyz_gefactureerd") else ""
			if frappe.db.sql(f"select 1 from `tabTimesheet Detail` where parent = %s and (coalesce(sales_invoice, '') != ''{extra}) limit 1", doc.urenstaat):
				frappe.throw(_("Van deze week staan al uren op een factuur; heropenen kan niet meer."))
			urenstaat = frappe.get_doc("Timesheet", doc.urenstaat)
			urenstaat.flags.ignore_permissions = True
			urenstaat.cancel()
	else:
		frappe.throw(_("Deze weekstaat is nog niet ingediend."))
	_zet_vergoedingen(doc, ("Ingediend", "Goedgekeurd"), "Concept")
	_stap(doc, status="Concept", urenstaat=None, ingediend_op=None, beoordeeld_door=None, beoordeeld_op=None)
	return doc.status


# --- Herinnering ------------------------------------------------------------------------------------------------


def ontbreekt(week_van=None) -> list[frappe._dict]:
	"""Wie over een week uren volgens het rooster heeft en niets heeft ingediend. Alleen in een bedrijf dat de
	weekstaat gebruikt: waar er nog nooit een is gemaakt, vraagt niemand erom."""
	begin = maandag(week_van or add_days(today(), -7))
	gebruikt = set(frappe.get_all("Weekstaat", pluck="bedrijf", distinct=True))
	klaar = set(frappe.get_all("Weekstaat", filters={"week_van": begin, "status": ("in", ("Ingediend", "Goedgekeurd"))}, pluck="medewerker"))
	# Een week die klaargezet is en nog open staat, telt ook zonder rooster: de oproepkracht was ingepland.
	open_ = set(frappe.get_all("Weekstaat", filters={"week_van": begin, "status": ("in", ("Concept", "Afgekeurd"))}, pluck="medewerker"))
	uit = []
	for mw in frappe.get_all("Employee", filters={"status": "Active", "company": ("in", list(gebruikt) or [""])}, fields=["name", "employee_name", "user_id", "company"]):
		if mw.name in klaar or not mogelijkheden.staat_aan(PAD, mw.company):
			continue
		r = rooster(mw.name, begin)
		if mw.name in open_ or r.contracturen - r.verlof - r.feestdagen > 0:
			uit.append(mw)
	return uit


def herinner(op=None) -> int:
	"""Op maandag: een melding aan wie de week ervoor niet heeft ingediend."""
	vandaag = getdate(op or today())
	if vandaag.weekday() != 0:
		return 0
	begin = maandag(add_days(vandaag, -7))
	jaar, week, _dag = begin.isocalendar()
	aantal = 0
	for mw in ontbreekt(begin):
		if not mw.user_id:
			continue
		frappe.get_doc({"doctype": "Notification Log", "for_user": mw.user_id, "type": "Alert", "subject": _("Je weekstaat van week {0} is nog niet ingediend").format(f"{jaar}-{week:02d}")}).insert(ignore_permissions=True)
		aantal += 1
	return aantal


def dagelijks() -> None:
	if frappe.db.table_exists("Weekstaat"):
		maak_weken()
		herinner()


# --- Doorbelasten -----------------------------------------------------------------------------------------------


def _open(project: str | None = None, bedrijf: str | None = None, per_regel: bool = False):
	"""Goedgekeurde, factureerbare uren die nog op geen factuur staan."""
	waar, waarden = "", []
	if frappe.db.has_column("Timesheet Detail", "xyz_gefactureerd"):
		waar += " and coalesce(d.xyz_gefactureerd, 0) = 0"
	if project:
		waar += " and d.project = %s"
		waarden.append(project)
	if bedrijf:
		waar += " and t.company = %s"
		waarden.append(bedrijf)
	kolommen = (
		"d.name, d.parent, d.activity_type, d.billing_hours, d.billing_amount, d.from_time, d.to_time, d.description"
		if per_regel
		else "d.project, p.project_name, p.customer, sum(d.billing_hours) as uren, sum(d.billing_amount) as bedrag"
	)
	return frappe.db.sql(
		f"""select {kolommen} from `tabTimesheet Detail` d join `tabTimesheet` t on t.name = d.parent
		join `tabProject` p on p.name = d.project
		where t.docstatus = 1 and d.is_billable = 1 and coalesce(d.sales_invoice, '') = ''{waar}
		{"order by d.from_time" if per_regel else "group by d.project, p.project_name, p.customer order by bedrag desc"}""",
		waarden,
		as_dict=True,
	)


@frappe.whitelist()
def door_te_belasten(bedrijf: str | None = None, project: str | None = None) -> list[dict]:
	"""Per project de goedgekeurde uren die naar de klant gaan en nog niet gefactureerd zijn."""
	frappe.has_permission("Sales Invoice", "read", throw=True)
	return _open(project=project, bedrijf=bedrijf)


@frappe.whitelist(methods=["POST"])
def factuur(project: str) -> str:
	"""De open uren van een project op een conceptfactuur: één regel per activiteit, tegen het gemiddelde tarief."""
	frappe.has_permission("Sales Invoice", "create", throw=True)
	p = frappe.db.get_value("Project", project, ["company", "customer", "project_name"], as_dict=True)
	if not p or not p.customer:
		frappe.throw(_("Zet eerst een klant op het project."))
	regels = _open(project=project, per_regel=True)
	if not regels:
		frappe.throw(_("Van dit project staan geen uren open om door te belasten."))
	opbrengst = frappe.get_cached_value("Company", p.company, "default_income_account")
	if not opbrengst:
		frappe.throw(_("Het bedrijf heeft geen standaard opbrengstrekening."))
	eenheid = next((e for e in ("Uur", "Hour") if frappe.db.exists("UOM", e)), None)
	per_activiteit = {}
	for r in regels:
		som = per_activiteit.setdefault(r.activity_type, [0.0, 0.0])
		som[0] += flt(r.billing_hours)
		som[1] += flt(r.billing_amount)
	doc = frappe.new_doc("Sales Invoice")
	doc.update({"company": p.company, "customer": p.customer, "project": project})
	for activiteit, (uren, bedrag) in per_activiteit.items():
		if not uren:
			continue
		doc.append(
			"items",
			{"item_name": activiteit, "description": _("{0}, project {1}").format(activiteit, p.project_name or project), "qty": uren, "rate": bedrag / uren, "uom": eenheid, "income_account": opbrengst, "project": project},
		)
	for r in regels:
		doc.append(
			"timesheets",
			{"time_sheet": r.parent, "timesheet_detail": r.name, "billing_hours": r.billing_hours, "billing_amount": r.billing_amount, "from_time": r.from_time, "to_time": r.to_time, "activity_type": r.activity_type, "description": r.description},
		)
	doc.run_method("set_missing_values")
	doc.insert()
	if frappe.db.has_column("Timesheet Detail", "xyz_gefactureerd"):
		frappe.db.set_value("Timesheet Detail", {"name": ("in", [r.name for r in regels])}, "xyz_gefactureerd", 1)
	return doc.name


def factuur_weg(doc, method=None) -> None:
	"""Een verwijderde of geannuleerde factuur geeft zijn uren weer vrij."""
	namen = [r.timesheet_detail for r in doc.get("timesheets") or [] if r.timesheet_detail]
	if namen and frappe.db.has_column("Timesheet Detail", "xyz_gefactureerd"):
		frappe.db.set_value("Timesheet Detail", {"name": ("in", namen)}, "xyz_gefactureerd", 0)
