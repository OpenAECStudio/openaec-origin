"""Het demonstratiebedrijf, deel ISO 9001: per bedrijf de contextanalyse, de processen als proceskaart, het register van
risico's en kansen, en het kwaliteitshandboek op het intranet.

Draai eerst `demo_kam.maak` (die maakt het handboek als procedures en de rest van KAM). Alles is verzonnen.

    bench --site <site> execute openaec_bouw.demo_iso.maak
"""

import random

import frappe
from frappe.utils import add_days, getdate, today

from openaec_bouw import demo, demo_kwaliteit, iso9001, mogelijkheden, veiligheid

# Per bedrijf: wat het doet (voor het handboek), het toepassingsgebied, en de SWOT.
BEDRIJF = {
	"holding": {
		"over": "De holding bestuurt de groep: strategie, financiën, personeelszaken en ICT voor alle werkmaatschappijen. Zij voert geen bouwwerk uit.",
		"scope": "Besturing van de groep en de ondersteunende diensten voor de werkmaatschappijen: financiën, personeelszaken, ICT en inkoop van groepscontracten.",
		"uitsluitingen": "8.3 Ontwerp en ontwikkeling: de holding ontwerpt geen producten of diensten voor klanten.",
		"swot": [
			("Sterkte", "Intern", "Eén administratie en één personeelsbeleid voor de hele groep", "Groepscontracten en gedeelde diensten uitbreiden"),
			("Sterkte", "Intern", "Financieel gezond, met eigen vermogen voor investeringen", "Investeren in digitalisering"),
			("Zwakte", "Intern", "Veel kennis zit bij een paar mensen", "Opvolging en kennisoverdracht vastleggen"),
			("Kans", "Extern", "Verduurzaming en woningbouwopgave in de regio", "Werkmaatschappijen laten samenwerken op grote projecten"),
			("Bedreiging", "Extern", "Krappe arbeidsmarkt voor vakmensen", "Eigen opleidingen en leerbedrijf uitbreiden"),
			("Bedreiging", "Extern", "Stijgende rente en bouwkosten", "Kwartaalprognose per werkmaatschappij"),
		],
	},
	"bouw": {
		"over": "Het bouwbedrijf bouwt en renoveert woningen en utiliteitsgebouwen in de regio, als hoofdaannemer, met eigen timmerlieden en vaste onderaannemers.",
		"scope": "Ontwerp, bouw, renovatie en onderhoud van woningen en utiliteitsgebouwen, vanuit de vestiging in Zwolle, inclusief de inzet van onderaannemers.",
		"uitsluitingen": "",
		"swot": [
			("Sterkte", "Intern", "Eigen vakmensen en vaste ploegen", "Ploegen per project-type vasthouden"),
			("Sterkte", "Intern", "Goede naam bij woningcorporaties", "Raamovereenkomsten verlengen"),
			("Zwakte", "Intern", "Werkvoorbereiding loopt achter bij pieken", "Planning van werkvoorbereiding vooruit kijken, inhuur afspreken"),
			("Zwakte", "Intern", "Faalkosten bij oplevering (opleverpunten)", "Kwaliteitsborging per fase, opleverpunten meten"),
			("Kans", "Extern", "Renovatie en verduurzaming van huurwoningen", "Conceptwoning en vast renovatieconcept ontwikkelen"),
			("Kans", "Extern", "Wet kwaliteitsborging maakt een goed dossier tot verkoopargument", "Dossier bevoegd gezag standaard aanbieden"),
			("Bedreiging", "Extern", "Stikstof- en vergunningsvertraging", "Vergunningenplanning bij elk project"),
			("Bedreiging", "Extern", "Prijsstijging van materialen", "Prijsafspraken en stelposten in de offerte"),
		],
	},
	"installatie": {
		"over": "Het installatiebedrijf ontwerpt, legt aan en onderhoudt werktuigbouwkundige en elektrotechnische installaties, met een eigen servicedienst.",
		"scope": "Ontwerp, aanleg, inbedrijfstelling en onderhoud van verwarmings-, koel-, ventilatie- en elektrotechnische installaties, vanuit Zwolle en Deventer.",
		"uitsluitingen": "",
		"swot": [
			("Sterkte", "Intern", "Erkend voor warmtepompen en F-gassen", "Warmtepompen als speerpunt in de verkoop"),
			("Zwakte", "Intern", "Werkbonnen komen te laat binnen", "Werkbon op de telefoon, dezelfde dag afronden"),
			("Zwakte", "Intern", "Nieuwe vestiging nog niet op niveau", "Vaste projectleider en eigen planning voor Deventer"),
			("Kans", "Extern", "Elektrificatie en het afschaffen van gasketels", "Servicecontracten voor warmtepompen"),
			("Bedreiging", "Extern", "Netcongestie vertraagt aansluitingen", "Netbeheerder vroeg betrekken"),
			("Bedreiging", "Extern", "Te weinig monteurs", "Leerlingen in eigen opleiding"),
		],
	},
	"advies": {
		"over": "Het adviesbureau maakt constructieve berekeningen, bouwfysisch advies en BIM-modellen voor architecten, aannemers en de bedrijven van de groep.",
		"scope": "Constructief ontwerp en berekeningen, bouwfysica, brandveiligheid en BIM-coördinatie voor gebouwen.",
		"uitsluitingen": "8.5.3 Eigendom van klanten: het bureau beheert geen eigendommen van klanten anders dan hun gegevens (zie informatiebeveiliging).",
		"swot": [
			("Sterkte", "Intern", "Vier-ogenprincipe op elke berekening", "Toetsing vastleggen in het document"),
			("Zwakte", "Intern", "Werk komt vaak laat binnen bij de bouw", "Planning met de aannemer afstemmen"),
			("Kans", "Extern", "Vraag naar BIM en digitale vergunningsaanvragen", "BIM-protocol als dienst"),
			("Bedreiging", "Extern", "Aansprakelijkheid bij fouten in berekeningen", "Interne toetsing en beroepsaansprakelijkheid"),
		],
	},
	"sonderingen": {
		"over": "Het sondeerbedrijf doet sonderingen en bodemonderzoek in het veld en rapporteert aan constructeurs en grondbedrijven.",
		"scope": "Geotechnisch veldwerk (sonderingen) en milieukundig bodemonderzoek, met de rapportage, in Nederland.",
		"uitsluitingen": "8.3 Ontwerp en ontwikkeling: het bedrijf voert onderzoek uit volgens vaste protocollen.",
		"swot": [
			("Sterkte", "Intern", "Eigen sondeerwagens en ervaren sondeermeesters", "Planning van wagens optimaliseren"),
			("Zwakte", "Intern", "Stilstand bij slecht weer", "Binnenwerk en rapportage in die dagen plannen"),
			("Kans", "Extern", "Meer onderzoek door woningbouwopgave", "Raamafspraken met adviesbureaus"),
			("Bedreiging", "Extern", "Strengere eisen aan erkenning (Bbk)", "Interne audits op de protocollen"),
		],
	},
	"hout": {
		"over": "De houthandel koopt gecertificeerd hout in, zaagt en schaaft het op maat en levert aan aannemers en particulieren.",
		"scope": "Inkoop, bewerking, opslag en verkoop van hout en plaatmateriaal, inclusief de FSC- en PEFC-handelsketen.",
		"uitsluitingen": "8.3 Ontwerp en ontwikkeling: de houthandel levert standaardproducten op maat.",
		"swot": [
			("Sterkte", "Intern", "Eigen zagerij en snelle levering", "Levertijd als belofte in de verkoop"),
			("Zwakte", "Intern", "Voorraad valt soms tegen bij de telling", "Telrondes per kwartaal"),
			("Kans", "Extern", "Houtbouw groeit", "Producten voor houtskeletbouw"),
			("Bedreiging", "Extern", "Europese ontbossingsverordening", "Zorgvuldigheidsverklaring per partij"),
		],
	},
	"materieel": {
		"over": "Het materieelbedrijf verhuurt en onderhoudt bouwmaterieel voor de groep en voor derden, met een eigen werkplaats.",
		"scope": "Verhuur, transport, keuring en onderhoud van bouwmaterieel en hijsmiddelen.",
		"uitsluitingen": "8.3 Ontwerp en ontwikkeling: het bedrijf ontwerpt geen materieel.",
		"swot": [
			("Sterkte", "Intern", "Keuringen in eigen huis", "Keuringen ook voor derden aanbieden"),
			("Zwakte", "Intern", "Materieel komt vuil of beschadigd terug", "Inname met foto's en kosten doorbelasten"),
			("Kans", "Extern", "Elektrisch materieel voor emissieloze bouwplaatsen", "Vervangingsplan naar elektrisch"),
			("Bedreiging", "Extern", "Diefstal van materieel", "Volgsystemen en registratie"),
		],
	},
}
BELANGHEBBENDEN = [
	("Klanten en opdrachtgevers", "Kwaliteit, op tijd, binnen budget, goede communicatie", "Klanttevredenheid na oplevering, klachten"),
	("Medewerkers", "Veilig werk, goede arbeidsvoorwaarden, ontwikkeling", "Functioneringsgesprekken, medewerkersonderzoek, verzuim"),
	("Onderaannemers en leveranciers", "Duidelijke afspraken, op tijd betaald", "Leveranciersbeoordeling, betaaltermijn"),
	("Overheid en toezicht", "Naleving van wet- en regelgeving", "Register wettelijke eisen, vergunningen"),
	("Certificatie-instelling", "Een werkend systeem dat aantoonbaar verbetert", "Interne en externe audits"),
	("Omwonenden", "Weinig overlast, veilige bouwplaats", "Klachten van omwonenden, bouwplaatscommunicatie"),
	("Aandeelhouder (holding)", "Rendement en continuïteit", "Kwartaalcijfers, directiebeoordeling"),
]
# Soort, doel, input, output, afnemer, paragrafen van de norm. Op naam van het proces; de rest krijgt een standaard.
PROCES = {
	"Directiebeoordeling": ("Besturend", "Jaarlijks vaststellen of het systeem werkt en wat beter moet", "KAM-cijfers, audits, klachten, doelen", "Besluiten en nieuwe doelen", "Directie", "9.3"),
	"Interne audit": ("Besturend", "Nagaan of processen werken zoals beschreven", "Auditplanning, procedures", "Bevindingen en afwijkingen", "Proceseigenaren", "9.2"),
	"Documentbeheer": ("Ondersteunend", "De juiste versie van elk document op de juiste plek", "Nieuwe of gewijzigde documenten", "Vrijgegeven, gelezen documenten", "Alle medewerkers", "7.5"),
	"Klachten en afwijkingen": ("Besturend", "Leren van wat misgaat", "Klachten, meldingen, auditbevindingen", "Afwijkingen en verbeteracties", "Klanten, directie", "8.7, 10.2"),
	"Inkoop en leveranciers": ("Ondersteunend", "De juiste leveranciers en onderaannemers inzetten", "Behoefte uit projecten", "Bestellingen en beoordelingen", "Projecten", "8.4"),
	"Opleiding en certificaten": ("Ondersteunend", "Bekwame mensen op elke functie", "Functie-eisen, beoordelingen", "Opleidingen, certificaten, vaardigheden", "Medewerkers, leidinggevenden", "7.2, 7.3"),
	"Verkoop en calculatie": ("Primair", "Opdrachten binnenhalen met een haalbare prijs", "Aanvraag, bestek, tekeningen", "Offerte en opdracht", "Opdrachtgever", "8.2"),
	"Werkvoorbereiding": ("Primair", "Het werk zo voorbereiden dat de uitvoering kan doorlopen", "Opdracht, tekeningen, planning", "Werkpakket, bestellingen, V&G-plan", "Uitvoering", "8.1, 8.5"),
	"Uitvoering en V&G-plan": ("Primair", "Veilig bouwen volgens tekening en planning", "Werkpakket", "Gebouwd werk, dossier", "Opdrachtgever", "8.5"),
	"Oplevering en nazorg": ("Primair", "Opleveren zonder punten en nazorg binnen de termijn", "Gereed werk", "Opgeleverd werk, opleverdossier", "Opdrachtgever", "8.6, 9.1.2"),
	"Ontwerp en berekening": ("Primair", "Een ontwerp dat aan de eisen en de regels voldoet", "Programma van eisen", "Tekeningen en berekeningen", "Opdrachtgever, uitvoering", "8.3"),
	"Montage": ("Primair", "Installaties aanleggen volgens ontwerp", "Ontwerp, materiaal", "Aangelegde installatie", "Opdrachtgever", "8.5"),
	"Service en onderhoud": ("Primair", "Installaties laten blijven werken", "Contracten, storingsmeldingen", "Werkbonnen, rapportages", "Klant", "8.5"),
	"Veldwerk en sonderen": ("Primair", "Betrouwbare metingen in het veld", "Meetplan", "Meetgegevens", "Rapportage", "8.5"),
	"Rapportage": ("Primair", "Een rapport dat de vraag van de klant beantwoordt", "Meetgegevens", "Rapport", "Klant", "8.6"),
	"Verkoop en levering": ("Primair", "Op tijd leveren wat besteld is", "Bestelling", "Levering en factuur", "Klant", "8.2, 8.5"),
	"Verhuur en uitgifte": ("Primair", "Goed materieel op het juiste moment op de bouwplaats", "Huuraanvraag", "Uitgegeven materieel", "Projecten, klanten", "8.5"),
}
STANDAARD = ("Primair", "Het werk van dit proces goed en op tijd uitvoeren", "Opdracht of aanvraag", "Resultaat voor de afnemer", "Klant of volgend proces", "8.5")
# Per bedrijf de risico's en kansen: (soort, proces, omschrijving, oorzaak, kans, impact, maatregel).
RISICOS = {
	"bouw": [
		("Risico", "Werkvoorbereiding", "Bestellingen te laat, uitvoering staat stil", "Werkvoorbereiding overbelast", 3, 4, "Bestelplanning per project, weekoverleg werkvoorbereiding en uitvoering"),
		("Risico", "Oplevering en nazorg", "Veel opleverpunten", "Onvoldoende tussentijdse controle", 4, 3, "Kwaliteitscontrole per fase met foto's"),
		("Risico", "Verkoop en calculatie", "Calculatiefout in een grote aanbesteding", "Tijdsdruk", 2, 5, "Vier ogen op elke calculatie boven 250.000 euro"),
		("Risico", "Uitvoering en V&G-plan", "Onderaannemer valt weg tijdens het werk", "Faillissement of capaciteit", 2, 4, "Per discipline twee vaste onderaannemers"),
		("Kans", "Verkoop en calculatie", "Renovatieconcept voor corporaties", "Grote renovatieopgave", 4, 4, ""),
	],
	"installatie": [
		("Risico", "Service en onderhoud", "Storing niet op tijd verholpen", "Te weinig monteurs in piek", 3, 4, "Storingsdienst met vaste wachtrol"),
		("Risico", "Montage", "Lekkage van koudemiddel", "Montagefout", 2, 4, "Lekdichtheidstest en logboek bij elke oplevering"),
		("Kans", "Service en onderhoud", "Servicecontracten voor warmtepompen", "Elektrificatie", 5, 3, ""),
	],
	"advies": [
		("Risico", "Ontwerp en berekening", "Fout in een berekening bereikt de bouw", "Geen tweede controle", 2, 5, "Interne toetsing (vier ogen) voor elke vrijgave"),
		("Kans", "Ontwerp en berekening", "BIM-coördinatie als dienst", "Vraag van aannemers", 3, 3, ""),
	],
	"sonderingen": [
		("Risico", "Veldwerk en sonderen", "Meetfout door niet gekalibreerde conus", "Kalibratie verlopen", 2, 4, "Kalibratieplanning in het systeem met melding"),
		("Risico", "Veldwerk en sonderen", "Kabel of leiding geraakt", "Geen KLIC-melding", 2, 5, "KLIC-melding verplicht voor elk werk"),
	],
	"hout": [
		("Risico", "Inkoop van gecertificeerd hout", "Hout zonder geldige keten verkocht als FSC", "Fout bij ontvangst", 2, 4, "Controle certificaat bij ontvangst, steekproef bij interne audit"),
		("Kans", "Verkoop en levering", "Producten voor houtskeletbouw", "Groei houtbouw", 3, 4, ""),
	],
	"materieel": [
		("Risico", "Verhuur en uitgifte", "Materieel uitgegeven met verlopen keuring", "Keuringsplanning niet gevolgd", 2, 5, "Uitgifte blokkeren bij verlopen keuring"),
		("Risico", "Verhuur en uitgifte", "Schade niet doorbelast", "Inname zonder controle", 4, 2, "Inname met foto's"),
	],
	"holding": [
		("Risico", "Personeelsbeleid", "Sleutelfunctionaris valt weg", "Kennis bij één persoon", 2, 4, "Opvolgingsplan en vastgelegde werkwijze"),
		("Risico", "Privacy (AVG)", "Datalek", "Phishing", 3, 4, "Tweestapsverificatie en jaarlijkse bewustwording"),
		("Kans", "Beheer van de groep", "Samenwerking tussen de bedrijven op grote projecten", "Breed aanbod in de groep", 3, 4, ""),
	],
}
HANDBOEK = [
	("Over het bedrijf", 1, None),
	("Kwaliteitsbeleid", 2, "{bedrijf} levert werk waar klanten op kunnen bouwen: veilig, op tijd en zoals afgesproken. Wij voldoen aan de wet- en regelgeving en aan de eisen van onze klanten, en we verbeteren ons werk elk jaar aantoonbaar.\nWe meten wat we beloven: de tevredenheid van klanten, de opleverpunten, de ongevallen en de doelen die we elk jaar stellen. De directie stelt het beleid en de doelen vast in de directiebeoordeling en zorgt voor de mensen en middelen om ze te halen.\nElke medewerker kent dit beleid en weet wat het voor zijn eigen werk betekent."),
	("Processen en organisatie", 3, "De processen zijn ingedeeld in besturende, primaire en ondersteunende processen. Elk proces heeft een eigenaar, een doel, een input en een output, en een doelstelling waarmee we meten of het werkt. De proceskaarten staan in het systeem (Procedures).\nDe directeur is eindverantwoordelijk voor het kwaliteitsmanagementsysteem. De KAM-coördinator ondersteunt de proceseigenaren, plant de interne audits en bereidt de directiebeoordeling voor."),
	("Mensen, middelen en documenten", 4, "Per functie staat vast welke opleidingen, certificaten en vaardigheden nodig zijn. In het jaarlijkse functioneringsgesprek bespreken we de ontwikkeling; certificaten krijgen een melding voordat ze verlopen.\nMaterieel en meetmiddelen worden gekeurd en gekalibreerd volgens planning. Documenten staan op één plek, met een versie; wie een document moet kennen, bevestigt dat hij het gelezen heeft."),
	("Meten, audits en directiebeoordeling", 5, "Elk kwartaal meten we de doelstellingen in het KAM-overzicht. Elk proces wordt minstens eens in de drie jaar intern geaudit, volgens de auditplanning. Na elke oplevering vragen we de klant om een beoordeling.\nEén keer per jaar beoordeelt de directie het systeem: de doelen, de audits, de klachten, de leveranciers en de risico's, en stelt nieuwe doelen vast."),
	("Afwijkingen en verbeteren", 6, "Een klacht, een afwijking uit een audit of een fout in het werk legt iedereen vast als afwijking. De proceseigenaar zoekt de oorzaak en neemt een verbeteractie; de KAM-coördinator bewaakt dat die op tijd af is.\nRisico's en kansen per proces staan in het register; een hoog risico krijgt altijd een maatregel."),
]


def _context(sleutel: str, b: dict, jaar: int) -> int:
	if frappe.db.exists("Contextanalyse", {"bedrijf": b["naam"], "jaar": jaar}):
		return 0
	gegevens = BEDRIJF[sleutel]
	doc = frappe.get_doc(
		{
			"doctype": "Contextanalyse",
			"bedrijf": b["naam"],
			"jaar": jaar,
			"toepassingsgebied": gegevens["scope"],
			"uitsluitingen": gegevens["uitsluitingen"],
			"factoren": [{"soort": s, "herkomst": h, "omschrijving": o, "gevolg": g} for s, h, o, g in gegevens["swot"]],
			"belanghebbenden": [{"partij": p, "verwachtingen": v, "bewaking": w} for p, v, w in BELANGHEBBENDEN if sleutel != "holding" or p != "Aandeelhouder (holding)"],
			"status": "Vastgesteld",
		}
	)
	doc.insert(ignore_permissions=True)
	return 1


def _accounts(b: dict) -> int:
	"""De vaste gezichten van het bedrijf krijgen een account om proceseigenaar te kunnen zijn: uitgeschakeld (geen
	inlog, geen mail) en op een adres dat niet bestaat (`.test`)."""
	import re

	from openaec_bouw.demo_mensen import GEZICHTEN

	gemaakt = 0
	for voornaam, achternaam, *_rest in GEZICHTEN.get(b["sleutel"], []):
		medewerker = frappe.db.get_value("Employee", {"company": b["naam"], "employee_name": f"{voornaam} {achternaam}", "user_id": ("is", "not set")}, "name")
		if not medewerker:
			continue
		slak = lambda s: re.sub(r"[^a-z]+", "", s.lower())  # noqa: E731
		adres = f"{slak(voornaam)}.{slak(achternaam)}@{b['afkorting'].lower()}.demo.test"
		if not frappe.db.exists("User", adres):
			frappe.get_doc(
				{"doctype": "User", "email": adres, "first_name": voornaam, "last_name": achternaam, "enabled": 0, "send_welcome_email": 0, "user_type": "System User"}
			).insert(ignore_permissions=True)
		frappe.db.set_value("Employee", medewerker, "user_id", adres, update_modified=False)
		gemaakt += 1
	return gemaakt


def _processen(b: dict, jaar: int) -> int:
	doel = f"KAM {jaar} {b['afkorting']}"
	doel = doel if frappe.db.exists("Quality Goal", doel) else None
	# Eigenaren: de mensen van het bedrijf met een account, de directeur voor de besturende processen.
	mensen = frappe.get_all("Employee", filters={"company": b["naam"], "status": "Active", "user_id": ("is", "set")}, fields=["user_id", "designation"], order_by="date_of_joining")
	directeur = next((m.user_id for m in mensen if m.designation == "Directeur"), mensen[0].user_id if mensen else None)
	gewijzigd = 0
	for nr, p in enumerate(frappe.get_all("Quality Procedure", filters={"xyz_bedrijf": b["naam"], "is_group": 0}, fields=["name", "quality_procedure_name", "xyz_soort", "process_owner"], order_by="name")):
		if p.xyz_soort and p.process_owner:
			continue
		proces = p.quality_procedure_name.rsplit(" (", 1)[0]
		soort, wat, invoer, uitvoer, afnemer, paragrafen = PROCES.get(proces, STANDAARD)
		eigenaar = p.process_owner or (directeur if soort == "Besturend" or not mensen else mensen[nr % len(mensen)].user_id)
		frappe.db.set_value(
			"Quality Procedure",
			p.name,
			{
				"xyz_soort": soort, "xyz_doel": wat, "xyz_input": invoer, "xyz_output": uitvoer, "xyz_afnemer": afnemer, "xyz_doelstelling": doel,
				"xyz_normparagrafen": paragrafen, "process_owner": eigenaar,
				"process_owner_full_name": frappe.db.get_value("User", eigenaar, "full_name") if eigenaar else None,
			},
			update_modified=False,
		)
		gewijzigd += 1
	return gewijzigd


def _risicos(rng: random.Random, sleutel: str, b: dict) -> int:
	if frappe.db.exists("Kwaliteitsrisico", {"bedrijf": b["naam"]}):
		return 0
	eigenaar = frappe.db.get_value("Employee", {"company": b["naam"], "status": "Active", "user_id": ("is", "set")}, "user_id")
	gemaakt = 0
	for soort, proces, omschrijving, oorzaak, kans, impact, maatregel in RISICOS.get(sleutel, []):
		procedure = frappe.db.get_value("Quality Procedure", {"quality_procedure_name": f"{proces} ({b['afkorting']})"}, "name")
		doc = frappe.get_doc(
			{
				"doctype": "Kwaliteitsrisico",
				"soort": soort,
				"bedrijf": b["naam"],
				"proces": procedure,
				"omschrijving": omschrijving,
				"oorzaak": oorzaak,
				"kans": str(kans),
				"impact": str(impact),
				"maatregel": maatregel,
				"eigenaar": eigenaar,
				"uiterlijk": add_days(today(), rng.randint(30, 200)) if maatregel else None,
				"status": "Beheerst" if maatregel and rng.random() < 0.4 else "Open",
			}
		).insert(ignore_permissions=True)
		# De hoogste risico's krijgen een verbeteractie.
		if doc.niveau == "Hoog" and doc.soort == "Risico" and maatregel:
			iso9001.verbeteractie_voor_risico(doc.name)
		gemaakt += 1
	return gemaakt


def _handboek(sleutel: str, b: dict) -> int:
	gemaakt = 0
	for titel, volgorde, tekst in HANDBOEK:
		if frappe.db.exists("Handboekpagina", {"bedrijf": b["naam"], "hoofdstuk": iso9001.HOOFDSTUK, "titel": titel}):
			continue
		tekst = BEDRIJF[sleutel]["over"] if tekst is None else tekst.format(bedrijf=b["naam"])
		frappe.get_doc(
			{
				"doctype": "Handboekpagina",
				"titel": titel,
				"hoofdstuk": iso9001.HOOFDSTUK,
				"bedrijf": b["naam"],
				"volgorde": volgorde,
				"gepubliceerd": 1,
				"verplicht": int(titel == "Kwaliteitsbeleid"),
				"samenvatting": tekst.split(".")[0] + ".",
				"tekst": "".join(f"<p>{frappe.utils.escape_html(alinea)}</p>" for alinea in tekst.split("\n")),
			}
		).insert(ignore_permissions=True)
		gemaakt += 1
	return gemaakt


def maak(zaad: int = 2026) -> dict:
	"""ISO 9001 bij elk bedrijf van de groep met KAM. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	rng = random.Random(f"{zaad}-iso")
	jaar = getdate(today()).year
	uit = {"context": 0, "accounts": 0, "processen": 0, "risicos": 0, "handboek": 0, "dekking": {}}
	for b in demo.BEDRIJVEN:
		sleutel = b["sleutel"]
		if sleutel not in BEDRIJF or not frappe.db.exists("Company", b["naam"]) or not mogelijkheden.staat_aan(veiligheid.PAD, b["naam"]):
			continue
		uit["context"] += _context(sleutel, b, jaar - 1) + _context(sleutel, b, jaar)
		uit["accounts"] += _accounts(b)
		uit["processen"] += _processen(b, jaar)
		uit["risicos"] += _risicos(rng, sleutel, b)
		uit["handboek"] += _handboek(sleutel, b)
		dekking = iso9001.dekking(b["naam"])
		uit["dekking"][b["afkorting"]] = f"{sum(d['status'] == 'Geregeld' for d in dekking)}/{len(dekking)}"
	frappe.db.commit()
	return uit
