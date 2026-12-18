"""KAM: kwaliteit, arbo en milieu. Een uitbreiding van het onderdeel Kwaliteit en veiligheid (`veiligheid`), met
zoveel mogelijk wat ERPNext al heeft.

Uit ERPNext (Quality Management), met in de laag het bedrijf en waar nodig het project:

- **Doelstellingen** zijn de `Quality Goal`: per bedrijf en jaar, met doelen die een **meting** kunnen hebben (`METINGEN`:
  LTIF, toolboxdeelname, afval gescheiden …). Een doel met een meting rekent zichzelf uit.
- **Beoordeling** is de `Quality Review`: ERPNext maakt ze zelf volgens de frequentie van het doel; de laag vult de
  gemeten waarde in en zet elk doel op gehaald of niet (`beoordeel`). Ook als directiebeoordeling of na een audit.
- **Afwijkingen** zijn de `Non Conformance`, **verbeteracties** de `Quality Action` (corrigerend of preventief), met
  het bedrijf, het project en de bron (een RI&E, een audit, een incident).

Eigen doctypes, omdat ERPNext ze niet heeft:

- **Toolbox**: de toolboxmeeting op de bouwplaats of in de werkplaats, met de deelnemers en wie er was. De deelnemers
  komen uit de weekstaten van het project (`deelnemers_van_project`). Een bedrijf zet in de Bedrijfsinstellingen hoeveel
  toolboxen een medewerker per jaar bijwoont (VCA vraagt een vaste frequentie); het overzicht toont wie achterloopt.
- **Risicoinventarisatie** (RI&E): de risico's met Fine en Kinney (waarschijnlijkheid × blootstelling × effect), de
  klasse, de maatregel. Het **plan van aanpak** is één verbeteractie met een regel per maatregel; wie die regel afrondt,
  rondt de maatregel in de RI&E af. Of de RI&E getoetst moet worden, volgt uit het aantal medewerkers en het instrument.
- **Bedrijfscertificaat**: wat het bedrijf als geheel heeft (ISO 9001, VCA**, CO2-Prestatieladder, een BRL, FSC …),
  met de certificatie-instelling, de scope, tot wanneer, en de audits met hun uitkomst. Afwijkingen uit een audit zijn
  `Non Conformance` met het certificaat als bron. De status schuift elke dag mee; wie Quality Manager is, krijgt een
  melding voordat het certificaat verloopt of een audit komt (`dagelijks`).
- **Afvalafvoer**: wat er van een project wordt afgevoerd, per afvalstroom met de euralcode, het gewicht, de verwerker
  en de begeleidingsbrief. Daaruit volgt hoeveel er gescheiden is.

Het **KAM-overzicht** (`/desk/kam`, `overzicht`) zet alles per bedrijf en periode bij elkaar: ongevallen en LTIF,
inspecties, toolboxen, certificaten, open maatregelen uit elke bron, afval, de RI&E en de stand van de doelen.
"""

import frappe
from frappe import _
from frappe.utils import add_days, add_years, cint, date_diff, flt, getdate, today

from openaec_bouw import veiligheid

MODULE = veiligheid.MODULE
VOORVOEGSEL = "xyz_"
TOOLBOX_PER_JAAR = 10  # als het bedrijf niets instelt

# Meting: lager is beter? De waarden staan in `xyz_meting` (Select) en zijn de brontekst voor de vertaling.
METINGEN = {
	"LTIF": True,
	"Ongevallen met verzuim": True,
	"Incidenten": True,
	"Werkplekinspecties": False,
	"Toolboxen": False,
	"Toolboxdeelname (%)": False,
	"Certificaten geldig (%)": False,
	"Open maatregelen": True,
	"Afval gescheiden (%)": False,
	"CO2-uitstoot (ton)": True,
	"Interne audits": False,
	"Klachten": True,
	"Klanttevredenheid (1-5)": False,
	"Noodoefeningen": False,
}
_METING = {"fieldname": "xyz_meting", "fieldtype": "Select", "label": "Meting", "options": "\n" + "\n".join(METINGEN), "in_list_view": 1, "columns": 2}
_BRON = [
	{"fieldname": "xyz_bron_type", "fieldtype": "Link", "options": "DocType", "label": "Bron (soort)"},
	{"fieldname": "xyz_bron", "fieldtype": "Dynamic Link", "options": "xyz_bron_type", "label": "Bron"},
]

VELDEN = {
	"Quality Goal": [
		{"fieldname": "xyz_bedrijf", "fieldtype": "Link", "options": "Company", "label": "Bedrijf", "insert_after": "goal", "in_standard_filter": 1},
		{"fieldname": "xyz_jaar", "fieldtype": "Int", "label": "Jaar", "insert_after": "xyz_bedrijf", "in_list_view": 1},
	],
	"Quality Goal Objective": [{**_METING, "insert_after": "objective", "description": "Een doel met een meting rekent zichzelf uit in de beoordeling."}],
	"Quality Review": [
		{"fieldname": "xyz_bedrijf", "fieldtype": "Link", "options": "Company", "label": "Bedrijf", "insert_after": "goal", "in_standard_filter": 1},
		{"fieldname": "xyz_van", "fieldtype": "Date", "label": "Gemeten van", "insert_after": "xyz_bedrijf"},
		{"fieldname": "xyz_tot", "fieldtype": "Date", "label": "Gemeten tot en met", "insert_after": "xyz_van"},
	],
	"Quality Review Objective": [
		{**_METING, "insert_after": "objective"},
		{"fieldname": "xyz_gemeten", "fieldtype": "Float", "label": "Gemeten", "insert_after": "target", "in_list_view": 1, "columns": 1, "read_only": 1},
	],
	"Quality Action": [
		{"fieldname": "xyz_bedrijf", "fieldtype": "Link", "options": "Company", "label": "Bedrijf", "insert_after": "corrective_preventive", "in_standard_filter": 1},
		{"fieldname": "xyz_project", "fieldtype": "Link", "options": "Project", "label": "Project", "insert_after": "xyz_bedrijf"},
		{**_BRON[0], "insert_after": "xyz_project"},
		{**_BRON[1], "insert_after": "xyz_bron_type"},
	],
	"Quality Procedure": [
		{"fieldname": "xyz_bedrijf", "fieldtype": "Link", "options": "Company", "label": "Bedrijf", "insert_after": "quality_procedure_name", "in_standard_filter": 1},
	],
	"Non Conformance": [
		{"fieldname": "xyz_bedrijf", "fieldtype": "Link", "options": "Company", "label": "Bedrijf", "insert_after": "status", "in_standard_filter": 1},
		{"fieldname": "xyz_project", "fieldtype": "Link", "options": "Project", "label": "Project", "insert_after": "xyz_bedrijf"},
		{**_BRON[0], "insert_after": "xyz_project"},
		{**_BRON[1], "insert_after": "xyz_bron_type"},
	],
}

# Afvalstroom: euralcode. Een * is gevaarlijk afval; bij "overig" vult de gebruiker de code zelf in.
EURALCODES = {
	"Bouw- en sloopafval gemengd": "17 09 04",
	"Puin (steen en beton)": "17 01 07",
	"Hout (B-hout)": "17 02 01",
	"Metaal": "17 04 07",
	"Gips": "17 08 02",
	"Kunststof": "17 02 03",
	"Glas": "17 02 02",
	"Isolatiemateriaal": "17 06 04",
	"Papier en karton": "15 01 01",
	"Bitumen (dakafval)": "17 03 02",
	"Grond": "17 05 04",
	"Asbest": "17 06 05*",
	"Gevaarlijk afval (overig)": "",
}
GEMENGD = "Bouw- en sloopafval gemengd"
# Fine en Kinney: de klasse bij het risicogetal (tot en met de grens).
KLASSEN = ((20, "Aanvaardbaar"), (70, "Aandacht vereist"), (200, "Maatregelen vereist"), (400, "Direct maatregelen"), (float("inf"), "Werk stoppen"))
TOETS_VANAF = 26  # medewerkers: vanaf hier altijd toetsen, ook met een erkend instrument


def na_migratie() -> None:
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(VELDEN, update=True)


def _bedrijf_van(doc) -> None:
	if doc.get("project") and not doc.get("bedrijf"):
		doc.bedrijf = frappe.db.get_value("Project", doc.project, "company")
	veiligheid._vereis_bij(doc.get("bedrijf"))


# --- toolbox ----------------------------------------------------------------------------------------------------


def reken_toolbox(doc) -> None:
	_bedrijf_van(doc)
	if doc.handboekpagina and not doc.inhoud:
		doc.inhoud = frappe.db.get_value("Handboekpagina", doc.handboekpagina, "tekst")
	for regel in doc.get("deelnemers") or []:
		if regel.medewerker and not regel.naam:
			regel.naam = frappe.db.get_value("Employee", regel.medewerker, "employee_name")
	doc.aanwezig = sum(1 for r in doc.get("deelnemers") or [] if r.aanwezig)
	if doc.status == "Gehouden" and not doc.aanwezig:
		frappe.throw(_("Vink aan wie er was voordat je de toolbox op Gehouden zet"))
	if doc.status == "Gehouden" and getdate(doc.datum) > getdate(today()):
		frappe.throw(_("Een toolbox in de toekomst is nog niet gehouden"))


def _op_het_project(project: str, datum) -> list[str]:
	"""Wie in de week van `datum` of de week ervoor uren op het project schreef."""
	# De weekstaat begint op maandag, wat de omgeving ook als eerste dag van de week heeft.
	maandag = add_days(getdate(datum), -getdate(datum).weekday())
	return frappe.db.sql_list(
		"""select distinct w.medewerker from `tabWeekstaat` w join `tabWeekstaat Regel` r on r.parent = w.name and r.parenttype = 'Weekstaat'
		where r.project = %s and w.week_van between %s and %s order by w.medewerker""",
		(project, add_days(maandag, -7), maandag),
	)


@frappe.whitelist(methods=["POST"])
def deelnemers_van_project(toolbox: str) -> dict:
	"""Zet wie op het project werkt bij de deelnemers; wie er al staat, blijft staan."""
	doc = frappe.get_doc("Toolbox", toolbox)
	doc.check_permission("write")
	if not doc.project:
		frappe.throw(_("Kies eerst het project"))
	al = {r.medewerker for r in doc.deelnemers if r.medewerker}
	nieuw = [m for m in _op_het_project(doc.project, doc.datum) if m not in al]
	for medewerker in nieuw:
		doc.append("deelnemers", {"medewerker": medewerker})
	if nieuw:
		doc.save()
	return {"toegevoegd": len(nieuw)}


def toolbox_norm(bedrijf: str) -> int:
	return cint(frappe.db.get_value("Bedrijfsinstellingen", bedrijf, "toolbox_per_jaar")) or TOOLBOX_PER_JAAR


# --- RI&E -------------------------------------------------------------------------------------------------------


def klasse(score: float) -> str:
	return next(naam for grens, naam in KLASSEN if score <= grens)


def reken_rie(doc) -> None:
	veiligheid._vereis_bij(doc.bedrijf)
	doc.titel = _("RI&E {0} {1}").format(doc.bedrijf, frappe.utils.formatdate(doc.datum))
	if not doc.herzien_op and doc.datum:
		doc.herzien_op = add_years(doc.datum, 1)
	doc.medewerkers = frappe.db.count("Employee", {"company": doc.bedrijf, "status": "Active"})
	doc.toetsing_nodig = int(doc.medewerkers >= TOETS_VANAF or not doc.erkend_instrument)
	for r in doc.get("risicos") or []:
		r.score = flt(r.waarschijnlijkheid) * flt(r.blootstelling) * flt(r.effect)
		r.klasse = klasse(r.score)
	doc.open_maatregelen = sum(1 for r in doc.get("risicos") or [] if r.maatregel and not r.gereed)
	if doc.status == "Vastgesteld":
		if doc.toetsing_nodig and not doc.getoetst_door:
			frappe.throw(
				_("Deze RI&E moet getoetst worden door een gecertificeerde kerndeskundige (meer dan 25 medewerkers, of geen erkend branche-instrument). Vul in wie hem toetste.")
			)
		zonder = [r.onderwerp for r in doc.get("risicos") or [] if r.score > KLASSEN[0][0] and not r.maatregel]
		if zonder:
			frappe.throw(_("Geef een maatregel bij elk risico boven Aanvaardbaar: {0}").format(", ".join(zonder)))


@frappe.whitelist(methods=["POST"])
def plan_van_aanpak(rie: str) -> str:
	"""Eén preventieve verbeteractie met een regel per maatregel bij een risico boven Aanvaardbaar. Opnieuw: alleen
	de nieuwe maatregelen erbij."""
	doc = frappe.get_doc("Risicoinventarisatie", rie)
	doc.check_permission("write")
	frappe.has_permission("Quality Action", "create", throw=True)
	actie = frappe.get_doc("Quality Action", doc.plan_van_aanpak) if doc.plan_van_aanpak and frappe.db.exists("Quality Action", doc.plan_van_aanpak) else None
	if not actie:
		actie = frappe.get_doc(
			{"doctype": "Quality Action", "corrective_preventive": "Preventive", "date": today(), "xyz_bedrijf": doc.bedrijf, "xyz_bron_type": "Risicoinventarisatie", "xyz_bron": doc.name}
		)
	nieuw = []
	for r in sorted(doc.risicos, key=lambda r: -flt(r.score)):
		if r.score <= KLASSEN[0][0] or not r.maatregel or r.resolutie:
			continue
		regel = actie.append(
			"resolutions",
			{"problem": f"{r.onderwerp} ({r.klasse}, {flt(r.score):g}): {r.gevaar or ''}", "resolution": r.maatregel, "responsible": r.wie, "completion_by": r.uiterlijk, "status": "Completed" if r.gereed else "Open"},
		)
		nieuw.append((r, regel))
	if not nieuw and actie.is_new():
		frappe.throw(_("Er is geen risico boven Aanvaardbaar met een maatregel"))
	actie.save()
	for r, regel in nieuw:
		r.resolutie = regel.name
	doc.plan_van_aanpak = actie.name
	doc.save()
	return actie.name


def verbeteractie_bijgewerkt(doc, method=None) -> None:
	"""Een afgeronde regel in het plan van aanpak rondt de maatregel in de RI&E af (en andersom terug)."""
	if doc.get("xyz_bron_type") != "Risicoinventarisatie" or not doc.get("xyz_bron"):
		return
	for regel in doc.resolutions:
		frappe.db.set_value(
			"Risicoinventarisatie Risico", {"parent": doc.xyz_bron, "resolutie": regel.name}, "gereed", int(regel.status == "Completed"), update_modified=False
		)
	open_ = frappe.db.count("Risicoinventarisatie Risico", {"parent": doc.xyz_bron, "gereed": 0, "maatregel": ("is", "set")})
	frappe.db.set_value("Risicoinventarisatie", doc.xyz_bron, "open_maatregelen", open_, update_modified=False)


# --- bedrijfscertificaten ------------------------------------------------------------------------------------------


def reken_bedrijfscertificaat(doc) -> None:
	veiligheid._vereis_bij(doc.bedrijf)
	doc.titel = f"{doc.norm} · {doc.bedrijf}"
	if doc.afgegeven_op and doc.geldig_tot and getdate(doc.geldig_tot) < getdate(doc.afgegeven_op):
		frappe.throw(_("Geldig tot ligt voor de afgifte"))
	if doc.status != "Ingetrokken":
		doc.status = veiligheid.status_certificaat(doc.geldig_tot)
	extern = [a for a in doc.get("audits") or [] if a.soort != "Intern"]
	if not doc.volgende_audit and extern and doc.status != "Ingetrokken":
		doc.volgende_audit = add_years(max(getdate(a.datum) for a in extern), 1)


def _kwaliteitsmanagers() -> list[str]:
	return frappe.get_all("Has Role", filters={"role": "Quality Manager", "parenttype": "User", "parent": ("not in", frappe.STANDARD_USERS)}, pluck="parent", distinct=True)


def bedrijfscertificaten_bijwerken(op=None) -> dict:
	"""De status van elk bedrijfscertificaat, en meldingen voordat het verloopt of een audit komt."""
	vandaag, gewijzigd, gemeld = getdate(op or today()), 0, 0
	for c in frappe.get_all("Bedrijfscertificaat", filters={"status": ("!=", "Ingetrokken")}, fields=["name", "titel", "status", "geldig_tot", "volgende_audit"]):
		status = veiligheid.status_certificaat(c.geldig_tot, vandaag)
		if status != c.status:
			frappe.db.set_value("Bedrijfscertificaat", c.name, "status", status, update_modified=False)
			gewijzigd += 1
		teksten = []
		if c.geldig_tot and date_diff(c.geldig_tot, vandaag) in veiligheid.MELDEN:
			teksten.append(_("{0} verloopt over {1} dagen").format(c.titel, date_diff(c.geldig_tot, vandaag)))
		if c.volgende_audit and date_diff(c.volgende_audit, vandaag) in (30, 7):
			teksten.append(_("Audit {0} over {1} dagen").format(c.titel, date_diff(c.volgende_audit, vandaag)))
		for tekst in teksten:
			for gebruiker in _kwaliteitsmanagers():
				frappe.get_doc(
					{"doctype": "Notification Log", "for_user": gebruiker, "type": "Alert", "document_type": "Bedrijfscertificaat", "document_name": c.name, "subject": tekst}
				).insert(ignore_permissions=True)
				gemeld += 1
	return {"gewijzigd": gewijzigd, "gemeld": gemeld}


def dagelijks() -> None:
	if veiligheid.aan():
		bedrijfscertificaten_bijwerken()
		from openaec_bouw import kam_systeem

		kam_systeem.dagelijks()


# --- afval ------------------------------------------------------------------------------------------------------


def reken_afval(doc) -> None:
	_bedrijf_van(doc)
	if doc.afvalstroom in EURALCODES and EURALCODES[doc.afvalstroom] and not doc.euralcode:
		doc.euralcode = EURALCODES[doc.afvalstroom]
	doc.gevaarlijk = int(bool(doc.euralcode and doc.euralcode.strip().endswith("*")) or doc.afvalstroom in ("Asbest", "Gevaarlijk afval (overig)"))
	doc.gescheiden = int(doc.afvalstroom != GEMENGD)
	if flt(doc.gewicht_kg) <= 0:
		frappe.throw(_("Het gewicht moet groter zijn dan nul"))
	if doc.gevaarlijk and not doc.begeleidingsbrief:
		frappe.throw(_("Gevaarlijk afval gaat alleen weg met een begeleidingsbrief; vul het nummer in"))


# --- meten ------------------------------------------------------------------------------------------------------


def _periode(van, tot) -> tuple:
	tot = getdate(tot or today())
	return getdate(van or f"{tot.year}-01-01"), tot


def _gewerkte_uren(bedrijf: str, van, tot) -> float:
	"""Urenstaten van ERPNext, en goedgekeurde weekstaten die (nog) geen urenstaat hebben."""
	uren = flt(frappe.db.sql("select sum(total_hours) from `tabTimesheet` where company = %s and docstatus = 1 and start_date between %s and %s", (bedrijf, van, tot))[0][0])
	uren += flt(
		frappe.db.sql(
			"select sum(uren) from `tabWeekstaat` where bedrijf = %s and status = 'Goedgekeurd' and ifnull(urenstaat, '') = '' and week_van between %s and %s", (bedrijf, van, tot)
		)[0][0]
	)
	return uren


def _te_verwachten_uren(bedrijf: str, van, tot) -> float:
	"""Wat de mensen van het bedrijf in de periode zouden werken: de uren per week uit het lopende contract (anders
	40), maal de weken, min een zesde voor verlof, feestdagen en verzuim."""
	weken = (date_diff(tot, van) + 1) / 7
	contract = dict(
		frappe.db.sql("select medewerker, uren_per_week from `tabArbeidscontract` where bedrijf = %s and status = 'Lopend'", bedrijf)
	)
	mensen = frappe.get_all("Employee", filters={"company": bedrijf, "status": "Active"}, pluck="name")
	return sum(flt(contract.get(m)) or 40 for m in mensen) * weken * 5 / 6


def _maatregelen(bedrijf: str) -> list[dict]:
	"""Wat er nog moet gebeuren, uit elke bron: incidenten, verbeteracties (ook het plan van aanpak van de RI&E) en
	afwijkingen. Een inspectie maakt taken; die staan in het project."""
	uit = []
	for r in frappe.db.sql(
		"""select i.name, i.titel, m.omschrijving, m.uiterlijk, m.wie from `tabIncident Maatregel` m join `tabIncident` i on i.name = m.parent
		where i.bedrijf = %s and m.gereed = 0 order by m.uiterlijk""",
		bedrijf,
		as_dict=True,
	):
		uit.append({"bron": "Incident", "naam": r.name, "titel": r.titel, "wat": r.omschrijving, "uiterlijk": r.uiterlijk, "wie": r.wie})
	for r in frappe.db.sql(
		"""select a.name, a.xyz_bron_type, a.xyz_bron, a.corrective_preventive, q.problem, q.resolution, q.completion_by, q.responsible
		from `tabQuality Action Resolution` q join `tabQuality Action` a on a.name = q.parent
		where a.xyz_bedrijf = %s and q.status = 'Open' order by q.completion_by""",
		bedrijf,
		as_dict=True,
	):
		titel = _("Plan van aanpak RI&E") if r.xyz_bron_type == "Risicoinventarisatie" else _(r.corrective_preventive)
		uit.append({"bron": "Quality Action", "naam": r.name, "titel": titel, "wat": frappe.utils.strip_html(r.problem or ""), "uiterlijk": r.completion_by, "wie": r.responsible})
	for r in frappe.get_all("Non Conformance", filters={"xyz_bedrijf": bedrijf, "status": "Open"}, fields=["name", "subject"]):
		uit.append({"bron": "Non Conformance", "naam": r.name, "titel": _("Afwijking"), "wat": r.subject, "uiterlijk": None, "wie": None})
	return uit


def meet(bedrijf: str, van=None, tot=None) -> dict:
	"""De KAM-cijfers van een bedrijf over een periode (standaard dit jaar tot vandaag)."""
	van, tot = _periode(van, tot)
	tijd = (f"{van} 00:00:00", f"{tot} 23:59:59")
	incidenten = frappe.get_all("Incident", filters={"bedrijf": bedrijf, "datum": ("between", tijd)}, fields=["soort", "verzuim_dagen"])
	per_soort = {}
	for i in incidenten:
		per_soort[i.soort] = per_soort.get(i.soort, 0) + 1
	verzuim = per_soort.get("Ongeval met verzuim", 0)
	uren = _gewerkte_uren(bedrijf, van, tot)
	# Is minder dan de helft van de te verwachten uren geschreven, dan zegt de urenregistratie te weinig: de LTIF
	# rekent dan met de te verwachten uren, en het overzicht zegt dat.
	verwacht = _te_verwachten_uren(bedrijf, van, tot)
	geschat = uren < verwacht / 2
	if geschat:
		uren = verwacht

	inspecties = frappe.get_all("Werkplekinspectie", filters={"bedrijf": bedrijf, "status": "Afgerond", "datum": ("between", (van, tot))}, fields=["niet_in_orde"])
	toolboxen = frappe.get_all("Toolbox", filters={"bedrijf": bedrijf, "status": "Gehouden", "datum": ("between", (van, tot))}, pluck="name")
	deelnemers = frappe.get_all("Toolbox Deelnemer", filters={"parent": ("in", toolboxen or [""]), "parenttype": "Toolbox"}, fields=["medewerker", "aanwezig"])
	norm = toolbox_norm(bedrijf) * (date_diff(tot, van) + 1) / 365
	bijgewoond = {}
	for d in deelnemers:
		if d.medewerker and d.aanwezig:
			bijgewoond[d.medewerker] = bijgewoond.get(d.medewerker, 0) + 1
	# Wie op de bouwplaats werkt: uren op een project in de periode.
	op_de_bouw = frappe.db.sql(
		"""select distinct w.medewerker, w.medewerker_naam from `tabWeekstaat` w join `tabWeekstaat Regel` r on r.parent = w.name and r.parenttype = 'Weekstaat'
		where w.bedrijf = %s and ifnull(r.project, '') != '' and w.week_van between %s and %s""",
		(bedrijf, van, tot),
		as_dict=True,
	)
	achter = sorted(
		({"medewerker": m.medewerker, "naam": m.medewerker_naam, "bijgewoond": bijgewoond.get(m.medewerker, 0)} for m in op_de_bouw if bijgewoond.get(m.medewerker, 0) < int(norm)),
		key=lambda m: (m["bijgewoond"], m["naam"] or ""),
	)

	certificaten = frappe.db.sql(
		"select c.status, count(*) from `tabCertificaat` c join `tabEmployee` e on e.name = c.medewerker where e.company = %s and e.status = 'Active' group by c.status", bedrijf
	)
	certificaten = dict(certificaten)
	maatregelen = _maatregelen(bedrijf)
	afval = frappe.db.sql(
		"select afvalstroom, sum(gewicht_kg), max(gescheiden) from `tabAfvalafvoer` where bedrijf = %s and datum between %s and %s group by afvalstroom order by 2 desc", (bedrijf, van, tot)
	)
	afval_totaal = sum(flt(r[1]) for r in afval)
	afval_gescheiden = sum(flt(r[1]) for r in afval if r[2])
	certificeringen = frappe.get_all(
		"Bedrijfscertificaat", filters={"bedrijf": bedrijf}, fields=["name", "norm", "soort", "status", "geldig_tot", "volgende_audit", "certificatie_instelling"], order_by="norm"
	)
	rie = frappe.get_all(
		"Risicoinventarisatie", filters={"bedrijf": bedrijf, "status": "Vastgesteld"}, fields=["name", "datum", "herzien_op", "open_maatregelen"], order_by="datum desc", limit=1
	)
	rie = rie[0] if rie else None
	if rie:
		rie["actueel"] = bool(rie.herzien_op and getdate(rie.herzien_op) >= getdate(today()))

	waarden = {
		"LTIF": round(verzuim * 1_000_000 / uren, 1) if uren else None,
		"Ongevallen met verzuim": verzuim,
		"Incidenten": len(incidenten),
		"Werkplekinspecties": len(inspecties),
		"Toolboxen": len(toolboxen),
		"Toolboxdeelname (%)": round(100 * sum(1 for d in deelnemers if d.aanwezig) / len(deelnemers), 1) if deelnemers else None,
		"Certificaten geldig (%)": round(100 * (sum(certificaten.values()) - certificaten.get("Verlopen", 0)) / sum(certificaten.values()), 1) if certificaten else None,
		"Open maatregelen": len(maatregelen),
		"Afval gescheiden (%)": round(100 * afval_gescheiden / afval_totaal, 1) if afval_totaal else None,
	}
	from openaec_bouw import kam_systeem

	systeem = kam_systeem.meet(bedrijf, van, tot)
	waarden.update(systeem.pop("waarden"))
	return {
		**systeem,
		"bedrijf": bedrijf,
		"van": str(van),
		"tot": str(tot),
		"waarden": waarden,
		"uren": round(uren, 1),
		"uren_geschat": geschat,
		"incidenten": per_soort,
		"verzuimdagen": sum(i.verzuim_dagen or 0 for i in incidenten),
		"niet_in_orde": sum(i.niet_in_orde or 0 for i in inspecties),
		"toolbox_norm": round(norm, 1),
		"toolbox_achter": achter,
		"certificaten": certificaten,
		"maatregelen": maatregelen,
		"afval": [{"stroom": r[0], "kg": flt(r[1]), "gescheiden": bool(r[2])} for r in afval],
		"afval_totaal": afval_totaal,
		"rie": rie,
		"certificeringen": certificeringen,
	}


def gehaald(meting: str, gemeten, doel) -> bool | None:
	if gemeten is None or doel in (None, ""):
		return None
	try:
		doel = flt(str(doel).replace(",", ".").strip(" %<>≤≥="), 6)
	except Exception:
		return None
	return gemeten <= doel if METINGEN.get(meting, False) else gemeten >= doel


def vul_beoordeling(doc, method=None) -> None:
	"""Een open beoordeling bij een doel met metingen: de gemeten waarden erin, en per doel gehaald of niet. ERPNext
	zet de doelen er zelf in (uit het Quality Goal); de meting neemt de laag mee."""
	if doc.status != "Open" or not doc.goal:
		return
	doel = frappe.get_cached_doc("Quality Goal", doc.goal)
	if not doel.get("xyz_bedrijf"):
		return
	doc.xyz_bedrijf = doc.xyz_bedrijf or doel.xyz_bedrijf
	jaar = cint(doel.get("xyz_jaar")) or getdate(doc.date or today()).year
	doc.xyz_van = doc.xyz_van or f"{jaar}-01-01"
	doc.xyz_tot = doc.xyz_tot or min(getdate(doc.date or today()), getdate(f"{jaar}-12-31"))
	if not doc.get("reviews"):
		for o in doel.objectives:
			doc.append("reviews", {"objective": o.objective, "target": o.target, "uom": o.uom})
	metingen = {o.objective: o.get("xyz_meting") for o in doel.objectives}
	if not any(metingen.values()):
		return
	cijfers = meet(doc.xyz_bedrijf, doc.xyz_van, doc.xyz_tot)["waarden"]
	uitslag = []
	for r in doc.reviews:
		r.xyz_meting = r.get("xyz_meting") or metingen.get(r.objective)
		if not r.xyz_meting:
			continue
		r.xyz_gemeten = cijfers.get(r.xyz_meting)
		ok = gehaald(r.xyz_meting, r.xyz_gemeten, r.target)
		r.status = "Open" if ok is None else "Passed" if ok else "Failed"
		r.review = _("Gemeten {0} over {1} t/m {2}; doel {3}.").format(
			"-" if r.xyz_gemeten is None else f"{r.xyz_gemeten:g}", frappe.utils.formatdate(doc.xyz_van), frappe.utils.formatdate(doc.xyz_tot), r.target or "-"
		)
		uitslag.append(r.status)
	if uitslag and "Open" not in [r.status for r in doc.reviews]:
		doc.status = "Failed" if "Failed" in uitslag else "Passed"


@frappe.whitelist(methods=["POST"])
def beoordeel(doel: str, datum: str | None = None) -> str:
	"""Een nieuwe beoordeling van het doel, nu: de knop op het doel en in het overzicht."""
	frappe.has_permission("Quality Review", "create", throw=True)
	doc = frappe.get_doc({"doctype": "Quality Review", "goal": doel, "date": datum or today()})
	doc.insert()
	return doc.name


# --- overzicht --------------------------------------------------------------------------------------------------


def _doelen(bedrijf: str, cijfers: dict, jaar: int) -> list[dict]:
	uit = []
	for g in frappe.get_all("Quality Goal", filters={"xyz_bedrijf": bedrijf, "xyz_jaar": ("in", [jaar, 0])}, pluck="name"):
		for o in frappe.get_doc("Quality Goal", g).objectives:
			gemeten = cijfers.get(o.xyz_meting) if o.get("xyz_meting") else None
			uit.append({"doel": g, "objective": o.objective, "meting": o.get("xyz_meting"), "target": o.target, "gemeten": gemeten, "gehaald": gehaald(o.get("xyz_meting"), gemeten, o.target)})
	return uit


@frappe.whitelist()
def overzicht(bedrijf: str | None = None, van: str | None = None, tot: str | None = None) -> dict:
	frappe.has_permission("Incident", "read", throw=True)
	bedrijven = frappe.get_all("Company", pluck="name", order_by="name")
	bedrijf = bedrijf if bedrijf in bedrijven else (frappe.defaults.get_user_default("Company") or (bedrijven[0] if bedrijven else None))
	if not bedrijf:
		return {"bedrijven": [], "aan": veiligheid.aan()}
	uit = meet(bedrijf, van, tot)
	uit["doelen"] = _doelen(bedrijf, uit["waarden"], getdate(uit["tot"]).year)
	uit["verlopen"] = frappe.db.sql(
		"""select c.name, c.soort, c.medewerker_naam, c.geldig_tot, c.status from `tabCertificaat` c join `tabEmployee` e on e.name = c.medewerker
		where e.company = %s and e.status = 'Active' and c.status != 'Geldig' order by c.geldig_tot limit 30""",
		bedrijf,
		as_dict=True,
	)
	uit.update({"bedrijven": bedrijven, "aan": veiligheid.aan(), "lager_beter": [m for m, lager in METINGEN.items() if lager]})
	return uit
