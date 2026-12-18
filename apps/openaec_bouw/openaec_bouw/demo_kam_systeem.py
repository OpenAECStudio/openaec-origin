"""Het demonstratiebedrijf, deel KAM-systeem: wat de certificaten van de bedrijven verder veronderstellen. Per bedrijf,
passend bij wat het doet: het verbruik voor de CO2-footprint, V&G-plannen en taakrisicoanalyses op de werken, de
auditplanning met een bevinding, de directiebeoordeling, beoordeelde leveranciers, tevreden en ontevreden klanten, de
registers van wettelijke eisen, milieuaspecten en gevaarlijke stoffen, en een noodplan met een oefening.

Alles is verzonnen. `demo_kam.maak` roept dit aan; los kan ook:

    bench --site <site> execute openaec_bouw.demo_kam_systeem.maak
"""

import random

import frappe
from frappe.utils import add_days, add_months, add_years, get_last_day, getdate, today

from openaec_bouw import demo, demo_kam, kam, kam_systeem, mogelijkheden, veiligheid

BOUWPLAATS = ("bouw", "installatie", "sonderingen", "hout", "materieel")
# Verbruik per maand, van-tot. Een kantoor stookt en rijdt; een bouwer verbruikt vooral diesel.
VERBRUIK = {
	"holding": {"Aardgas": (250, 700), "Elektriciteit (groen, Nederlands)": (2500, 3500), "Benzine": (150, 300), "Vliegreizen": (0, 1500), "Woon-werkverkeer": (2500, 4000)},
	"advies": {"Aardgas": (200, 600), "Elektriciteit (grijs)": (1800, 2600), "Benzine": (200, 450), "Zakelijke kilometers privéauto": (1500, 4000), "Openbaar vervoer": (800, 2500)},
	"bouw": {"Diesel": (5500, 9000), "Benzine": (300, 700), "Aardgas": (400, 1400), "Elektriciteit (grijs)": (7000, 12000), "Woon-werkverkeer": (9000, 14000)},
	"installatie": {"Diesel": (2200, 3600), "Aardgas": (300, 900), "Elektriciteit (groen, Nederlands)": (3000, 4500), "Zakelijke kilometers privéauto": (500, 1500)},
	"sonderingen": {"Diesel": (1800, 3200), "Elektriciteit (grijs)": (600, 1100), "LPG": (0, 200)},
	"hout": {"Diesel": (900, 1600), "Elektriciteit (grijs)": (9000, 15000), "Stadswarmte": (10, 45), "Aardgas": (0, 300)},
	"materieel": {"Diesel": (3000, 5200), "LPG": (200, 600), "Elektriciteit (grijs)": (2500, 4000), "Aardgas": (300, 1000)},
}
# Doel voor de uitstoot van het jaar (ton), en hoeveel interne audits en klachten.
EXTRA_DOELEN = {
	"holding": 60, "advies": 45, "bouw": 420, "installatie": 130, "sonderingen": 110, "hout": 150, "materieel": 220,
}
TAKEN = {
	"bouw": [
		("Dakplaten leggen met de kraan", [("Vallende last", "Dakplaat schiet uit de klem", "1", "3", "40", "Gekeurde klem; niemand onder de last; portofoon tussen kraan en dak"), ("Vallen van de dakrand", "Monteur werkt aan de open rand", "3", "3", "40", "Randbeveiliging vooraf; harnas aan de lijn tot de rand dicht is")]),
		("Sloop van een dragende binnenwand", [("Instorting", "De vloer erboven is niet gestempeld", "1", "2", "40", "Stempelplan van de constructeur; stempels vóór het slopen"), ("Kwartsstof", "Stof bij het slopen van kalkzandsteen", "6", "6", "3", "Natte sloop; FFP3; ruimte afschotten")]),
	],
	"installatie": [
		("Aansluiten van de hoofdverdeler", [("Elektrocutie", "Werken aan een deel onder spanning", "1", "3", "40", "Spanningsloos, vergrendeld en gemeten; werkverantwoordelijke tekent af")]),
		("Leidingwerk in de kruipruimte", [("Zuurstoftekort", "Besloten ruimte zonder ventilatie", "1", "2", "40", "Meten vóór binnengaan; mangatwacht; ventilator")]),
	],
	"sonderingen": [("Sonderen naast het spoor", [("Aanrijding", "Werk binnen de gevarenzone van het spoor", "0.5", "3", "100", "Werkplekbeveiliging via de beheerder; veiligheidsman aanwezig")])],
	"hout": [("Onderhoud aan de vierzijdige schaafmachine", [("Beknelling", "Machine start tijdens onderhoud", "1", "2", "40", "Uitschakelen, vergrendelen en labelen; sleutel bij de monteur")])],
	"materieel": [("Wisselen van een hijskabel", [("Beknelling", "Kabel onder spanning schiet los", "1", "2", "40", "Kraan drukloos en geblokkeerd; twee monteurs")])],
}
ALGEMENE_EISEN = [
	("RI&E en plan van aanpak", "Arbo", "Arbowet artikel 5", "Een actuele risico-inventarisatie met een plan van aanpak.", "RI&E jaarlijks herzien; het plan van aanpak staat bij de verbeteracties."),
	("Bedrijfshulpverlening", "Arbo", "Arbowet artikel 15", "Voldoende opgeleide bedrijfshulpverleners.", "BHV'ers per vestiging met een geldig certificaat; jaarlijkse oefening."),
	("Preventiemedewerker", "Arbo", "Arbowet artikel 13", "Een deskundige werknemer die helpt bij de arbozorg.", "Aangewezen met instemming van de personeelsvertegenwoordiging."),
	("Verwerking van persoonsgegevens", "Kwaliteit", "AVG artikel 30", "Een register van verwerkingen.", "Het register wordt bijgehouden door de holding."),
	("Scheiden van bedrijfsafval", "Milieu", "Activiteitenbesluit milieubeheer", "Afval gescheiden houden en afgeven.", "Papier, kunststof en restafval gescheiden; afvoer geregistreerd."),
	("Energiebesparing", "Milieu", "Omgevingswet, energiebesparingsplicht", "Maatregelen met een terugverdientijd tot vijf jaar uitvoeren.", ""),
]
EISEN = {
	"bouw": [
		("Kennisgeving bouwwerk", "Arbo", "Arbobesluit artikel 2.27", "Grote werken melden bij de Arbeidsinspectie.", "Volgt uit het V&G-plan van het werk."),
		("Veilig werken op hoogte", "Arbo", "Arbobesluit artikel 3.16", "Valgevaar vanaf 2,5 meter voorkomen.", "Randbeveiliging en steigerkeuring op elk werk."),
		("Kwartsstof", "Arbo", "Arbobesluit hoofdstuk 4", "Blootstelling aan respirabel kwarts onder de grenswaarde.", "Nat zagen of afzuiging aan de bron."),
		("Begeleidingsbrief bij afval", "Milieu", "Wet milieubeheer artikel 10.39", "Bij elk transport van bedrijfsafval een begeleidingsbrief.", "Nummer staat bij elke afvoer."),
		("Kwaliteitsborging voor het bouwen", "Kwaliteit", "Wkb", "Een dossier bevoegd gezag bij gereedmelding.", "Het borgingsplan en het dossier staan bij het project."),
	],
	"installatie": [
		("Werken aan elektrische installaties", "Arbo", "Arbobesluit artikel 3.5, NEN 3140", "Alleen aangewezen en deskundige personen.", "Aanwijzingen op schrift; certificaten bij de medewerker."),
		("Lekcontrole koudemiddelen", "Milieu", "F-gassenverordening (EU) 2024/573", "Periodieke lekcontrole en een logboek per installatie.", "Logboek bij elke installatie in onderhoud."),
		("Legionellapreventie", "Kwaliteit", "Drinkwaterbesluit", "Tapwaterinstallaties veilig opleveren.", "Spoelen en beproeven volgens de BRL."),
	],
	"sonderingen": [
		("Graafmelding", "Arbo", "WIBON", "Vóór mechanisch grondroeren een KLIC-melding.", "Melding per werk, kaart in de wagen."),
		("Erkenning bodemintermediair", "Milieu", "Besluit bodemkwaliteit", "Veldwerk alleen door erkende bedrijven en geregistreerde personen.", "Erkenning en registraties zijn actueel."),
	],
	"hout": [
		("Houtstof", "Arbo", "Arbobesluit hoofdstuk 4", "Blootstelling aan hardhoutstof onder de grenswaarde.", ""),
		("Herkomst van hout", "Milieu", "Verordening (EU) 2023/1115", "Aantonen dat hout legaal en ontbossingsvrij is.", "Zorgvuldigheidsverklaring per partij."),
		("Keuring van machines", "Arbo", "Arbobesluit artikel 7.4a", "Arbeidsmiddelen periodiek keuren.", "Keuringen staan bij het materieel."),
	],
	"materieel": [
		("Keuring van hijs- en hefmiddelen", "Arbo", "Arbobesluit artikel 7.20", "Jaarlijkse keuring door een deskundige.", "Keuringen staan bij het materieel."),
		("Opslag van gevaarlijke stoffen", "Milieu", "PGS 15", "Opslag van verpakte gevaarlijke stoffen volgens de richtlijn.", "Vloeistofdichte kast met lekbak."),
	],
}
# Activiteit, aspect, effect, ernst, frequentie, beheersmaatregel.
ASPECTEN = {
	"bouw": [("Transport en materieel", "Dieselverbruik", "CO2 en stikstof", "3", "5", "Zuinige machines; elektrisch waar het kan"), ("Sloop en bouw", "Bouwafval", "Grondstoffen verloren", "3", "4", "Scheiden aan de bron"), ("Betonwerk", "Spoelwater", "Vervuiling van bodem en riool", "3", "2", ""), ("Bouwplaats", "Geluid", "Hinder voor de buurt", "2", "4", "")],
	"installatie": [("Koeltechniek", "Lekkage van koudemiddel", "Broeikasgas", "5", "2", ""), ("Servicebussen", "Brandstofverbruik", "CO2", "3", "5", "Routeplanning; elektrische bussen bij vervanging")],
	"hout": [("Zagerij", "Houtstof en spaanders", "Stof in de lucht, afval", "2", "5", ""), ("Verduurzamen", "Impregneermiddel", "Bodemverontreiniging bij morsen", "4", "3", "Vloeistofdichte vloer; lekbakken"), ("Drogen", "Energieverbruik", "CO2", "3", "5", "Warmte uit resthout")],
	"materieel": [("Werkplaats", "Afgewerkte olie", "Bodemverontreiniging", "4", "3", "Opvang en afgifte aan een erkende inzamelaar"), ("Wasplaats", "Afvalwater met olie", "Vervuiling van het riool", "3", "4", "Olie-afscheider, jaarlijks geleegd")],
	"sonderingen": [("Veldwerk", "Hydraulische olie", "Bodemverontreiniging bij lekkage", "4", "1", "")],
}
# Stof, signaalwoord, H-zinnen, CMR, beschermingsmiddelen, leeftijd van het blad in dagen (None = geen blad).
STOFFEN = {
	"bouw": [("PUR-schuim", "Gevaar", "H222, H332, H334, H351", 1, "Handschoenen, bril; alleen buiten of geventileerd", 400), ("Cement", "Gevaar", "H315, H318, H335", 0, "Handschoenen en bril", 900), ("Bekistingsolie", "", "H304", 0, "Handschoenen", 2300), ("Kwartshoudend zaagstof", "Gevaar", "H372", 1, "Nat zagen; FFP3", None)],
	"installatie": [("Koudemiddel R32", "Gevaar", "H220, H280", 0, "Bril en koudebestendige handschoenen; ventileren", 300), ("Soldeervloeimiddel", "Waarschuwing", "H315, H319", 0, "Handschoenen; afzuiging", 1200), ("PVC-lijm", "Gevaar", "H225, H319, H336", 0, "Ventileren; geen open vuur", 2000)],
	"hout": [("Houtverduurzamingsmiddel", "Gevaar", "H302, H317, H410", 0, "Chemicaliënhandschoenen; schort", 600), ("Hardhoutstof", "Gevaar", "H350i", 1, "Afzuiging aan de bron; P3", None), ("Houtlijm (PVAc)", "", "", 0, "", 1500)],
	"materieel": [("Diesel", "Gevaar", "H226, H304, H351", 1, "Handschoenen; lekbak", 500), ("Hydraulische olie", "", "H412", 0, "Handschoenen", 2500), ("Remmenreiniger", "Gevaar", "H222, H315, H336", 0, "Ventileren; bril", 700), ("Accuzuur", "Gevaar", "H314", 0, "Zuurbestendige handschoenen, gelaatsscherm", 1000)],
	"sonderingen": [("Diesel", "Gevaar", "H226, H304, H351", 1, "Handschoenen; lekbak", 500), ("Bentoniet", "", "", 0, "Stofmasker bij aanmaken", 800)],
	"holding": [("Toner", "", "", 0, "", 1400)],
	"advies": [("Toner", "", "", 0, "", 1400), ("Markeerverf", "Gevaar", "H222, H229", 0, "Buiten gebruiken", 900)],
}
VRAGEN = ("Kwaliteit van het werk", "Communicatie", "Planning en afspraken", "Netheid en veiligheid", "Nazorg")
SJABLOON = "Klanttevredenheid na oplevering"
KLACHTEN = {
	"bouw": ["Lekkage bij de dakgoot twee maanden na oplevering", "Bewoners niet op tijd geïnformeerd over de afsluiting van de straat"],
	"installatie": ["Warmtepomp maakt 's nachts te veel geluid"],
	"advies": ["Berekening kwam een week later dan afgesproken"],
}


def _is_er(doctype: str, bedrijf: str, **extra) -> bool:
	return bool(frappe.db.exists(doctype, {"bedrijf": bedrijf, **extra}))


def _gebruiker(bedrijf: str) -> str | None:
	return frappe.db.get_value("Employee", {"company": bedrijf, "status": "Active", "user_id": ("is", "set")}, "user_id")


def _procedure(afkorting: str, proces: str) -> str | None:
	return frappe.db.get_value("Quality Procedure", {"quality_procedure_name": f"{proces} ({afkorting})"}, "name")


def _co2(rng: random.Random, sleutel: str, bedrijf: str) -> int:
	if _is_er("CO2 Emissie", bedrijf):
		return 0
	gemaakt = 0
	for terug in range(12, 0, -1):
		datum = get_last_day(add_months(today(), -terug))
		for bron, (laag, hoog) in VERBRUIK[sleutel].items():
			hoeveel = rng.randint(laag, hoog)
			# Gas vooral in de winter.
			if bron in ("Aardgas", "Stadswarmte"):
				hoeveel = round(hoeveel * (1.6 if getdate(datum).month in (11, 12, 1, 2, 3) else 0.4))
			if hoeveel <= 0:
				continue
			frappe.get_doc({"doctype": "CO2 Emissie", "datum": datum, "bedrijf": bedrijf, "bron": bron, "hoeveelheid": hoeveel, "toelichting": demo.MERK}).insert(ignore_permissions=True)
			gemaakt += 1
	return gemaakt


def _risico(regel: tuple, wie: str | None) -> dict:
	o, g, w, b, e, m = regel
	return {"onderwerp": o, "gevaar": g, "waarschijnlijkheid": w, "blootstelling": b, "effect": e, "maatregel": m, "wie": wie}


def _vg_plannen(rng: random.Random, sleutel: str, bedrijf: str) -> int:
	if _is_er("VG Plan", bedrijf):
		return 0
	wie, gemaakt = _gebruiker(bedrijf), 0
	for nr, project in enumerate(frappe.get_all("Project", filters={"company": bedrijf, "status": "Open"}, pluck="name", order_by="name desc", limit=3)):
		groot = nr == 0
		doc = frappe.get_doc(
			{
				"doctype": "VG Plan",
				"project": project,
				"fase": "Uitvoering",
				"datum": add_days(today(), -rng.randint(30, 200)),
				"coordinator": wie,
				"mandagen": rng.randint(700, 2400) if groot else rng.randint(60, 400),
				"werkdagen": rng.randint(60, 220),
				"max_personen": rng.randint(8, 30),
				"kennisgeving_op": add_days(today(), -rng.randint(210, 260)) if groot else None,
				"afspraken": f"<p>Bouwplaatsregels, looproutes en het lossen van materiaal: zie de bouwplaatstekening. Bij een ongeval: 112, dan de uitvoerder. {demo.MERK}.</p>",
				"risicos": [_risico(r, wie) for r in demo_kam.RISICOS[sleutel][: 5 if groot else 3]],
			}
		).insert(ignore_permissions=True)
		# Het laatste plan is nog in de maak.
		if nr < 2 and wie and (doc.kennisgeving_op or not doc.kennisgeving_nodig):
			doc.status = "Vastgesteld"
			doc.save(ignore_permissions=True)
		gemaakt += 1
	return gemaakt


def _tra(rng: random.Random, sleutel: str, bedrijf: str) -> int:
	if _is_er("Taakrisicoanalyse", bedrijf):
		return 0
	wie, gemaakt = _gebruiker(bedrijf), 0
	projecten = frappe.get_all("Project", filters={"company": bedrijf, "status": "Open"}, pluck="name", order_by="name desc", limit=3) or [None]
	for werk, risicos in TAKEN.get(sleutel, []):
		doc = frappe.get_doc(
			{"doctype": "Taakrisicoanalyse", "soort": "TRA", "werkzaamheid": werk, "project": rng.choice(projecten), "bedrijf": bedrijf, "datum": add_days(today(), -rng.randint(5, 120)), "opgesteld_door": wie,
			 "opmerking": demo.MERK, "risicos": [_risico(r, wie) for r in risicos]}
		).insert(ignore_permissions=True)
		doc.status = "Akkoord"
		doc.save(ignore_permissions=True)
		gemaakt += 1
	for nr in range(6):
		ja = nr != 4  # één keer klopte het niet: het werk begon niet
		frappe.get_doc(
			{"doctype": "Taakrisicoanalyse", "soort": "LMRA", "werkzaamheid": rng.choice(demo_kam.ONDERWERPEN), "project": rng.choice(projecten), "bedrijf": bedrijf, "datum": add_days(today(), -rng.randint(0, 60)),
			 "opgesteld_door": wie, "lmra_begrepen": 1, "lmra_risicos": 1, "lmra_maatregelen": int(ja), "lmra_pbm": 1, "lmra_veilig": int(ja),
			 "opmerking": demo.MERK if ja else f"Randbeveiliging stond er nog niet; uitvoerder gebeld. {demo.MERK}"}
		).insert(ignore_permissions=True)
		gemaakt += 1
	return gemaakt


def _audits(rng: random.Random, sleutel: str, b: dict) -> dict:
	bedrijf, code = b["naam"], b["afkorting"]
	if _is_er("Interne Audit", bedrijf):
		return {"audits": 0, "bevindingen": 0}
	certificaat = frappe.db.get_value("Bedrijfscertificaat", {"bedrijf": bedrijf, "norm": ("like", "ISO 9001%")}, "name") or frappe.db.get_value("Bedrijfscertificaat", {"bedrijf": bedrijf}, "name")
	auditor = frappe.db.get_value("Employee", {"company": bedrijf, "status": "Active"}, "employee_name") or "Interne auditor"
	# Twee gedaan, één komt eraan; bij de bouwer is er één blijven liggen.
	plan = [("Inkoop en leveranciers", -rng.randint(150, 250), True), ("Opleiding en certificaten", -rng.randint(40, 120), True), ("Klachten en afwijkingen", rng.randint(20, 70), False)]
	if sleutel == "bouw":
		plan.append(("Documentbeheer", -20, False))
	uit = {"audits": 0, "bevindingen": 0}
	for proces, dagen, gedaan in plan:
		procedure = _procedure(code, proces)
		doc = frappe.get_doc(
			{"doctype": "Interne Audit", "onderwerp": proces, "bedrijf": bedrijf, "datum": add_days(today(), dagen), "bedrijfscertificaat": certificaat, "procedure": procedure, "auditor": auditor}
		).insert(ignore_permissions=True)
		uit["audits"] += 1
		if not gedaan:
			continue
		bevinding = procedure and proces == "Inkoop en leveranciers"
		if bevinding:
			kam_systeem.afwijking_uit_audit(doc.name, "Niet elke onderaannemer is dit jaar beoordeeld", f"<p>Steekproef van tien: bij drie ontbrak de beoordeling. {demo.MERK}.</p>")
			doc.reload()
			uit["bevindingen"] += 1
		doc.update({"status": "Uitgevoerd", "bevindingen": f"<p>{'Eén afwijking: niet elke onderaannemer is beoordeeld.' if bevinding else 'Het proces werkt zoals beschreven; geen afwijkingen.'} {demo.MERK}.</p>"})
		doc.save(ignore_permissions=True)
	return uit


def _directiebeoordeling(bedrijf: str) -> int:
	jaar = getdate(today()).year
	if frappe.db.exists("Quality Meeting", {"xyz_bedrijf": bedrijf, "xyz_soort": "Directiebeoordeling"}):
		return 0
	vorig = frappe.get_doc("Quality Meeting", kam_systeem.directiebeoordeling(bedrijf, jaar - 1, f"{jaar}-02-12"))
	vorig.update({"status": "Closed", "xyz_besluiten": f"<p>De doelen voor {jaar} zijn vastgesteld; extra aandacht voor toolboxdeelname en de beoordeling van onderaannemers. {demo.MERK}.</p>"})
	vorig.save(ignore_permissions=True)
	kam_systeem.directiebeoordeling(bedrijf, jaar)
	return 2


def _leveranciers(rng: random.Random, bedrijf: str) -> int:
	if _is_er("Leveranciersbeoordeling", bedrijf):
		return 0
	leveranciers = frappe.get_all("Supplier", filters={"disabled": 0, "supplier_name": ("!=", demo_kam.VERWERKER)}, pluck="name", order_by="name", limit=40)
	rng.shuffle(leveranciers)
	wie, gemaakt = _gebruiker(bedrijf), 0
	for nr, leverancier in enumerate(leveranciers[:7]):
		# De meesten doen het goed; één moet beter, één komt er niet meer in.
		basis = 1.6 if nr == 0 else 2.9 if nr == 1 else 4.2
		cijfers = {v: str(max(1, min(5, round(basis + rng.uniform(-0.7, 0.7))))) for v in kam_systeem.CIJFERS}
		toelichting = {0: "Werkte herhaald zonder valbeveiliging en leverde te laat.", 1: "Kwaliteit in orde, afspraken over planning worden niet altijd gehaald; over drie maanden opnieuw."}.get(nr, "")
		frappe.get_doc(
			{"doctype": "Leveranciersbeoordeling", "leverancier": leverancier, "bedrijf": bedrijf, "datum": add_days(today(), -rng.randint(10, 300)), "beoordelaar": wie, **cijfers,
			 "toelichting": f"{toelichting} {demo.MERK}".strip()}
		).insert(ignore_permissions=True)
		gemaakt += 1
	return gemaakt


def _sjabloon() -> str:
	if not frappe.db.exists("Quality Feedback Template", SJABLOON):
		frappe.get_doc({"doctype": "Quality Feedback Template", "template": SJABLOON, "parameters": [{"parameter": v} for v in VRAGEN]}).insert(ignore_permissions=True)
	return SJABLOON


def _klanten(rng: random.Random, sleutel: str, b: dict) -> dict:
	bedrijf = b["naam"]
	uit = {"beoordelingen": 0, "klachten": 0}
	if not frappe.db.exists("Quality Feedback", {"xyz_bedrijf": bedrijf}):
		sjabloon = _sjabloon()
		for project in frappe.get_all("Project", filters={"company": bedrijf, "status": "Completed"}, fields=["name", "customer"], order_by="name desc", limit=6):
			zuinig = rng.random() < 0.2
			frappe.get_doc(
				{
					"doctype": "Quality Feedback",
					"template": sjabloon,
					"document_type": "Customer" if project.customer else "User",
					"document_name": project.customer or "Administrator",
					"xyz_bedrijf": bedrijf,
					"xyz_project": project.name,
					"parameters": [{"parameter": v, "rating": str(rng.randint(2, 3) if zuinig else rng.randint(4, 5))} for v in VRAGEN],
				}
			).insert(ignore_permissions=True)
			uit["beoordelingen"] += 1
	procedure = _procedure(b["afkorting"], "Klachten en afwijkingen")
	if procedure and not frappe.db.exists("Non Conformance", {"xyz_bedrijf": bedrijf, "xyz_soort": "Klacht"}):
		klant = frappe.db.get_value("Project", {"company": bedrijf, "customer": ("is", "set")}, "customer")
		for nr, tekst in enumerate(KLACHTEN.get(sleutel, [])):
			frappe.get_doc(
				{"doctype": "Non Conformance", "subject": tekst, "procedure": procedure, "status": "Resolved" if nr else "Open", "xyz_bedrijf": bedrijf, "xyz_soort": "Klacht", "xyz_klant": klant,
				 "details": f"<p>{tekst}. {demo.MERK}.</p>", "corrective_action": "<p>Hersteld en met de klant besproken.</p>" if nr else None}
			).insert(ignore_permissions=True)
			uit["klachten"] += 1
	return uit


def _registers(rng: random.Random, sleutel: str, bedrijf: str) -> dict:
	uit = {"eisen": 0, "aspecten": 0, "stoffen": 0}
	wie = _gebruiker(bedrijf)
	if not _is_er("Wettelijke Eis", bedrijf):
		for onderwerp, thema, bron, eis, hoe in ALGEMENE_EISEN + EISEN.get(sleutel, []):
			# De meeste zijn dit jaar getoetst; een enkele is blijven liggen.
			getoetst = add_days(today(), -rng.randint(430, 520) if rng.random() < 0.12 else -rng.randint(20, 300))
			frappe.get_doc(
				{"doctype": "Wettelijke Eis", "bedrijf": bedrijf, "onderwerp": onderwerp, "thema": thema, "bron": bron, "eis": eis, "hoe_voldaan": hoe, "status": "Voldoet" if hoe else "Aandacht",
				 "verantwoordelijke": wie, "getoetst_op": getoetst}
			).insert(ignore_permissions=True)
			uit["eisen"] += 1
	if not _is_er("Milieuaspect", bedrijf):
		for activiteit, aspect, effect, ernst, frequentie, maatregel in ASPECTEN.get(sleutel, []):
			frappe.get_doc(
				{"doctype": "Milieuaspect", "bedrijf": bedrijf, "activiteit": activiteit, "aspect": aspect, "effect": effect, "ernst": ernst, "frequentie": frequentie,
				 "beheersmaatregel": maatregel or ("Zie het milieuzorgplan" if int(ernst) * int(frequentie) >= kam_systeem.SIGNIFICANT else "")}
			).insert(ignore_permissions=True)
			uit["aspecten"] += 1
	if not _is_er("Gevaarlijke Stof", bedrijf):
		for stof, woord, gevaren, cmr, pbm, dagen in STOFFEN.get(sleutel, []):
			frappe.get_doc(
				{"doctype": "Gevaarlijke Stof", "bedrijf": bedrijf, "stof": stof, "signaalwoord": woord, "gevaren": gevaren, "cmr": cmr, "pbm": pbm or ("Volgens het veiligheidsinformatieblad" if cmr else ""),
				 "vib_datum": add_days(today(), -dagen) if dagen else None, "opslag": "Kast gevaarlijke stoffen" if woord else "Magazijn"}
			).insert(ignore_permissions=True)
			uit["stoffen"] += 1
	return uit


def _noodplan(rng: random.Random, sleutel: str, b: dict) -> int:
	bedrijf = b["naam"]
	if _is_er("Noodplan", bedrijf):
		return 0
	plek = f"{'Kantoor' if sleutel in ('holding', 'advies') else 'Kantoor en werkplaats'} {b.get('plaats') or ''}".strip()
	plan = frappe.get_doc(
		{"doctype": "Noodplan", "bedrijf": bedrijf, "plek": plek, "datum": add_days(today(), -rng.randint(60, 300)), "verzamelplaats": "Parkeerplaats aan de voorzijde",
		 "noodnummers": "112\nBHV intern: 200\nArbodienst: 038 555 01 00 (demo)", "tekst": f"<p>Brand: sla alarm, waarschuw de BHV, verlaat het gebouw via de dichtstbijzijnde nooduitgang. {demo.MERK}.</p>"}
	).insert(ignore_permissions=True)
	plan.status = "Vastgesteld"
	plan.save(ignore_permissions=True)
	minuten = round(rng.uniform(3, 7), 1)
	frappe.get_doc(
		{"doctype": "Noodoefening", "soort": "Ontruiming", "datum": add_days(today(), -rng.randint(30, 200)), "status": "Gehouden", "noodplan": plan.name, "bedrijf": bedrijf, "deelnemers": rng.randint(5, 40), "minuten": minuten,
		 "bevindingen": f"Iedereen stond na {minuten:g} minuten op de verzamelplaats. {demo.MERK}.", "verbeterpunten": "De presentielijst hing niet bij de uitgang." if minuten > 5 else ""}
	).insert(ignore_permissions=True)
	if sleutel in BOUWPLAATS:
		frappe.get_doc({"doctype": "Noodoefening", "soort": "Eerste hulp", "datum": add_days(today(), rng.randint(14, 60)), "noodplan": plan.name, "bedrijf": bedrijf}).insert(ignore_permissions=True)
	return 1


def _doelen(sleutel: str, b: dict) -> int:
	"""De doelstellingen van het jaar krijgen de metingen uit dit deel erbij, met een nieuwe beoordeling."""
	naam = f"KAM {getdate(today()).year} {b['afkorting']}"
	if not frappe.db.exists("Quality Goal", naam):
		return 0
	doel = frappe.get_doc("Quality Goal", naam)
	al = {o.get("xyz_meting") for o in doel.objectives}
	nieuw = [
		("Minder CO2 dan vorig jaar", "CO2-uitstoot (ton)", str(EXTRA_DOELEN[sleutel])),
		("Interne audits volgens de planning", "Interne audits", "2"),
		("Klachten", "Klachten", "2"),
		("Tevreden klanten", "Klanttevredenheid (1-5)", "4"),
		("Elk jaar oefenen", "Noodoefeningen", "1"),
	]
	erbij = [(o, m, t) for o, m, t in nieuw if m not in al and not (m == "Klanttevredenheid (1-5)" and sleutel in ("holding", "materieel", "hout", "sonderingen"))]
	if not erbij:
		return 0
	for o, m, t in erbij:
		doel.append("objectives", {"objective": o, "xyz_meting": m, "target": t})
	doel.save(ignore_permissions=True)
	kam.beoordeel(naam)
	return len(erbij)


def maak(zaad: int = 2026) -> dict:
	"""De rest van het KAM-systeem bij de bedrijven van de groep. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	bedrijven = {b["sleutel"]: b for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])}
	if not bedrijven:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	rng = random.Random(f"{zaad}-kam-systeem")
	uit = {k: 0 for k in ("emissies", "vg_plannen", "tra", "audits", "bevindingen", "directiebeoordelingen", "leveranciers", "beoordelingen", "klachten", "eisen", "aspecten", "stoffen", "noodplannen", "doelen")}
	for sleutel in demo_kam.MEE:
		if sleutel not in bedrijven or not mogelijkheden.staat_aan(veiligheid.PAD, bedrijven[sleutel]["naam"]):
			continue
		b = bedrijven[sleutel]
		bedrijf = b["naam"]
		uit["emissies"] += _co2(rng, sleutel, bedrijf)
		if sleutel in ("bouw", "installatie"):
			uit["vg_plannen"] += _vg_plannen(rng, sleutel, bedrijf)
		if sleutel in BOUWPLAATS:
			uit["tra"] += _tra(rng, sleutel, bedrijf)
		for k, v in _audits(rng, sleutel, b).items():
			uit[k] += v
		uit["directiebeoordelingen"] += _directiebeoordeling(bedrijf)
		if sleutel in ("bouw", "installatie", "hout"):
			uit["leveranciers"] += _leveranciers(rng, bedrijf)
		for k, v in _klanten(rng, sleutel, b).items():
			uit[k] += v
		for k, v in _registers(rng, sleutel, bedrijf).items():
			uit[k] += v
		uit["noodplannen"] += _noodplan(rng, sleutel, b)
		uit["doelen"] += _doelen(sleutel, b)
	frappe.db.commit()
	return uit
