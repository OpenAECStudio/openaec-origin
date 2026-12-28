"""Het demonstratiebedrijf, deel dagelijks werk: wat er op een gewone week langs kantoor komt.

De andere delen vullen de projecten, de boekhouding en de bouwplaats. Dit deel vult wat daartussen zit en in standaard
ERPNext en Frappe HR al bestaat, zodat geen lijst in de demonstratie leeg is:

- **verlof**: de bedrijfskalenders van dit en volgend jaar, per medewerker een startsaldo en de opbouw per maand, en
  verlofaanvragen (goedgekeurd, open en een afgewezen);
- **inkoop**: offerteaanvragen bij drie leveranciers met hun offertes ernaast;
- **meldingen van klanten** (Issue): vragen, klachten en serviceverzoeken in elke stand;
- **werving**: vacatures met sollicitanten; competenties bij de functies, gesprekken met interviewers, hun beoordeling
  per competentie, assessments en vervolgacties bij medewerkers (vult aan als de vacatures er al staan);
- **wagenpark**: de bedrijfsauto's met kenteken, kilometerstand en bestuurder;
- **opleidingen**: geplande en gegeven cursussen met deelnemers;
- **flexplekken**: de werkplekken op kantoor en wie er de komende twee weken zit;
- **loon**: de aanlevering voor het loonpakket van de afgelopen maanden.

Alles is verzonnen, net als de bedrijven.

    bench --site <site> execute openaec_bouw.demo_dagelijks.maak
"""

import random

import frappe
from frappe.utils import add_days, add_months, get_first_day, get_last_day, getdate, today

from openaec_bouw import demo, demo_contracten, personeel

DOMEIN = "noorderkade.example"
VRAGEN = (
	("Vraag", "Wanneer start de dakdekker bij ons?", "Low"),
	("Vraag", "Kunnen wij de planning van de komende maand ontvangen?", "Low"),
	("Klacht", "Bouwverkeer parkeert voor de inrit van de buren", "Medium"),
	("Klacht", "Factuur wijkt af van de opdrachtbevestiging", "Medium"),
	("Klacht", "Geluidsoverlast vóór zeven uur", "High"),
	("Serviceverzoek", "Deur van de berging klemt na oplevering", "Medium"),
	("Serviceverzoek", "Lekkage bij de dakgoot aan de achterzijde", "High"),
	("Serviceverzoek", "Thermostaat reageert niet", "Medium"),
	("Serviceverzoek", "Scheur in het stucwerk van de woonkamer", "Low"),
	("Vraag", "Graag een kopie van het opleverdossier", "Low"),
)
AANVRAGEN = (
	("Kozijnen en deuren woningen", ["Kozijnen en deuren"]),
	("Staalconstructie hal", ["Staalconstructie volgens tekening"]),
	("Betonmortel fundering en vloeren", ["Betonmortel C30/37"]),
	("Dakbedekking en lood", ["Dakbedekking en lood"]),
	("Isolatie gevel en dak", ["Isolatieplaten en folie"]),
	("Metselwerk blok A", ["Metselwerk volgens opdracht"]),
	("Stukadoorswerk en plafonds", ["Stukadoorswerk"]),
	("Schilderwerk buiten", ["Schilderwerk"]),
)
VACATURES = (
	"Uitvoerder woningbouw", "Werkvoorbereider", "Allround timmerman", "Servicemonteur installaties", "Calculator", "Financieel medewerker",
	"Projectleider utiliteitsbouw", "Metselaar", "Monteur elektrotechniek", "Engineer installaties", "Constructeur", "Adviseur bouwfysica",
	"Sondeermeester", "Verkoper binnendienst", "Chauffeur", "Monteur materieel", "HR-adviseur",
)
# Het bedrijf van een vacature (sleutel uit demo.BEDRIJVEN); de eerste zes kregen er een op volgorde.
VACATURE_BEDRIJF = {
	"Projectleider utiliteitsbouw": "bouw", "Metselaar": "bouw", "Monteur elektrotechniek": "installatie", "Engineer installaties": "installatie",
	"Constructeur": "advies", "Adviseur bouwfysica": "advies", "Sondeermeester": "sonderingen", "Verkoper binnendienst": "hout", "Chauffeur": "hout",
	"Monteur materieel": "materieel", "HR-adviseur": "holding",
}
# Vacatures die al vervuld zijn; de rest staat open.
VERVULD = ("Calculator", "Financieel medewerker", "Constructeur", "Chauffeur")
# Het functieprofiel van elke vacature: de competenties (Skill) bij de functie.
COMPETENTIES = {
	"Uitvoerder woningbouw": ("Leidinggeven", "Planning en organisatie", "Veilig werken", "Bouwtechniek", "Communicatie"),
	"Werkvoorbereider": ("Tekeninglezen en BIM", "Planning en organisatie", "Bouwtechniek", "Inkoop en onderhandelen", "Nauwkeurigheid"),
	"Allround timmerman": ("Vakmanschap timmerwerk", "Tekeninglezen en BIM", "Veilig werken", "Samenwerken", "Zelfstandigheid"),
	"Servicemonteur installaties": ("Installatietechniek", "Storingen zoeken", "Klantgerichtheid", "Veilig werken", "Zelfstandigheid"),
	"Calculator": ("Calculeren", "Bouwtechniek", "Nauwkeurigheid", "Inkoop en onderhandelen", "Communicatie"),
	"Financieel medewerker": ("Boekhouden", "Nauwkeurigheid", "Systeemkennis ERP", "Communicatie", "Samenwerken"),
	"Projectleider utiliteitsbouw": ("Leidinggeven", "Projectbeheersing", "Klantgerichtheid", "Communicatie", "Inkoop en onderhandelen"),
	"Metselaar": ("Vakmanschap metselwerk", "Tekeninglezen en BIM", "Veilig werken", "Samenwerken", "Nauwkeurigheid"),
	"Monteur elektrotechniek": ("Installatietechniek", "NEN 3140", "Storingen zoeken", "Veilig werken", "Samenwerken"),
	"Engineer installaties": ("Installatietechniek", "Tekeninglezen en BIM", "Berekenen en ontwerpen", "Communicatie", "Nauwkeurigheid"),
	"Constructeur": ("Berekenen en ontwerpen", "Bouwtechniek", "Tekeninglezen en BIM", "Nauwkeurigheid", "Communicatie"),
	"Adviseur bouwfysica": ("Bouwfysica", "Berekenen en ontwerpen", "Rapporteren", "Klantgerichtheid", "Communicatie"),
	"Sondeermeester": ("Meettechniek", "Veilig werken", "Zelfstandigheid", "Rijbewijs en materieel", "Nauwkeurigheid"),
	"Verkoper binnendienst": ("Klantgerichtheid", "Productkennis hout", "Systeemkennis ERP", "Communicatie", "Commercieel inzicht"),
	"Chauffeur": ("Rijbewijs en materieel", "Veilig werken", "Klantgerichtheid", "Zelfstandigheid", "Laden en lossen"),
	"Monteur materieel": ("Storingen zoeken", "Hydrauliek en motoren", "Veilig werken", "Zelfstandigheid", "Nauwkeurigheid"),
	"HR-adviseur": ("Arbeidsrecht en cao", "Communicatie", "Advieskracht", "Vertrouwelijkheid", "Samenwerken"),
}
GESPREKSRONDES = ("Eerste gesprek", "Tweede gesprek")
VERVOLGACTIES = (
	"Referenties nagaan",
	"Tweede gesprek inplannen",
	"Voorstel arbeidsvoorwaarden opstellen",
	"Proefdag op de bouw regelen",
	"Assessment aanvragen",
	"Kopie diploma's en VCA opvragen",
	"Afwijzing met toelichting bellen",
)
AANBIEDERS = ("Toetsbureau Noord", "Praktijkcentrum Bouw", "Bureau Loopbaan en Selectie")
AUTOS = (("Volkswagen", "Transporter", "Diesel"), ("Ford", "Transit Custom", "Diesel"), ("Renault", "Trafic E-Tech", "Electric"), ("Toyota", "Proace", "Diesel"), ("Skoda", "Octavia Combi", "Petrol"), ("Kia", "Niro EV", "Electric"), ("Mercedes-Benz", "Sprinter", "Diesel"))
CURSUSSEN = (
	("VCA Basis", "Seminar", "Erkend opleider veiligheid"),
	("VCA VOL voor leidinggevenden", "Seminar", "Erkend opleider veiligheid"),
	("Bedrijfshulpverlening herhaling", "Workshop", "Opleider bedrijfshulpverlening"),
	("Veilig werken op hoogte", "Workshop", "Erkend opleider veiligheid"),
	("Steigerbouw: controle en gebruik", "Workshop", "Leverancier steigermaterieel"),
	("Werken met het BIM-model op de bouwplaats", "Workshop", "Eigen BIM-coördinator"),
	("Kwaliteitsborging in de praktijk", "Seminar", "Kwaliteitsborger"),
	("Verreiker en hoogwerker", "Workshop", "Erkend opleider veiligheid"),
)


def _bedrijven() -> list[str]:
	return [b["naam"] for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])]


def _mensen(bedrijf: str) -> list[frappe._dict]:
	return frappe.get_all("Employee", filters={"company": bedrijf, "status": "Active"}, fields=["name", "employee_name", "department", "reports_to", "user_id"], order_by="name")


def _verlof(rng: random.Random) -> dict:
	"""Feestdagenlijsten, kalenders, startsaldo, opbouw en aanvragen. Staan de verlofboekingen er al, dan haalt een
	volgende keer de opbouw in van wie haar in een afgelopen maand mist (wie geen cao heeft, bouwde eerder niets op) en
	maakt daarna de aanvragen van een bedrijf dat er nog te weinig heeft. Wie nog geen contract heeft, krijgt er eerst een
	(`demo_contracten`), met een startsaldo. De uitvoer telt wat er is gemaakt."""
	uit = {"kalenders": 0, "contracten": 0, "startsaldo": 0, "opbouw": 0, "ingehaald": 0, "aanvragen": 0}
	vandaag = getdate(today())
	jaar = vandaag.year
	uit["feestdagenlijsten"] = _feestdagenlijsten((jaar, jaar + 1))
	for j in (jaar, jaar + 1):
		personeel.kalenders_vooruit(j)
	for naam in frappe.get_all("Bedrijfskalender", filters={"status": "Concept", "jaar": jaar}, pluck="name"):
		personeel.kalender_vaststellen(naam)
	uit["kalenders"] = frappe.db.count("Bedrijfskalender")
	wettelijk = next((s for s in personeel.SOORTEN_IN_UREN if frappe.db.exists("Leave Type", s)), None)
	if not wettelijk:
		return uit
	bestond = bool(frappe.db.exists("Verlofboeking", {"soort": "Startsaldo"}))
	# Wie nog geen arbeidscontract heeft, krijgt er een; zonder contract geen rooster en geen opbouw.
	contracten = demo_contracten.aanvullen()
	uit["contracten"] = contracten["contracten"]
	nieuw = set()
	for bedrijf in _bedrijven():
		for m in _mensen(bedrijf):
			if not personeel.contract_op(m.name, today()) or frappe.db.exists("Verlofboeking", {"medewerker": m.name, "soort": "Startsaldo"}):
				continue
			personeel.boek(m.name, wettelijk, "Startsaldo", f"{jaar}-01-01", rng.choice((0, 8, 16, 24, 40)), opbouwjaar=jaar - 1, reden=demo.MERK)
			uit["startsaldo"] += 1
			nieuw.add(bedrijf)
	# Een eerdere versie gaf wie geen cao heeft het wettelijke recht in één correctie; de app bouwt het nu zelf op.
	frappe.db.delete("Verlofboeking", {"soort": "Correctie", "reden": ("like", f"Wettelijk recht %, geen cao ({demo.MERK})")})
	# De volle maanden van dit jaar; de lopende maand boekt de planner op de laatste dag. Wie de maand al heeft, blijft.
	for maand in range(1, vandaag.month + (vandaag == getdate(get_last_day(vandaag)))):
		uit["ingehaald" if bestond else "opbouw"] += personeel.opbouw_maand(jaar, maand, alleen_ontbrekend=True)
	if not bestond:
		_aanvragen(rng, _bedrijven(), wettelijk, uit)
		return uit
	# Een bedrijf met te weinig aanvragen, of met mensen die net een contract kregen.
	achter = [b for b in _bedrijven() if b in nieuw or frappe.db.count("Leave Application", {"company": b, "description": ("like", f"%({demo.MERK})")}) < 2]
	_aanvragen(rng, achter, wettelijk, uit)
	return uit | {"bestond_al": True, "alsnog": achter}


def _feestdagenlijsten(jaren) -> int:
	"""Elk bedrijf van de groep krijgt per jaar een feestdagenlijst van Frappe HR voor het hele bedrijf (Holiday List
	Assignment op het bedrijf). Een medewerker met een cao heeft de lijst van zijn bedrijfskalender en die gaat voor;
	wie geen cao heeft (de holding, de installateur, het materieelbedrijf, de sonderingen), valt op deze terug. Zonder
	lijst weigert Frappe HR een verlofaanvraag."""
	if not frappe.db.exists("DocType", "Holiday List Assignment"):
		return 0
	aantal = 0
	for bedrijf in _bedrijven():
		for jaar in jaren:
			naam = f"Feestdagen {bedrijf} {jaar}"[:140]
			if not frappe.db.exists("Holiday List", naam):
				lijst = frappe.new_doc("Holiday List")
				lijst.update({"holiday_list_name": naam, "from_date": f"{jaar}-01-01", "to_date": f"{jaar}-12-31"})
				# Zonder cao: de algemeen erkende feestdagen. Goede Vrijdag is dat niet, Bevrijdingsdag alleen in een lustrumjaar.
				lijst.set("holidays", [{"holiday_date": d, "description": n, "weekly_off": 0} for d, n in sorted(personeel.feestdagen_nl(jaar).items()) if n != "Goede Vrijdag" and (n != "Bevrijdingsdag" or jaar % 5 == 0)])
				lijst.insert(ignore_permissions=True)
			if frappe.db.exists("Holiday List Assignment", {"applicable_for": "Company", "assigned_to": bedrijf, "holiday_list": naam, "docstatus": 1}):
				continue
			toewijzing = frappe.get_doc({"doctype": "Holiday List Assignment", "applicable_for": "Company", "assigned_to": bedrijf, "holiday_list": naam, "from_date": f"{jaar}-01-01"})
			toewijzing.insert(ignore_permissions=True)
			toewijzing.submit()
			aantal += 1
	return aantal


def _aanvragen(rng: random.Random, bedrijven: list[str], wettelijk: str, uit: dict) -> None:
	"""Per bedrijf bij een derde van de mensen een opname in het verleden en bij de helft daarvan een open aanvraag."""
	jaar = getdate(today()).year
	for bedrijf in bedrijven:
		mensen = [m for m in _mensen(bedrijf) if personeel.contract_op(m.name, today())]
		for m in rng.sample(mensen, min(len(mensen), max(1, len(mensen) // 3))):
			# Eén opname in het verleden (goedgekeurd), en bij de helft een aanvraag die nog open staat.
			for toekomst in (False, True):
				if toekomst and rng.random() < 0.5:
					continue
				start = add_days(today(), rng.randint(7, 60) if toekomst else -rng.randint(20, 200))
				start = add_days(start, -getdate(start).weekday())  # maandag
				eind = add_days(start, rng.choice((0, 1, 4, 4, 9, 11)))
				if getdate(start).year != jaar and not toekomst:
					continue
				status = "Open" if toekomst else rng.choices(("Approved", "Rejected"), (9, 1))[0]
				# Een aanvraag die Frappe HR weigert (overlap, te weinig saldo) slaan we over.
				frappe.db.savepoint("verlof")
				try:
					doc = frappe.get_doc(
						{"doctype": "Leave Application", "employee": m.name, "company": bedrijf, "leave_type": wettelijk, "from_date": start, "to_date": eind, "status": status, "description": rng.choice(("Vakantie", "Lang weekend", "Verhuizing", "Schoolvakantie", "Vrije dag")) + f" ({demo.MERK})", "posting_date": add_days(start, -rng.randint(10, 40)), "follow_via_email": 0}
					)
					doc.flags.ignore_permissions = True
					doc.insert()
					if status != "Open":
						doc.submit()
					uit["aanvragen"] += 1
				except frappe.ValidationError as fout:
					frappe.db.rollback(save_point="verlof")
					reden = frappe.utils.strip_html(str(fout))[:90]
					uit.setdefault("overgeslagen", {})[reden] = uit.get("overgeslagen", {}).get(reden, 0) + 1
					frappe.clear_messages()


def _inkoop(rng: random.Random) -> dict:
	"""Per aanvraag drie leveranciers, twee of drie met een offerte: zo is er iets te vergelijken."""
	uit = {"offerteaanvragen": 0, "leveranciersoffertes": 0}
	if frappe.db.exists("Request for Quotation", {"message_for_supplier": ("like", f"%{demo.MERK}%")}):
		return uit | {"bestond_al": True}
	bouw = next((b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "bouw" and frappe.db.exists("Company", b["naam"])), None)
	leveranciers = frappe.get_all("Supplier", filters={"disabled": 0}, pluck="name", order_by="name")
	projecten = frappe.get_all("Project", filters={"company": bouw, "status": "Open"}, pluck="name", order_by="name") if bouw else []
	magazijn = (frappe.db.get_value("Warehouse", {"company": bouw, "is_group": 0, "warehouse_type": ("!=", "Transit")}, "name") or frappe.db.get_value("Warehouse", {"company": bouw, "is_group": 0}, "name")) if bouw else None
	if not bouw or len(leveranciers) < 3 or not projecten or not magazijn:
		return uit
	for nummer, (titel, artikelen) in enumerate(AANVRAGEN):
		codes = [demo._artikel(a) for a in artikelen]
		project, datum = projecten[nummer % len(projecten)], add_days(today(), -rng.randint(3, 45))
		gekozen = rng.sample(leveranciers, 3)
		hoeveel = {c: rng.choice((1, 1, 12, 40, 120)) for c in codes}
		eenheid = {c: frappe.db.get_value("Item", c, "stock_uom") for c in codes}
		rfq = frappe.get_doc(
			{
				"doctype": "Request for Quotation", "company": bouw, "transaction_date": datum, "schedule_date": add_days(datum, 21), "message_for_supplier": f"{titel}. Graag uw prijs en levertijd. ({demo.MERK})",
				"suppliers": [{"supplier": s} for s in gekozen],
				"items": [{"item_code": c, "qty": hoeveel[c], "schedule_date": add_days(datum, 21), "warehouse": magazijn, "project_name": project, "uom": eenheid[c], "stock_uom": eenheid[c], "conversion_factor": 1} for c in codes],
			}
		)
		rfq.flags.ignore_permissions = True
		rfq.insert()
		uit["offerteaanvragen"] += 1
		basis = rng.randint(1800, 42000)
		for s in gekozen[: rng.choice((2, 3, 3))]:
			sq = frappe.get_doc(
				{
					"doctype": "Supplier Quotation", "company": bouw, "supplier": s, "transaction_date": add_days(datum, rng.randint(2, 12)), "valid_till": add_days(datum, 60), "title": titel,
					"items": [{"item_code": c, "qty": hoeveel[c], "rate": round(basis * rng.uniform(0.9, 1.18) / hoeveel[c], 2), "warehouse": magazijn, "project": project, "request_for_quotation": rfq.name, "uom": eenheid[c], "stock_uom": eenheid[c], "conversion_factor": 1} for c in codes],
				}
			)
			sq.flags.ignore_permissions = True
			sq.insert()
			uit["leveranciersoffertes"] += 1
	return uit


def _meldingen(rng: random.Random) -> dict:
	if frappe.db.exists("Issue", {"description": ("like", f"%{demo.MERK}%")}):
		return {"bestond_al": True}
	for soort in {v[0] for v in VRAGEN}:
		if not frappe.db.exists("Issue Type", soort):
			frappe.get_doc({"doctype": "Issue Type", "__newname": soort}).insert(ignore_permissions=True)
	aantal = 0
	for bedrijf in _bedrijven():
		klanten = frappe.get_all("Project", filters={"company": bedrijf, "customer": ("is", "set")}, fields=["name", "customer"], order_by="name", limit=40)
		for p in rng.sample(klanten, min(len(klanten), 6)):
			soort, onderwerp, prioriteit = rng.choice(VRAGEN)
			dagen = rng.randint(0, 120)
			status = "Open" if dagen < 6 else rng.choices(("Closed", "Resolved", "Replied", "On Hold"), (6, 2, 2, 1))[0]
			doc = frappe.get_doc(
				{"doctype": "Issue", "subject": onderwerp, "company": bedrijf, "customer": p.customer, "project": p.name, "issue_type": soort, "priority": prioriteit if frappe.db.exists("Issue Priority", prioriteit) else None, "status": status, "opening_date": add_days(today(), -dagen), "description": f"{onderwerp}. ({demo.MERK})"}
			)
			doc.flags.ignore_permissions = True
			doc.insert()
			aantal += 1
	return {"meldingen": aantal}


def _werving(rng: random.Random) -> dict:
	"""Vacatures met sollicitanten, en daarbij de gesprekken, beoordelingen, assessments en vervolgacties. Een volgende
	keer komt erbij wat nog ontbreekt: een vacature uit de lijst die er niet is, sollicitanten tot het aantal van de
	vacature, en gesprekken voor wie er nog geen heeft."""
	uit = {"bestond_al": True} if frappe.db.exists("Job Opening", {"description": ("like", f"%{demo.MERK}%")}) else {}
	uit.update(_vacatures(rng))
	uit.update(_gesprekken())
	return uit


def _vacatures(rng: random.Random) -> dict:
	uit = {"vacatures": 0, "sollicitanten": 0}
	bedrijven = _bedrijven()
	sleutels = {b["sleutel"]: b["naam"] for b in demo.BEDRIJVEN if b["naam"] in bedrijven}
	for nummer, titel in enumerate(VACATURES):
		if not frappe.db.exists("Designation", titel):
			frappe.get_doc({"doctype": "Designation", "designation_name": titel}).insert(ignore_permissions=True)
		naam = frappe.db.get_value("Job Opening", {"designation": titel, "description": ("like", f"%{demo.MERK}%")}, "name")
		nieuw = not naam
		if nieuw:
			bedrijf = sleutels.get(VACATURE_BEDRIJF.get(titel)) or bedrijven[(nummer + 1) % len(bedrijven)]
			vacature = frappe.get_doc(
				{"doctype": "Job Opening", "job_title": titel, "company": bedrijf, "designation": titel, "status": "Open", "posted_on": add_days(today(), -rng.randint(10, 90)), "description": f"Wij zoeken een {titel.lower()} voor onze vestiging. ({demo.MERK})"}
			)
			vacature.flags.ignore_permissions = True
			vacature.insert()
			naam = vacature.name
			uit["vacatures"] += 1
		# Frappe HR neemt op een gesloten vacature geen sollicitant meer aan: die blijft zoals ze is.
		if frappe.db.get_value("Job Opening", naam, "status") == "Open":
			uit["sollicitanten"] += _sollicitanten(naam, titel)
		if nieuw and titel in VERVULD:  # vervuld: sluiten kan pas als de sollicitanten erin staan
			frappe.db.set_value("Job Opening", naam, "status", "Closed")
	return uit


def _sollicitanten(vacature: str, titel: str) -> int:
	"""Vult de vacature aan tot haar aantal sollicitanten (zes tot veertien, per vacature vast). Elke sollicitant heeft
	een eigen reeks, zodat dezelfde vacature altijd dezelfde mensen krijgt."""
	doel = random.Random(f"werving-aantal-{titel}").randint(6, 14)
	er = frappe.db.count("Job Applicant", {"job_title": vacature})
	gemaakt = 0
	for nummer in range(er, doel):
		eigen = random.Random(f"werving-{titel}-{nummer}")
		vrouw = eigen.random() < 0.3
		voornaam, achternaam = eigen.choice(demo.VOORNAMEN_V if vrouw else demo.VOORNAMEN_M), eigen.choice(demo.ACHTERNAMEN)
		basis = f"{frappe.scrub(voornaam)}.{frappe.scrub(achternaam).replace('_', '')}"
		adres = next(a for a in (f"{basis}{eigen.randint(10, 99)}@{DOMEIN}" for _i in range(50)) if not frappe.db.exists("Job Applicant", {"email_id": a}))
		status = eigen.choices(("Open", "Replied", "Hold", "Accepted", "Rejected"), (4, 3, 1, 1, 3))[0]
		doc = frappe.get_doc(
			{"doctype": "Job Applicant", "applicant_name": f"{voornaam} {achternaam}", "email_id": adres, "job_title": vacature, "designation": titel, "status": status, "cover_letter": f"Sollicitatie op de vacature {titel}. ({demo.MERK})"}
		)
		doc.flags.ignore_permissions = True
		doc.insert()
		gemaakt += 1
	return gemaakt


def _profiel(functie: str) -> list[str]:
	"""De competenties van de functie: wat er nog niet bij staat, komt erbij (en de Skill zelf als die er niet is)."""
	doc = frappe.get_doc("Designation", functie)
	er = {r.skill for r in doc.skills}
	nieuw = [s for s in COMPETENTIES.get(functie, ()) if s not in er]
	for skill in nieuw:
		if not frappe.db.exists("Skill", skill):
			frappe.get_doc({"doctype": "Skill", "skill_name": skill, "description": f"{skill} ({demo.MERK})"}).insert(ignore_permissions=True)
		doc.append("skills", {"skill": skill})
	if nieuw:
		doc.save(ignore_permissions=True)
	return [r.skill for r in doc.skills]


def _gespreksronde(ronde: str, functie: str, profiel: list[str]) -> str:
	"""Een soort gesprek van Frappe HR per ronde en functie, met de competenties van de functie als verwachte set: zo
	toont het beoordelingsvenster van een gesprek de competenties van het functieprofiel."""
	naam = f"{ronde} {functie}"
	if not frappe.db.exists("Interview Type", naam):
		frappe.get_doc(
			{"doctype": "Interview Type", "interview_type_name": naam, "designation": functie, "description": f"{ronde} voor de functie {functie}. ({demo.MERK})", "expected_skill_set": [{"skill": s} for s in profiel]}
		).insert(ignore_permissions=True)
	return naam


def _gebruikers(bedrijf: str) -> list[str]:
	"""Actieve medewerkers van het bedrijf met een gebruiker die aan staat: interviewers en wie een actie oppakt."""
	return frappe.db.sql_list(
		"""select distinct e.user_id from `tabEmployee` e join `tabUser` u on u.name = e.user_id where e.company = %s and e.status = 'Active' and u.enabled = 1 order by e.user_id""",
		bedrijf,
	)


def _score(rng: random.Random, sterk: bool) -> float:
	"""Een score in tienden tussen nul en één, zoals de sterren van Frappe HR (halve sterren)."""
	return round(min(1.0, max(0.1, rng.gauss(0.78 if sterk else 0.52, 0.14))), 1)


def _gesprekken() -> dict:
	"""Per vacature van de demo: het functieprofiel, en per sollicitant zonder gesprek de gesprekken met 1–2
	interviewers, hun beoordeling per competentie en vervolgacties; bij een deel een assessment. Wie al een gesprek of
	een assessment heeft, wordt overgeslagen: een tweede keer maakt niets dubbel."""
	uit = {"competenties": 0, "gesprekken": 0, "beoordelingen": 0, "assessments": 0, "vervolgacties": 0}
	vandaag = getdate(today())
	for v in frappe.get_all("Job Opening", filters={"description": ("like", f"%{demo.MERK}%")}, fields=["name", "company", "designation"], order_by="name"):
		if not v.designation:
			continue
		voor = frappe.db.count("Designation Skill", {"parent": v.designation, "parenttype": "Designation"})
		profiel = _profiel(v.designation)
		uit["competenties"] += len(profiel) - voor
		if not profiel:
			continue
		rondes = [_gespreksronde(r, v.designation, profiel) for r in GESPREKSRONDES]
		mensen = _gebruikers(v.company)
		for s in frappe.get_all("Job Applicant", filters={"job_title": v.name}, fields=["name", "status"], order_by="name"):
			# Per sollicitant een eigen reeks: of hij een gesprek of een assessment krijgt, valt elke keer hetzelfde uit.
			eigen = random.Random(f"werving-{s.name}")
			sterk = s.status in ("Accepted", "Replied", "Shortlisted")
			aantal = _aantal_gesprekken(eigen, s.status)
			assessment = s.status in ("Replied", "Hold", "Accepted", "Shortlisted") and eigen.random() < 0.6
			if aantal and not frappe.db.exists("Interview", {"job_applicant": s.name}):
				for nummer in range(aantal):
					beoordelingen, acties = _gesprek(eigen, s, v, rondes[nummer], profiel, mensen, sterk, eerste=nummer == 0 and aantal > 1)
					uit["gesprekken"] += 1
					uit["beoordelingen"] += beoordelingen
					uit["vervolgacties"] += acties
			if assessment and not frappe.db.exists("Assessment", {"sollicitant": s.name}):
				_assessment(eigen, s, v, profiel, sterk, vandaag)
				uit["assessments"] += 1
	return uit


def _aantal_gesprekken(rng: random.Random, status: str) -> int:
	return {"Accepted": 2, "Replied": 1, "Hold": 1, "Rejected": 1, "Shortlisted": 2}.get(status, 1 if rng.random() < 0.5 else 0)


def _gesprek(rng, s, v, ronde, profiel, mensen, sterk, eerste=False) -> tuple[int, int]:
	"""Eén gesprek. Wie nog open staat, krijgt een gesprek in de komende twee weken; de anderen een gesprek dat geweest
	is, met een beoordeling per interviewer (het eerste van twee ruim voor het tweede). Een afgerond gesprek (aangenomen
	of afgewezen) wordt ingediend."""
	toekomst = s.status == "Open"
	dag = add_days(today(), rng.randint(2, 14) if toekomst else -rng.randint(25, 45) if eerste else -rng.randint(3, 20))
	interviewers = rng.sample(mensen, min(len(mensen), rng.choice((1, 2)))) if mensen else []
	status = "Pending" if toekomst else {"Accepted": "Cleared", "Rejected": "Rejected"}.get(s.status, "Under Review")
	van, tot = rng.choice((("09:00:00", "10:00:00"), ("10:30:00", "11:30:00"), ("13:30:00", "14:30:00"), ("15:00:00", "16:00:00")))
	doc = frappe.get_doc(
		{
			"doctype": "Interview", "interview_type": ronde, "job_applicant": s.name, "job_opening": v.name, "scheduled_on": dag, "from_time": van, "to_time": tot,
			"status": status, "interview_details": [{"interviewer": u} for u in interviewers], "interview_summary": f"Gesprek over de functie {v.designation}. ({demo.MERK})",
		}
	)
	acties = 0
	if not toekomst and mensen:
		for actie in rng.sample(VERVOLGACTIES[:-1] if s.status != "Rejected" else VERVOLGACTIES[-1:], 1 if s.status == "Rejected" else rng.choice((1, 2))):
			gedaan = status in ("Cleared", "Rejected") and rng.random() < 0.6
			doc.append("xyz_vervolgacties", {"actie": actie, "wie": rng.choice(mensen), "uiterlijk": add_days(today(), rng.randint(-5, 10)), "status": "Gedaan" if gedaan else "Open", "opmerking": f"({demo.MERK})"})
			acties += 1
	doc.flags.ignore_permissions = True
	doc.insert()
	beoordelingen = 0
	if not toekomst:
		for u in interviewers:
			# Soms laat een interviewer een competentie open: die staat dan als nog niet beoordeeld bij de sollicitant.
			overslaan = rng.choice(profiel) if rng.random() < 0.3 else None
			fb = frappe.get_doc(
				{
					"doctype": "Interview Feedback", "interview": doc.name, "interviewer": u, "job_applicant": s.name, "interview_type": ronde, "result": "Rejected" if s.status == "Rejected" else "Cleared",
					"skill_assessment": [{"skill": sk, "rating": _score(rng, sterk)} for sk in profiel if sk != overslaan], "feedback": f"Indruk uit het gesprek. ({demo.MERK})",
				}
			)
			fb.flags.ignore_permissions = True
			fb.insert()
			fb.submit()
			beoordelingen += 1
	if status in ("Cleared", "Rejected"):
		doc.reload()
		doc.submit()
	return beoordelingen, acties


def _assessment(rng, s, v, profiel, sterk, vandaag) -> None:
	soort = rng.choice(("Capaciteiten", "Persoonlijkheid", "Vakkennis", "Praktijkproef", "Referentiecheck"))
	scores = [{"skill": sk, "rating": _score(rng, sterk)} for sk in rng.sample(profiel, min(len(profiel), rng.randint(2, 4)))]
	gemiddelde = sum(r["rating"] for r in scores) / len(scores)
	doc = frappe.get_doc(
		{
			"doctype": "Assessment", "sollicitant": s.name, "vacature": v.name, "functie": v.designation, "soort": soort, "aanbieder": rng.choice(AANBIEDERS), "datum": add_days(vandaag, -rng.randint(1, 30)),
			"uitslag": "Geschikt" if gemiddelde >= 0.7 else "Twijfel" if gemiddelde >= 0.5 else "Niet geschikt", "scores": scores, "advies": f"Advies van de aanbieder op basis van de {soort.lower()}. ({demo.MERK})",
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	doc.submit()


def _wagenpark(rng: random.Random) -> dict:
	if frappe.db.exists("Vehicle", {"location": ("like", f"%{demo.MERK}%")}):
		return {"bestond_al": True}
	aantal = 0
	for bedrijf in _bedrijven():
		mensen = _mensen(bedrijf)
		for m in rng.sample(mensen, min(len(mensen), max(1, len(mensen) // 4))):
			merk, model, brandstof = rng.choice(AUTOS)
			# Een kenteken dat niet kan bestaan: de reeks DM- (demonstratie) is nooit uitgegeven in deze vorm.
			kenteken = f"DM-{rng.randint(100, 999)}-{rng.choice('BDFGHJKLNPRSTVXZ')}{rng.choice('BDFGHJKLNPRSTVXZ')}"
			if frappe.db.exists("Vehicle", kenteken):
				continue
			doc = frappe.get_doc(
				{"doctype": "Vehicle", "license_plate": kenteken, "make": merk, "model": model, "company": bedrijf, "last_odometer": rng.randint(8000, 190000), "uom": "Km" if frappe.db.exists("UOM", "Km") else frappe.db.get_value("UOM", {}, "name"), "fuel_type": brandstof, "employee": m.name, "acquisition_date": add_months(today(), -rng.randint(6, 70)), "location": f"Zwolle ({demo.MERK})", "vehicle_value": rng.randint(18000, 52000)}
			)
			doc.flags.ignore_permissions = True
			doc.insert()
			aantal += 1
	return {"voertuigen": aantal}


def _opleidingen(rng: random.Random) -> dict:
	if frappe.db.exists("Training Event", {"introduction": ("like", f"%{demo.MERK}%")}):
		return {"bestond_al": True}
	aantal = 0
	bedrijven = _bedrijven()
	for nummer, (naam, soort, opleider) in enumerate(CURSUSSEN):
		bedrijf = bedrijven[(nummer + 1) % len(bedrijven)]
		mensen = _mensen(bedrijf)
		if not mensen:
			continue
		dag = add_days(today(), rng.randint(-150, 60))
		doc = frappe.get_doc(
			{
				"doctype": "Training Event", "event_name": f"{naam} {getdate(dag).strftime('%Y-%m')} {bedrijf.split(' ')[1]}", "company": bedrijf, "type": soort, "level": "Beginner", "trainer_name": opleider, "location": "Kantine hoofdkantoor",
				"start_time": f"{dag} 08:30:00", "end_time": f"{dag} 16:00:00", "event_status": "Scheduled" if getdate(dag) >= getdate(today()) else "Completed", "introduction": f"{naam}. ({demo.MERK})",
				"employees": [{"employee": m.name, "status": "Open" if getdate(dag) >= getdate(today()) else "Completed"} for m in rng.sample(mensen, min(len(mensen), rng.randint(4, 9)))],
			}
		)
		doc.flags.ignore_permissions = True
		doc.flags.ignore_mandatory = True
		doc.insert()
		aantal += 1
	return {"opleidingen": aantal}


def _flexplekken(rng: random.Random) -> dict:
	if frappe.db.exists("Flexplek", {}):
		return {"bestond_al": True}
	holding = next((b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "holding" and frappe.db.exists("Company", b["naam"])), None)
	advies = next((b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "advies" and frappe.db.exists("Company", b["naam"])), None)
	mensen = [m for b in (holding, advies) if b for m in _mensen(b)][:18]
	personen = []
	for nummer, m in enumerate(mensen):
		dagen = {f"dag_{d}": rng.choices(("Kantoor", "Thuis", "Keuze"), (5, 2, 2))[0] for d in ("ma", "di", "wo", "do", "vr")}
		if frappe.db.exists("Flexplek Persoon", m.employee_name):
			continue
		frappe.get_doc({"doctype": "Flexplek Persoon", "naam": m.employee_name, "gebruiker": m.user_id, "actief": 1, "volgorde": nummer, **dagen}).insert(ignore_permissions=True)
		personen.append(m.employee_name)
	plekken = []
	for ruimte, aantal in (("Kantoortuin", 8), ("Stilteruimte", 2), ("Projectkamer", 4)):
		for i in range(1, aantal + 1):
			plek = f"{ruimte} {i}"
			frappe.get_doc({"doctype": "Flexplek", "plek": plek, "ruimte": ruimte, "omschrijving": "Twee schermen en een zit-stabureau" if ruimte == "Kantoortuin" else "", "actief": 1, "volgorde": len(plekken)}).insert(ignore_permissions=True)
			plekken.append(plek)
	boekingen = 0
	for d in range(0, 14):
		dag = add_days(today(), d)
		if getdate(dag).weekday() > 4:
			continue
		vrij = plekken[:]
		rng.shuffle(vrij)
		for p in personen:
			status = rng.choices(("Kantoor", "Thuis", "Afwezig"), (6, 3, 1))[0]
			frappe.get_doc({"doctype": "Flexplekboeking", "persoon": p, "datum": dag, "status": status, "werkplek": vrij.pop() if status == "Kantoor" and vrij else None}).insert(ignore_permissions=True)
			boekingen += 1
	return {"personen": len(personen), "plekken": len(plekken), "boekingen": boekingen}


def _loon() -> dict:
	"""De aanlevering voor het loonpakket van de drie afgelopen maanden, per bedrijf met weekstaten."""
	from openaec_bouw import loonkoppeling

	if frappe.db.exists("Loonaanlevering", {}):
		return {"bestond_al": True}
	aantal = 0
	for bedrijf in _bedrijven():
		if not frappe.db.exists("Weekstaat", {"bedrijf": bedrijf}):
			continue
		for terug in (3, 2, 1):
			maand = add_months(today(), -terug)
			gemaakt = loonkoppeling.maak(bedrijf=bedrijf, van=str(get_first_day(maand)), tot=str(get_last_day(maand)))
			if not gemaakt["regels"]:  # geen weekstaten in die maand: een lege aanlevering laat niets zien
				frappe.delete_doc("Loonaanlevering", gemaakt["naam"], ignore_permissions=True, force=True)
				continue
			aantal += 1
	return {"aanleveringen": aantal}


def maak(zaad: int = 2026) -> dict:
	"""Vult wat nog leeg is; elk deel slaat zichzelf over als het er al staat."""
	frappe.only_for("System Manager")
	if not _bedrijven():
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	uit = {}
	# Verzonnen gegevens mailen niemand: de taken van de vervolgacties en de verlofaanvragen sturen geen e-mail.
	stil, frappe.flags.mute_emails = frappe.flags.mute_emails, True
	try:
		for naam, deel in (("verlof", _verlof), ("inkoop", _inkoop), ("meldingen", _meldingen), ("werving", _werving), ("wagenpark", _wagenpark), ("opleidingen", _opleidingen), ("flexplekken", _flexplekken)):
			uit[naam] = deel(random.Random(f"{zaad}-dagelijks-{naam}"))
			frappe.db.commit()
		uit["loon"] = _loon()
		frappe.db.commit()
	finally:
		frappe.flags.mute_emails = stil
	return uit
