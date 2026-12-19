"""Het demonstratiebedrijf, deel loopbaan: vijf jaar personeelsgeschiedenis van de groep.

Wat dit laat zien, per medewerker:

- **Een cv**: opleidingen en eerdere werkgevers (de tabellen Opleiding en Eerdere werkgevers op de medewerker).
- **Een loopbaan in de groep**: wie begon als timmerman en nu uitvoerder is, of als werkplaatsmedewerker en nu
  afdelingshoofd. Met Frappe HR als promoties (`Employee Promotion`), die de loopbaan op de medewerker bijhouden.
- **Contracten**: eerst een jaar bepaalde tijd, daarna onbepaalde tijd; een periodiek of een promotie is een nieuw
  contract met een hogere trede of schaal, op de vorige aansluitend. Wie slecht beoordeeld is, krijgt geen periodiek.
- **Functioneringsgesprekken**: elk jaar een beoordeling (`Appraisal` van Frappe HR) op vakmanschap, veiligheid,
  samenwerking, klantgerichtheid en betrouwbaarheid, met een cijfer en een toelichting; de een presteert goed, de ander
  niet.
- **Vaardigheden** (`Employee Skill Map`), voor ISO 9001 § 7.2.
- **Een logische verdeling**: een bouwer heeft vooral timmerlieden, een installateur vooral monteurs (`VERDELING`).
- **Groei**: de groep werd in vijf jaar groter. Een deel van de mensen kwam in die jaren in dienst, en er gingen
  mensen weg (met reden), zodat het verloop zichtbaar is.

Zonder Frappe HR blijven de beoordelingen, promoties en vaardigheden weg; de rest werkt dan ook. Alles is verzonnen.

    bench --site <site> execute openaec_bouw.demo_loopbaan.maak
"""

import random

import frappe
from frappe.utils import add_days, add_years, date_diff, flt, getdate, today

from openaec_bouw import demo, demo_functiehuis

JAREN = 5
# Huidige functie → de stappen ervoor (oudste eerst). Wie korter in dienst is, doorloopt alleen de laatste stappen.
LOOPBANEN = {
	"Uitvoerder": ["Timmerman", "Voorman", "Uitvoerder"],
	"Projectleider": ["Werkvoorbereider", "Uitvoerder", "Projectleider"],
	"Werkvoorbereider": ["Tekenaar", "Werkvoorbereider"],
	"Calculator": ["Werkvoorbereider", "Calculator"],
	"Directeur": ["Projectleider", "Afdelingshoofd", "Directeur"],
	"Vestigingsleider": ["Monteur", "Teamleider", "Vestigingsleider"],
	"Hoofd personeelszaken": ["Personeelsadviseur", "Hoofd personeelszaken"],
	"Financieel directeur": ["Controller", "Financieel directeur"],
	"Constructeur": ["Modelleur", "Constructeur"],
	"Monteur": ["Leerling-monteur", "Monteur"],
	"Magazijnmedewerker": ["Werkplaatsmedewerker", "Magazijnmedewerker"],
	"Sondeermeester": ["Assistent-sondeerder", "Sondeermeester"],
	"Verkoper": ["Magazijnmedewerker", "Verkoper"],
	"Administratie": ["Administratief medewerker", "Administratie"],
}
OPLEIDINGEN = {
	"Timmerman": [("MBO Timmeren", "Bouwopleiding Regio (verzonnen)", "Under Graduate")],
	"Uitvoerder": [("MBO 3 Timmerman", "Bouwopleiding Regio (verzonnen)", "Under Graduate"), ("MBO 4 Uitvoerder Bouw", "Vakschool Bouw en Infra (verzonnen)", "Under Graduate")],
	"Projectleider": [("MBO 4 Bouwkunde", "Vakschool Bouw en Infra (verzonnen)", "Under Graduate"), ("HBO Bouwkunde", "Hogeschool Noordoost (verzonnen)", "Graduate")],
	"Werkvoorbereider": [("MBO 4 Bouwkunde", "Vakschool Bouw en Infra (verzonnen)", "Under Graduate")],
	"Calculator": [("HBO Bouwkunde", "Hogeschool Noordoost (verzonnen)", "Graduate")],
	"Directeur": [("HBO Bouwkunde", "Hogeschool Noordoost (verzonnen)", "Graduate"), ("Master Bedrijfskunde", "Universiteit Oost (verzonnen)", "Post Graduate")],
	"Constructeur": [("HBO Civiele techniek", "Hogeschool Noordoost (verzonnen)", "Graduate"), ("Master Constructief ontwerpen", "Technische Universiteit Midden (verzonnen)", "Post Graduate")],
	"Modelleur": [("MBO 4 Bouwkundig tekenaar", "Vakschool Bouw en Infra (verzonnen)", "Under Graduate")],
	"Monteur": [("MBO 3 Monteur installatietechniek", "Installatieopleiding Oost (verzonnen)", "Under Graduate")],
	"Administratie": [("MBO 4 Financiële administratie", "ROC Midden (verzonnen)", "Under Graduate")],
	"Verkoper": [("MBO 3 Handel", "ROC Midden (verzonnen)", "Under Graduate")],
}
STANDAARD_OPLEIDING = [("MBO 2 Bouw en techniek", "ROC Midden (verzonnen)", "Under Graduate")]
VORIGE_WERKGEVERS = [
	"Aannemingsbedrijf De Lindeboom (verzonnen)", "Bouwgroep Westerveld (verzonnen)", "Installatietechniek Hazebroek (verzonnen)",
	"Ingenieursbureau Vlietstra (verzonnen)", "Houthandel Kamphorst (verzonnen)", "Verhuurbedrijf Ommelanden (verzonnen)",
	"Uitzendbureau Bouwvak (verzonnen)", "Gemeente Zandwijk (verzonnen)",
]
REDENEN = [
	"Andere baan dichter bij huis", "Overstap naar een groter bedrijf", "Verhuisd naar een andere regio", "Eigen bedrijf begonnen",
	"Contract niet verlengd na een matige beoordeling", "Met pensioen", "Terug naar school",
]
KRAS = ("Vakmanschap", "Veiligheid", "Samenwerking", "Klantgerichtheid", "Betrouwbaarheid")
SJABLOON = "Functioneringsgesprek"
# Profiel → (gemiddeld cijfer, spreiding, kans per jaar dat iemand weggaat).
PROFIELEN = {"uitstekend": (4.5, 0.3, 0.03), "goed": (3.8, 0.4, 0.06), "matig": (2.7, 0.4, 0.22)}
TOELICHTING = {
	"uitstekend": "Levert boven verwachting. Neemt initiatief en wordt door collega's en klanten gewaardeerd. Klaar voor een volgende stap.",
	"goed": "Doet zijn werk goed en betrouwbaar. Aandachtspunt: plannen en vooruitkijken. Volgend jaar een cursus volgen.",
	"matig": "Haalt de afspraken niet altijd. Te vaak te laat met rapportages en de veiligheidsregels worden niet steeds gevolgd. Verbeterplan afgesproken; over drie maanden opnieuw bespreken.",
}
VAARDIGHEDEN = {
	"Timmerman": ("Tekening lezen", "Maatvoering", "Veilig werken op hoogte"),
	"Uitvoerder": ("Tekening lezen", "Planning", "Leidinggeven", "Veilig werken op hoogte"),
	"Projectleider": ("Planning", "Leidinggeven", "Contractbeheer", "Klantcontact"),
	"Werkvoorbereider": ("Tekening lezen", "Planning", "Inkoop"),
	"Calculator": ("Calculatie", "Tekening lezen"),
	"Monteur": ("Elektrotechniek", "Werktuigbouw", "Storingen zoeken"),
	"Constructeur": ("Constructief rekenen", "Tekening lezen", "BIM"),
	"Modelleur": ("BIM", "Tekening lezen"),
	"Administratie": ("Boekhouding", "Klantcontact"),
	"Verkoper": ("Klantcontact", "Productkennis hout"),
	"Magazijnmedewerker": ("Voorraadbeheer", "Heftruck"),
	"Chauffeur": ("Laden en lossen", "Veilig vervoer"),
	"Sondeermeester": ("Sonderen", "Kalibreren", "Veilig werken langs de weg"),
	"Directeur": ("Leidinggeven", "Strategie", "Financiën"),
}


def _hrms() -> bool:
	return "hrms" in frappe.get_installed_apps()


def _functie(naam: str) -> str:
	if not frappe.db.exists("Designation", naam):
		frappe.get_doc({"doctype": "Designation", "designation_name": naam}).insert(ignore_permissions=True)
	return naam


def _begin() -> object:
	return getdate(f"{getdate(today()).year - JAREN}-01-01")


def _vroegste_gebruik(medewerker: str):
	"""De vroegste datum waarop de medewerker al iets in het systeem heeft; daarvoor kan hij niet in dienst komen."""
	data = []
	for doctype, veld, filter_ in (
		("Weekstaat", "week_van", "medewerker"),
		("Timesheet", "start_date", "employee"),
		("Leave Allocation", "from_date", "employee"),
		("Leave Application", "from_date", "employee"),
		("Attendance", "attendance_date", "employee"),
		("Expense Claim", "posting_date", "employee"),
	):
		if frappe.db.exists("DocType", doctype):
			waarde = frappe.db.get_value(doctype, {filter_: medewerker}, veld, order_by=f"{veld} asc")
			if waarde:
				data.append(getdate(waarde))
	return min(data) if data else getdate(today())


# --- verdeling van de functies ------------------------------------------------------------------------------------

# Per soort bedrijf hoe de mensen over de functies verdeeld zijn (aandeel), en in welke afdeling die functie zit. Een
# bouwer heeft vooral timmerlieden, een installateur vooral monteurs. Wie in de administratie zit en de vaste gezichten
# blijven wat ze zijn.
VERDELING = {
	"bouw": [("Timmerman", 0.5, "Uitvoering"), ("Metselaar", 0.1, "Uitvoering"), ("Uitvoerder", 0.12, "Uitvoering"), ("Werkvoorbereider", 0.1, "Werkvoorbereiding"), ("Projectleider", 0.08, "Werkvoorbereiding"), ("Calculator", 0.05, "Calculatie"), ("Timmerman", 0.05, "Timmerwerkplaats")],
	"installatie": [("Monteur", 0.6, "Projecten"), ("Monteur", 0.12, "Service en onderhoud"), ("Werkvoorbereider", 0.1, "Werkvoorbereiding"), ("Projectleider", 0.1, "Projecten"), ("Magazijnmedewerker", 0.08, "Magazijn")],
	"advies": [("Constructeur", 0.4, "Constructies"), ("Modelleur", 0.35, "BIM en tekenwerk"), ("Projectleider", 0.15, "Projectleiding"), ("Adviseur bouwfysica", 0.1, "Bouwfysica")],
	"sonderingen": [("Sondeermeester", 0.6, "Veldwerk"), ("Laborant", 0.15, "Laboratorium"), ("Geotechnicus", 0.25, "Geotechnisch advies")],
	"hout": [("Magazijnmedewerker", 0.35, "Magazijn en expeditie"), ("Zager", 0.25, "Zagerij"), ("Verkoper", 0.2, "Verkoop"), ("Chauffeur", 0.15, "Magazijn en expeditie"), ("Inkoper", 0.05, "Inkoop")],
	"materieel": [("Monteur", 0.4, "Werkplaats en keuringen"), ("Chauffeur", 0.3, "Transport"), ("Verkoper", 0.2, "Verhuur"), ("Magazijnmedewerker", 0.1, "Verhuur")],
}
LOOPBANEN.update({"Metselaar": ["Leerling-metselaar", "Metselaar"], "Zager": ["Magazijnmedewerker", "Zager"], "Geotechnicus": ["Sondeermeester", "Geotechnicus"]})


def _verdeel(rng: random.Random, b: dict, gezichten: set) -> int:
	"""Zet de functies van de medewerkers (niet de vaste gezichten, niet de administratie) volgens `VERDELING`, met de
	afdeling en het lopende contract (functie, cao en schaal uit het functiehuis) erbij."""
	verdeling = VERDELING.get(b["sleutel"])
	if not verdeling:
		return 0
	administratie = {d for d in frappe.get_all("Department", filters={"company": b["naam"], "department_name": ("in", ["Administratie", "Financiën", "Personeelszaken", "ICT", "Directie"])}, pluck="name")}
	mensen = [
		m for m in frappe.get_all("Employee", filters={"company": b["naam"], "status": "Active"}, fields=["name", "employee_name", "department", "designation"], order_by="date_of_joining, name")
		if m.employee_name not in gezichten and m.department not in administratie
	]
	if not mensen:
		return 0
	# De functies in de verhouding; de langst zittenden krijgen de hogere functies.
	plekken = []
	for functie, aandeel, afdeling in verdeling:
		plekken += [(functie, afdeling)] * max(1, round(aandeel * len(mensen)))
	rangorde = ("Projectleider", "Geotechnicus", "Uitvoerder", "Calculator", "Constructeur", "Adviseur bouwfysica", "Werkvoorbereider", "Inkoper", "Verkoper")
	plekken.sort(key=lambda p: rangorde.index(p[0]) if p[0] in rangorde else len(rangorde))
	plekken = plekken[: len(mensen)] + [plekken[-1]] * max(0, len(mensen) - len(plekken))
	gewijzigd = 0
	for m, (functie, afdeling) in zip(mensen, plekken, strict=False):
		if m.designation == functie:
			continue
		afdeling_naam = frappe.db.get_value("Department", {"company": b["naam"], "department_name": afdeling}, "name") or m.department
		frappe.db.set_value("Employee", m.name, {"designation": _functie(functie), "department": afdeling_naam}, update_modified=False)
		contract = frappe.db.get_value("Arbeidscontract", {"medewerker": m.name, "status": "Lopend"}, "name")
		if contract:
			doc = frappe.get_doc("Arbeidscontract", contract)
			doc.functie = functie
			gegevens = demo_functiehuis.FUNCTIES.get(functie)
			if gegevens and doc.loon_volgt_schaal:
				schaal = gegevens[0]
				doc.update({"cao": demo_functiehuis.SCHALEN[schaal][0], "werknemersgroep": gegevens[1], "schaal": schaal, "trede": str(min(int(doc.trede or 0), demo_functiehuis.SCHALEN[schaal][3]))})
			doc.save(ignore_permissions=True)
		gewijzigd += 1
	return gewijzigd


# --- groei ------------------------------------------------------------------------------------------------------


def _groei(rng: random.Random, b: dict, gezichten: set) -> int:
	"""Een deel van de mensen kwam in de laatste vijf jaar: hun datum van indiensttreding schuift naar die jaren (nooit
	na het eerste wat ze in het systeem deden)."""
	gewijzigd = 0
	begin = _begin()
	for m in frappe.get_all("Employee", filters={"company": b["naam"], "status": "Active"}, fields=["name", "employee_name", "date_of_joining", "date_of_birth"], order_by="name"):
		# Alleen wie van voor de vijf jaar is, kan verschuiven; zo verandert een tweede keer draaien niets.
		eigen = random.Random(f"groei-{m.name}")  # per medewerker vast, wat er verder ook gebeurt
		if m.employee_name in gezichten or getdate(m.date_of_joining) >= begin or eigen.random() > 0.55:
			continue
		uiterlijk = min(_vroegste_gebruik(m.name), getdate(add_days(today(), -60)))
		if uiterlijk <= begin:
			continue
		# Meer mensen in de latere jaren: de groep groeit.
		dagen = date_diff(uiterlijk, begin)
		nieuw = getdate(add_days(begin, int(dagen * (eigen.random() ** 0.6))))
		nieuw = getdate(nieuw).replace(day=1)
		if m.date_of_birth and date_diff(nieuw, m.date_of_birth) < 18 * 365:
			continue
		if getdate(m.date_of_joining) < nieuw:
			frappe.db.set_value("Employee", m.name, "date_of_joining", nieuw, update_modified=False)
			for c in frappe.get_all("Arbeidscontract", filters={"medewerker": m.name}, fields=["name", "van"]):
				if getdate(c.van) < nieuw:
					frappe.db.set_value("Arbeidscontract", c.name, "van", nieuw, update_modified=False)
			gewijzigd += 1
	return gewijzigd


def _vertrokken(rng: random.Random, b: dict) -> list[str]:
	"""Mensen die in de afgelopen jaren kwamen en weer gingen. Ze worden als actief gemaakt (de beoordelingen vragen
	dat) en aan het eind op Vertrokken gezet; `_vertrek` doet dat."""
	# Al eens gedaan: er is iemand vertrokken met een van de redenen van de demo.
	if frappe.db.exists("Employee", {"company": b["naam"], "status": "Left", "reason_for_leaving": ("in", REDENEN)}):
		return []
	afdelingen = frappe.get_all("Department", filters={"company": b["naam"], "is_group": 0, "disabled": 0}, pluck="name") or [None]
	nieuw = []
	for _nr in range(max(1, b["mensen"] // 6)):
		vrouw = rng.random() < 0.28
		begin = add_days(_begin(), rng.randint(0, 365 * (JAREN - 2)))
		afdeling = rng.choice(afdelingen)
		functie = rng.choice(demo._functies(b["sleutel"], frappe.db.get_value("Department", afdeling, "department_name") or ""))
		doc = frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": rng.choice(demo.VOORNAMEN_V if vrouw else demo.VOORNAMEN_M),
				"last_name": rng.choice(demo.ACHTERNAMEN),
				"gender": "Female" if vrouw else "Male",
				"date_of_birth": f"{rng.randint(1962, 2001)}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
				"date_of_joining": getdate(begin).replace(day=1),
				"company": b["naam"],
				"department": afdeling,
				"designation": _functie(functie),
				"status": "Active",
			}
		).insert(ignore_permissions=True)
		frappe.get_doc(
			{"doctype": "Arbeidscontract", "medewerker": doc.name, "soort": "Onbepaalde tijd", "van": doc.date_of_joining, "uren_per_week": 40, "functie": functie, "opmerking": demo.MERK}
		).insert(ignore_permissions=True)
		nieuw.append(doc.name)
	return nieuw


def _vertrek(rng: random.Random, medewerker: str, profiel: str) -> None:
	m = frappe.get_doc("Employee", medewerker)
	laatste = max(getdate(add_days(m.date_of_joining, 300)), getdate(frappe.db.get_value("Arbeidscontract", {"medewerker": medewerker}, "van", order_by="van desc") or m.date_of_joining))
	uiterlijk = add_days(today(), -30)
	vertrek = add_days(laatste, rng.randint(30, 400))
	vertrek = min(getdate(vertrek), getdate(uiterlijk))
	reden = REDENEN[4] if profiel == "matig" else rng.choice([r for r in REDENEN if "matige" not in r])
	for c in frappe.get_all("Arbeidscontract", filters={"medewerker": medewerker}, fields=["name", "van", "tot"]):
		if getdate(c.van) > vertrek:
			frappe.delete_doc("Arbeidscontract", c.name, ignore_permissions=True, force=True)
		elif not c.tot or getdate(c.tot) > vertrek:
			frappe.db.set_value("Arbeidscontract", c.name, {"tot": vertrek, "status": "Afgelopen"}, update_modified=False)
	frappe.db.set_value(
		"Employee", medewerker, {"status": "Left", "relieving_date": vertrek, "reason_for_leaving": reden}, update_modified=False
	)


# --- cv ---------------------------------------------------------------------------------------------------------


def _cv(rng: random.Random, m, functies: list[str]) -> bool:
	doc = frappe.get_doc("Employee", m.name)
	if doc.get("education") or doc.get("external_work_history"):
		return False
	geboren = getdate(doc.date_of_birth) if doc.date_of_birth else getdate("1985-01-01")
	opleidingen = OPLEIDINGEN.get(functies[0], OPLEIDINGEN.get(doc.designation, STANDAARD_OPLEIDING))
	for nr, (kwalificatie, school, niveau) in enumerate(opleidingen):
		doc.append("education", {"qualification": kwalificatie, "school_univ": school, "level": niveau, "year_of_passing": geboren.year + 19 + 2 * nr, "class_per": "Diploma"})
	begin_werk = geboren.year + 20 + 2 * (len(opleidingen) - 1)
	jaren_ervaring = getdate(doc.date_of_joining).year - begin_werk
	werkgevers = rng.sample(VORIGE_WERKGEVERS, k=min(3, max(0, jaren_ervaring // 4)))
	for nr, werkgever in enumerate(werkgevers):
		duur = max(1, jaren_ervaring // max(1, len(werkgevers)))
		doc.append(
			"external_work_history",
			{"company_name": werkgever, "designation": functies[0] if nr == len(werkgevers) - 1 else rng.choice(functies + ["Medewerker"]), "total_experience": f"{duur} jaar"},
		)
	doc.flags.ignore_mandatory = True
	doc.save(ignore_permissions=True)
	return True


# --- beoordelingen ----------------------------------------------------------------------------------------------


def _sjabloon() -> str | None:
	if not _hrms():
		return None
	for kra in KRAS:
		if not frappe.db.exists("KRA", kra):
			frappe.get_doc({"doctype": "KRA", "title": kra}).insert(ignore_permissions=True)
	if not frappe.db.exists("Appraisal Template", SJABLOON):
		frappe.get_doc(
			{
				"doctype": "Appraisal Template",
				"template_title": SJABLOON,
				"description": "Het jaarlijkse functioneringsgesprek: vijf onderwerpen, elk een cijfer van 1 tot 5.",
				"goals": [{"key_result_area": kra, "per_weightage": 20} for kra in KRAS],
			}
		).insert(ignore_permissions=True)
	return SJABLOON


def _cyclus(b: dict, jaar: int) -> str:
	naam = f"Functioneringsgesprekken {jaar} {b['afkorting']}"
	if not frappe.db.exists("Appraisal Cycle", naam):
		frappe.get_doc(
			{
				"doctype": "Appraisal Cycle",
				"cycle_name": naam,
				"company": b["naam"],
				"start_date": f"{jaar}-01-01",
				"end_date": f"{jaar}-12-31",
				"kra_evaluation_method": "Manual Rating",
				"status": "In Progress",
			}
		).insert(ignore_permissions=True)
	else:
		frappe.db.set_value("Appraisal Cycle", naam, "status", "In Progress", update_modified=False)
	return naam


def _beoordeel(rng: random.Random, m, cyclus: str, jaar: int, profiel: str) -> float | None:
	"""Een functioneringsgesprek van een jaar; geeft het eindcijfer (1-5)."""
	if frappe.db.exists("Appraisal", {"employee": m.name, "appraisal_cycle": cyclus}):
		return frappe.db.get_value("Appraisal", {"employee": m.name, "appraisal_cycle": cyclus}, "final_score")
	gemiddeld, spreiding, _kans = PROFIELEN[profiel]
	cijfers = [max(1.0, min(5.0, round(rng.gauss(gemiddeld, spreiding) * 2) / 2)) for _ in KRAS]
	doc = frappe.get_doc(
		{
			"doctype": "Appraisal",
			"employee": m.name,
			"company": m.company,
			"appraisal_cycle": cyclus,
			"appraisal_template": SJABLOON,
			"start_date": f"{jaar}-01-01",
			"end_date": f"{jaar}-12-31",
			"rate_goals_manually": 1,
			"appraisal_kra": [{"kra": kra, "per_weightage": 20, "goal_score": c} for kra, c in zip(KRAS, cijfers, strict=True)],
			"remarks": f"{TOELICHTING[profiel]} {demo.MERK}.",
		}
	)
	doc.flags.ignore_mandatory = True
	doc.insert(ignore_permissions=True)
	score = flt(sum(cijfers) / len(cijfers), 1)
	frappe.db.set_value("Appraisal", doc.name, {"final_score": score, "total_score": score}, update_modified=False)
	return score


# --- loopbaan en contracten ---------------------------------------------------------------------------------------


def _stappen(huidig: str, begin, rng: random.Random) -> list[tuple]:
	"""De functies van de medewerker sinds `begin`, met de datum waarop elke functie begon."""
	pad = LOOPBANEN.get(huidig, [huidig])
	jaren = max(0, date_diff(today(), begin) // 365)
	# Per stap zo'n twee tot vier jaar; wie kort binnen is, zit nog in de laatste stap(pen).
	aantal = max(1, min(len(pad), 1 + jaren // 3))
	pad = pad[-aantal:]
	if len(pad) == 1:
		return [(pad[0], getdate(begin))]
	momenten = sorted(rng.sample(range(240, max(241, date_diff(today(), begin) - 120)), k=len(pad) - 1)) if date_diff(today(), begin) > 400 else []
	if len(momenten) < len(pad) - 1:
		return [(huidig, getdate(begin))]
	return [(pad[0], getdate(begin))] + [(f, getdate(add_days(begin, d)).replace(day=1)) for f, d in zip(pad[1:], momenten, strict=True)]


def _schaal_van(functie: str, huidig_contract) -> tuple:
	gegevens = demo_functiehuis.FUNCTIES.get(functie)
	if gegevens:
		schaal, groep = gegevens[0], gegevens[1]
		return demo_functiehuis.SCHALEN[schaal][0], groep, schaal
	return huidig_contract.cao, huidig_contract.werknemersgroep, huidig_contract.schaal


def _keten(rng: random.Random, m, profiel: str, scores: dict, stappen: list[tuple]) -> dict:
	"""Contracten van indiensttreding tot nu: een jaar bepaalde tijd, dan onbepaalde tijd; per jaar een periodiek na een
	voldoende beoordeling, en een nieuw contract bij een promotie. Het huidige contract is het laatste van de keten."""
	tel = {"contracten": 0, "verhogingen": 0}
	alle = frappe.get_all("Arbeidscontract", filters={"medewerker": m.name}, fields=["name", "van"], order_by="van")
	if len(alle) != 1:
		return tel  # al een keten, of geen contract om op te bouwen
	huidig = frappe.get_doc("Arbeidscontract", alle[0].name)
	begin = getdate(m.date_of_joining)
	if date_diff(today(), begin) < 400:
		return tel
	# De momenten van verandering: eind proeftijd/eerste jaar, elke 1 januari, en de promoties.
	momenten = {add_years(begin, 1): "Contract voor onbepaalde tijd"}
	for jaar in range(begin.year + 1, getdate(today()).year + 1):
		datum = getdate(f"{jaar}-01-01")
		if datum > add_years(begin, 1) and (scores.get(jaar - 1) or 3) >= 3:
			momenten.setdefault(datum, "Periodieke verhoging na een voldoende beoordeling")
	for functie, datum in stappen[1:]:
		momenten[getdate(datum)] = f"Promotie tot {functie}"
	momenten = sorted((getdate(d), r) for d, r in momenten.items() if getdate(d) < getdate(today()) and getdate(d) > begin)
	if not momenten:
		return tel
	maximum = int(demo_functiehuis.SCHALEN.get(huidig.schaal, (None, None, None, 6))[3]) if huidig.schaal else 6
	trede = int(huidig.trede or 0) if huidig.loon_volgt_schaal else None
	loon = flt(huidig.loon_per_maand)
	# Achteruit rekenen vanaf het huidige contract: elke stap terug is een trede (of 3%) lager.
	perioden = [(begin, "Eerste contract, een jaar bepaalde tijd")] + momenten
	huidig.update({"van": perioden[-1][0], "opmerking": f"{perioden[-1][1]}. {demo.MERK}."})
	huidig.save(ignore_permissions=True)
	volgende = huidig
	for nr in range(len(perioden) - 2, -1, -1):
		van, reden = perioden[nr]
		tot = add_days(perioden[nr + 1][0], -1)
		functie = next((f for f, d in reversed(stappen) if getdate(d) <= van), stappen[0][0])
		reden_volgende = perioden[nr + 1][1]
		if trede is not None:
			if "Promotie" not in reden_volgende:
				trede = max(0, trede - 1)
		else:
			loon = flt(loon / (1.08 if "Promotie" in reden_volgende else 1.03), 2)
		cao, groep, schaal = _schaal_van(functie, huidig)
		velden = {
			"doctype": "Arbeidscontract",
			"medewerker": m.name,
			"bedrijf": huidig.bedrijf,
			"soort": "Bepaalde tijd" if nr == 0 else "Onbepaalde tijd",
			"van": van,
			"tot": tot,
			"uren_per_week": huidig.uren_per_week,
			"werkpatroon": [{"weekdag": r.weekdag, "uren": r.uren, "week": r.week} for r in huidig.werkpatroon],
			"functie": _functie(functie),
			"opmerking": f"{reden}. {demo.MERK}.",
		}
		if trede is not None and cao and schaal:
			velden.update({"cao": cao, "werknemersgroep": groep, "schaal": schaal, "trede": str(min(trede, maximum)), "loon_volgt_schaal": 1})
		else:
			velden.update({"loon_per_maand": loon})
		vorige = frappe.get_doc(velden).insert(ignore_permissions=True)
		frappe.db.set_value("Arbeidscontract", volgende.name, "vorig_contract", vorige.name, update_modified=False)
		volgende = vorige
		tel["contracten"] += 1
		tel["verhogingen"] += int("verhoging" in reden or "Promotie" in reden)
	return tel


def _promoties(m, stappen: list[tuple]) -> int:
	"""De loopbaan op de medewerker: met Frappe HR als promoties, anders rechtstreeks in de werkhistorie."""
	if len(stappen) < 2 or frappe.get_all("Employee Internal Work History", filters={"parent": m.name}, limit=1):
		return 0
	huidig = m.designation
	if not _hrms():
		doc = frappe.get_doc("Employee", m.name)
		for nr, (functie, van) in enumerate(stappen):
			tot = add_days(stappen[nr + 1][1], -1) if nr + 1 < len(stappen) else None
			doc.append("internal_work_history", {"designation": _functie(functie), "department": m.department, "branch": m.branch, "from_date": van, "to_date": tot})
		doc.flags.ignore_mandatory = True
		doc.save(ignore_permissions=True)
		return len(stappen) - 1
	frappe.db.set_value("Employee", m.name, "designation", _functie(stappen[0][0]), update_modified=False)
	vorige = stappen[0][0]
	for functie, datum in stappen[1:]:
		doc = frappe.get_doc(
			{
				"doctype": "Employee Promotion",
				"employee": m.name,
				"company": m.company,
				"promotion_date": datum,
				"promotion_details": [{"property": "Designation", "fieldname": "designation", "current": vorige, "new": _functie(functie)}],
			}
		)
		doc.flags.ignore_mandatory = True
		doc.insert(ignore_permissions=True)
		doc.submit()
		vorige = functie
	frappe.db.set_value("Employee", m.name, "designation", huidig, update_modified=False)
	return len(stappen) - 1


def _vaardigheden(rng: random.Random, m, profiel: str) -> int:
	if not _hrms() or frappe.db.exists("Employee Skill Map", m.name):
		return 0
	lijst = VAARDIGHEDEN.get(m.designation) or ("Vakkennis", "Samenwerken")
	for v in lijst:
		if not frappe.db.exists("Skill", v):
			frappe.get_doc({"doctype": "Skill", "skill_name": v}).insert(ignore_permissions=True)
	basis = {"uitstekend": 0.85, "goed": 0.7, "matig": 0.5}[profiel]
	frappe.get_doc(
		{
			"doctype": "Employee Skill Map",
			"employee": m.name,
			"employee_skills": [{"skill": v, "proficiency": round(min(1.0, max(0.2, rng.gauss(basis, 0.12))), 2), "evaluation_date": add_days(today(), -rng.randint(10, 300))} for v in lijst],
		}
	).insert(ignore_permissions=True)
	return 1


def maak(zaad: int = 2026) -> dict:
	"""Vijf jaar personeelsgeschiedenis bij de bedrijven van de groep. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	from openaec_bouw.demo_mensen import GEZICHTEN

	rng = random.Random(f"{zaad}-loopbaan")
	sjabloon = _sjabloon()
	uit = {k: 0 for k in ("functies", "groei", "vertrokken", "cv", "beoordelingen", "contracten", "verhogingen", "promoties", "vaardigheden", "fouten")}
	jaar_nu = getdate(today()).year
	for b in demo.BEDRIJVEN:
		if not frappe.db.exists("Company", b["naam"]):
			continue
		gezichten = {f"{g[0]} {g[1]}" for g in GEZICHTEN.get(b["sleutel"], [])}
		uit["groei"] += _groei(rng, b, gezichten)
		uit["functies"] += _verdeel(rng, b, gezichten)
		weg = _vertrokken(rng, b)
		cycli = {jaar: _cyclus(b, jaar) for jaar in range(jaar_nu - JAREN, jaar_nu)} if sjabloon else {}
		mensen = frappe.get_all(
			"Employee", filters={"company": b["naam"], "status": "Active"}, fields=["name", "employee_name", "company", "designation", "department", "branch", "date_of_joining"], order_by="name"
		)
		for m in mensen:
			profiel = "matig" if m.name in weg and rng.random() < 0.5 else rng.choices(("uitstekend", "goed", "matig"), weights=(25, 60, 15))[0]
			frappe.db.savepoint("loopbaan")
			try:
				stappen = _stappen(m.designation, m.date_of_joining, rng)
				scores = {}
				for jaar, cyclus in cycli.items():
					if getdate(m.date_of_joining) <= getdate(f"{jaar}-09-01"):
						score = _beoordeel(rng, m, cyclus, jaar, profiel)
						if score is not None:
							scores[jaar] = score
							uit["beoordelingen"] += 1
				uit["cv"] += int(_cv(rng, m, [s[0] for s in stappen]))
				uit["promoties"] += _promoties(m, stappen)
				for k, v in _keten(rng, m, profiel, scores, stappen).items():
					uit[k] += v
				uit["vaardigheden"] += _vaardigheden(rng, m, profiel)
				if m.name in weg:
					_vertrek(rng, m.name, profiel)
					uit["vertrokken"] += 1
			except Exception:
				frappe.db.rollback(save_point="loopbaan")
				frappe.log_error(title=f"Demo loopbaan {m.name}")
				uit["fouten"] += 1
		for cyclus in cycli.values():
			frappe.db.set_value("Appraisal Cycle", cyclus, "status", "Completed", update_modified=False)
		frappe.db.commit()
	return uit
