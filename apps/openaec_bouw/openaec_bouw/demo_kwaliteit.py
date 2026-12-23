"""Het demonstratiebedrijf, deel kwaliteitssysteem: elk bedrijf van de groep een eigen systeem, passend bij wat het
doet.

- **Handboek** als procedures (`Quality Procedure`): een handboek per bedrijf met de processen die daar spelen, elk met
  een proceseigenaar en de stappen.
- **Bedrijfscertificaten** (`Bedrijfscertificaat`): ISO 9001, VCA**, ISO 14001, de CO2-Prestatieladder, BRL's, FSC en
  PEFC, erkenningen. Met de audits van de afgelopen jaren; een audit met afwijkingen heeft `Non Conformance` bij de
  procedure waar het om ging. Een paar certificaten verlopen binnenkort of zijn verlopen.
- **Persoonscertificaten**: meer soorten dan de basis (`demo_veiligheid`), ook voor het adviesbureau en de holding.

De certificatie-instellingen zijn verzonnen; de normen en schema's bestaan echt, maar wat hier staat is geen echte
certificering.

    bench --site <site> execute openaec_bouw.demo_kwaliteit.maak
"""

import random

import frappe
from frappe.utils import add_days, add_years, getdate, today

from openaec_bouw import demo, mogelijkheden, veiligheid

INSTELLINGEN = ("Certificatie Noord BV", "Keurmerk Oost", "Instituut Borg en Toets", "Bureau Veldtoets")
ALGEMEEN = ("Directiebeoordeling", "Interne audit", "Documentbeheer", "Klachten en afwijkingen", "Inkoop en leveranciers", "Opleiding en certificaten")
# Per bedrijf: de eigen processen, de bedrijfscertificaten (norm, soort, scope, jaren geldig, stand) en de extra
# persoonscertificaten met het deel van de mensen dat ze heeft. Stand: "goed", "binnenkort" of "verlopen".
SYSTEMEN = {
	"holding": {
		"processen": ("Beheer van de groep", "Financiële verslaglegging", "Personeelsbeleid", "Privacy (AVG)"),
		"certificaten": [
			("ISO 9001:2015 (groepscertificaat)", "Kwaliteit", "Beheer en ondersteunende diensten voor de bedrijven van de groep", 3, "goed"),
			("CO2-Prestatieladder niveau 3", "Duurzaamheid", "Alle bedrijven van de groep", 3, "goed"),
			("Erkend leerbedrijf", "Erkenning", "Opleiden van stagiairs en leerling-werknemers in de groep", 5, "goed"),
		],
		"personen": {"BHV": 0.3, "EHBO": 0.1, "Interne auditor ISO 9001": 0.2, "Preventiemedewerker": 0.1},
	},
	"bouw": {
		"processen": ("Verkoop en calculatie", "Werkvoorbereiding", "Uitvoering en V&G-plan", "Kwaliteitsborging (Wkb)", "Oplevering en nazorg", "Milieu en afval", "Materieel op de bouwplaats"),
		"certificaten": [
			("ISO 9001:2015", "Kwaliteit", "Ontwerp, bouw, onderhoud en renovatie van woningen en utiliteitsgebouwen", 3, "goed"),
			("VCA** 6.0", "Arbo en veiligheid", "Bouwkundige werkzaamheden op locatie, met onderaanneming", 3, "goed"),
			("ISO 14001:2015", "Milieu", "Bouwplaatsen en het bouwbedrijf in Zwolle", 3, "goed"),
			("SafetyCultureLadder trede 3", "Arbo en veiligheid", "Het hele bedrijf", 3, "binnenkort"),
			("Garantie- en waarborgregeling nieuwbouw (inschrijving)", "Erkenning", "Nieuwbouw van koopwoningen", 5, "goed"),
		],
		"personen": {"VCA Petrochemie": 0.05, "Middelbare Veiligheidskunde": 0.05, "Asbestherkenning": 0.3, "Kraanmachinist": 0.05, "Grondverzetmachinist": 0.05, "Werken in besloten ruimten": 0.05, "Interne auditor ISO 9001": 0.03, "Preventiemedewerker": 0.03},
	},
	"installatie": {
		"processen": ("Ontwerp en berekening", "Montage", "In bedrijf stellen", "Service en onderhoud", "F-gassen en lekdichtheid", "Elektrische veiligheid (NEN 3140)"),
		"certificaten": [
			("VCA** 6.0", "Arbo en veiligheid", "Werktuigbouwkundige en elektrotechnische installaties", 3, "goed"),
			("ISO 9001:2015", "Kwaliteit", "Ontwerp, aanleg en onderhoud van installaties", 3, "goed"),
			("BRL 6000-21 (erkend installateur)", "Product en proces", "Installaties voor verwarming, koeling, ventilatie en tapwater", 3, "goed"),
			("BRL 6000-25 (warmtepompsystemen)", "Product en proces", "Ontwerp en aanleg van warmtepompsystemen", 3, "binnenkort"),
			("F-gassen bedrijfscertificaat", "Erkenning", "Werken aan koel- en warmtepompinstallaties met gefluoreerde broeikasgassen", 5, "goed"),
			("Inspectie elektrische installaties (scope 10)", "Arbo en veiligheid", "Inspectie van laagspanningsinstallaties volgens NEN 3140", 3, "goed"),
		],
		"personen": {"F-gassen categorie 1": 0.3, "NEN 3140 Werkverantwoordelijke": 0.15, "Gasmeten": 0.1, "Werken in besloten ruimten": 0.1, "Lassen (NEN-EN-ISO 9606)": 0.1},
	},
	"advies": {
		"processen": ("Opdrachtaanvaarding", "Ontwerp en berekening", "Interne toetsing (vier ogen)", "BIM-protocol", "Informatiebeveiliging", "Energieprestatie-advies"),
		"certificaten": [
			("ISO 9001:2015", "Kwaliteit", "Constructief en bouwfysisch advies, BIM-coördinatie", 3, "goed"),
			("ISO/IEC 27001:2022", "Informatiebeveiliging", "Informatievoorziening van het adviesbureau", 3, "goed"),
			("BRL 9500 (energieprestatie)", "Product en proces", "Bepalen en registreren van het energielabel van woningen en utiliteitsgebouwen", 5, "verlopen"),
		],
		"personen": {"BHV": 0.15, "VCA Basis": 0.3, "EPA-W adviseur": 0.2, "BIM-coördinator": 0.2, "ISO 27001 Foundation": 0.3, "Interne auditor ISO 9001": 0.1},
	},
	"sonderingen": {
		"processen": ("Meetplan", "Veldwerk en sonderen", "Kalibratie van apparatuur", "Rapportage", "Werken langs de weg", "Bodemonderzoek (veldwerk)"),
		"certificaten": [
			("BRL SIKB 2000 (veldwerk bodemonderzoek)", "Product en proces", "Protocollen 2001 en 2002: boren, peilbuizen plaatsen en monsternemen", 5, "goed"),
			("Erkenning Besluit bodemkwaliteit", "Erkenning", "Veldwerk bij milieuhygiënisch bodemonderzoek", 5, "goed"),
			("VCA** 6.0", "Arbo en veiligheid", "Sonderen, boren en meten op locatie", 3, "goed"),
			("ISO 9001:2015", "Kwaliteit", "Geotechnisch veldonderzoek", 3, "goed"),
		],
		"personen": {"SIKB 2000 veldwerker": 0.6, "Gasmeten": 0.2},
	},
	"hout": {
		"processen": ("Inkoop van gecertificeerd hout", "Ontvangst en opslag", "Zagerij en machines", "Verkoop en levering", "Intern transport"),
		"certificaten": [
			("FSC Chain of Custody", "Duurzaamheid", "Inkoop, bewerking en verkoop van hout en plaatmateriaal", 5, "goed"),
			("PEFC Chain of Custody", "Duurzaamheid", "Inkoop, bewerking en verkoop van hout en plaatmateriaal", 5, "binnenkort"),
			("ISO 9001:2015", "Kwaliteit", "Houthandel en zagerij", 3, "goed"),
			("ISO 14001:2015", "Milieu", "Terrein en zagerij in Kampen", 3, "goed"),
		],
		"personen": {"Machinale houtbewerking": 0.3, "Rijbewijs CE": 0.2},
	},
	"materieel": {
		"processen": ("Verhuur en uitgifte", "Keuringen", "Onderhoud en reparatie", "Brandstof en olie", "Transport"),
		"certificaten": [
			("VCA** 6.0", "Arbo en veiligheid", "Verhuur, transport en onderhoud van bouwmaterieel", 3, "goed"),
			("ISO 9001:2015", "Kwaliteit", "Verhuur en onderhoud van bouwmaterieel", 3, "goed"),
			("Erkenning keuring hijs- en hefmiddelen", "Erkenning", "Periodieke keuring van hijs- en hefmiddelen en hoogwerkers", 3, "verlopen"),
		],
		"personen": {"Lassen (NEN-EN-ISO 9606)": 0.15, "Kraanmachinist": 0.1, "Rijbewijs CE": 0.3},
	},
}
# Soort, jaren geldig (0: geen einddatum), omschrijving. Komt bij de soorten uit de module.
SOORTEN = [
	("VCA Petrochemie", 10, "Veiligheid voor werk in de (petro)chemie."),
	("Middelbare Veiligheidskunde", 0, "Veiligheidskundige op middelbaar niveau."),
	("Preventiemedewerker", 0, "De preventiemedewerker uit de Arbowet."),
	("Interne auditor ISO 9001", 0, "Interne audits van het kwaliteitssysteem."),
	("Kraanmachinist", 5, "Bedienen van een mobiele kraan."),
	("Grondverzetmachinist", 5, "Bedienen van graafmachine en shovel."),
	("Werken in besloten ruimten", 3, "Veilig werken in tanks, kruipruimtes en putten."),
	("F-gassen categorie 1", 5, "Werken aan installaties met gefluoreerde broeikasgassen."),
	("NEN 3140 Werkverantwoordelijke", 3, "Leiding over elektrotechnisch werk."),
	("Gasmeten", 3, "Meten op zuurstof, explosieve en giftige gassen."),
	("Lassen (NEN-EN-ISO 9606)", 2, "Lascertificaat, elke twee jaar bevestigen."),
	("EPA-W adviseur", 5, "Energieprestatie-adviseur voor woningen."),
	("BIM-coördinator", 0, "Coördinatie van bouwinformatiemodellen."),
	("ISO 27001 Foundation", 0, "Basis van informatiebeveiliging."),
	("SIKB 2000 veldwerker", 5, "Erkend veldwerker bodemonderzoek."),
	("Machinale houtbewerking", 5, "Veilig werken met houtbewerkingsmachines."),
	("Rijbewijs CE", 10, "Vrachtwagen met aanhanger."),
]
STAPPEN = (
	"Wie verantwoordelijk is en wanneer het proces begint.",
	"Uitvoeren volgens de werkinstructie in het handboek; afwijken alleen met akkoord van de proceseigenaar.",
	"Controleren en vastleggen in Origin; afwijkingen worden een Non Conformance.",
)
BEVINDINGEN = (
	"Een paar documenten in omloop waren niet de laatste versie.",
	"Van twee medewerkers ontbrak het bewijs van de instructie.",
	"De beoordeling van leveranciers was dit jaar niet gedaan.",
	"Een kalibratie was over de datum.",
	"Bij de laatste oplevering ontbrak de handtekening van de klant.",
)


def _soorten() -> int:
	gemaakt = 0
	for naam, jaren, tekst in SOORTEN:
		if not frappe.db.exists("Certificaatsoort", naam):
			frappe.get_doc({"doctype": "Certificaatsoort", "soortnaam": naam, "geldig_jaren": jaren, "omschrijving": tekst}).insert(ignore_permissions=True)
			gemaakt += 1
	return gemaakt


def _personen(rng: random.Random, bedrijf: str, aandelen: dict) -> int:
	gemaakt = 0
	mensen = frappe.get_all("Employee", filters={"company": bedrijf, "status": "Active"}, pluck="name", order_by="name")
	# Al eens gedaan bij dit bedrijf: niet nog een keer loten, anders komen er bij elke ronde mensen bij.
	extra = [s for s in aandelen if s in {n for n, *_ in SOORTEN}]
	if frappe.db.exists("Certificaat", {"medewerker": ("in", mensen or [""]), "soort": ("in", extra or [""]), "opmerking": demo.MERK}):
		return 0
	for medewerker in mensen:
		for soort, aandeel in aandelen.items():
			if rng.random() > aandeel or frappe.db.exists("Certificaat", {"medewerker": medewerker, "soort": soort}):
				continue
			jaren = frappe.db.get_value("Certificaatsoort", soort, "geldig_jaren") or 0
			if jaren:
				lot = rng.random()
				over = rng.randint(-120, -5) if lot < 0.06 else rng.randint(5, 55) if lot < 0.18 else rng.randint(90, jaren * 365 - 30)
				geldig_tot = add_days(today(), over)
				afgegeven = add_days(add_years(geldig_tot, -jaren), 1)
			else:
				geldig_tot, afgegeven = None, add_days(today(), -rng.randint(100, 2500))
			frappe.get_doc(
				{"doctype": "Certificaat", "medewerker": medewerker, "soort": soort, "nummer": str(rng.randint(100000, 999999)), "afgegeven_op": afgegeven, "geldig_tot": geldig_tot, "opmerking": demo.MERK}
			).insert(ignore_permissions=True)
			gemaakt += 1
	return gemaakt


def _handboek(bedrijf: str, afkorting: str, processen: tuple, eigenaar: str | None) -> dict:
	"""Het handboek als boom van procedures; geeft proces → naam van de procedure."""
	wortel = f"Handboek {afkorting}"
	if not frappe.db.exists("Quality Procedure", wortel):
		frappe.get_doc(
			{"doctype": "Quality Procedure", "quality_procedure_name": wortel, "is_group": 1, "process_owner": eigenaar, "xyz_bedrijf": bedrijf,
			 "processes": [{"process_description": f"<p>Het kwaliteitssysteem van {bedrijf}. {demo.MERK}.</p>"}]}
		).insert(ignore_permissions=True)
	uit = {}
	for proces in (*processen, *ALGEMEEN):
		naam = f"{proces} ({afkorting})"
		if not frappe.db.exists("Quality Procedure", naam):
			frappe.get_doc(
				{"doctype": "Quality Procedure", "quality_procedure_name": naam, "parent_quality_procedure": wortel, "process_owner": eigenaar, "xyz_bedrijf": bedrijf,
				 "processes": [{"process_description": f"<p>{stap}</p>"} for stap in STAPPEN]}
			).insert(ignore_permissions=True)
		uit[proces] = naam
	return uit


def _certificaten(rng: random.Random, bedrijf: str, regels: list, procedures: dict) -> dict:
	tel = {"certificaten": 0, "audits": 0, "afwijkingen": 0}
	for norm, soort, scope, jaren, stand in regels:
		if frappe.db.exists("Bedrijfscertificaat", {"bedrijf": bedrijf, "norm": norm}):
			continue
		over = {"goed": rng.randint(200, jaren * 365 - 60), "binnenkort": rng.randint(15, 50), "verlopen": -rng.randint(10, 60)}[stand]
		geldig_tot = add_days(today(), over)
		afgegeven = add_days(add_years(geldig_tot, -jaren), 1)
		instelling = rng.choice(INSTELLINGEN)
		audits, eerste = [], getdate(afgegeven)
		jaar = 0
		while add_years(eerste, jaar) <= getdate(today()):
			datum = add_days(add_years(eerste, jaar), -rng.randint(10, 40))
			if getdate(datum) > getdate(today()):
				break
			soort_audit = "Initieel" if jaar == 0 and rng.random() < 0.3 else "Hercertificatie" if jaar == 0 else "Tussentijds"
			afw = rng.choice([0, 0, 0, 1, 2])
			audits.append({"datum": datum, "soort": soort_audit, "auditor": f"Lead auditor, {instelling}", "uitkomst": "Kleine afwijkingen" if afw else "Geen afwijkingen", "afwijkingen": afw, "opmerking": demo.MERK})
			# En een interne audit een half jaar later.
			intern = add_days(datum, 180)
			if getdate(intern) <= getdate(today()):
				audits.append({"datum": intern, "soort": "Intern", "auditor": "Interne auditor", "uitkomst": "Geen afwijkingen", "afwijkingen": 0})
			jaar += 1
		doc = frappe.get_doc(
			{
				"doctype": "Bedrijfscertificaat",
				"bedrijf": bedrijf,
				"norm": norm,
				"soort": soort,
				"scope": scope,
				"certificatie_instelling": instelling,
				"nummer": f"{rng.choice(['QM', 'VCA', 'EM', 'CO2', 'CU'])}-{rng.randint(10000, 99999)}",
				"afgegeven_op": afgegeven,
				"geldig_tot": geldig_tot,
				"procedure": procedures.get("Directiebeoordeling"),
				"audits": audits,
			}
		).insert(ignore_permissions=True)
		tel["certificaten"] += 1
		tel["audits"] += len(audits)
		# De afwijkingen van de laatste externe audit staan nog open.
		laatste = next((a for a in reversed(audits) if a["soort"] != "Intern"), None)
		for n in range((laatste or {}).get("afwijkingen", 0)):
			bevinding = rng.choice(BEVINDINGEN)
			proces = rng.choice(list(procedures))
			frappe.get_doc(
				{
					"doctype": "Non Conformance",
					"subject": f"{norm}: {bevinding}"[:140],
					"procedure": procedures[proces],
					"status": "Open" if rng.random() < 0.6 else "Resolved",
					"details": f"<p>Audit van {frappe.utils.formatdate(laatste['datum'])} door {instelling}: {bevinding} {demo.MERK}.</p>",
					"corrective_action": "<p>Oorzaak bepalen met de proceseigenaar en de werkinstructie aanpassen.</p>",
					"xyz_bedrijf": bedrijf,
					"xyz_bron_type": "Bedrijfscertificaat",
					"xyz_bron": doc.name,
				}
			).insert(ignore_permissions=True)
			tel["afwijkingen"] += 1
	return tel


def maak(zaad: int = 2026) -> dict:
	"""Een kwaliteitssysteem per bedrijf van de groep. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	rng = random.Random(f"{zaad}-kwaliteit")
	uit = {"soorten": _soorten(), "procedures": 0, "certificaten": 0, "audits": 0, "afwijkingen": 0, "persoonscertificaten": 0}
	for b in demo.BEDRIJVEN:
		if b["sleutel"] not in SYSTEMEN or not frappe.db.exists("Company", b["naam"]):
			continue
		if not mogelijkheden.staat_aan(veiligheid.PAD, b["naam"]):
			continue  # het bedrijf heeft KAM zelf uitgezet
		systeem = SYSTEMEN[b["sleutel"]]
		eigenaar = frappe.db.get_value("Employee", {"company": b["naam"], "status": "Active", "user_id": ("is", "set")}, "user_id")
		procedures = _handboek(b["naam"], b["afkorting"], systeem["processen"], eigenaar)
		uit["procedures"] += len(procedures) + 1
		for k, v in _certificaten(rng, b["naam"], systeem["certificaten"], procedures).items():
			uit[k] += v
		uit["persoonscertificaten"] += _personen(rng, b["naam"], systeem["personen"])
	return uit
