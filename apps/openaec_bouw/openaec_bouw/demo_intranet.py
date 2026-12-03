"""Het demonstratiebedrijf, deel intranet: elk bedrijf een eigen kleur, een welkomsttekst en nieuws.

Wat dit laat zien (`docs/website-portaal-intranet.md`):

- **een intranet per bedrijf**: de aannemer leest over zijn werken, de houthandel over de zagerij; elk in zijn eigen
  kleur, die ook op het klantenportaal van dat bedrijf staat;
- **nieuws van de groep**: wat de holding schrijft "voor de hele groep" staat op elk intranet;
- **vastgezet en verlopen**: één bericht staat bovenaan, één is voorbij zijn einddatum en staat er niet meer.

De berichten zijn verzonnen, net als de bedrijven. Ze zijn gedateerd in de afgelopen weken, gerekend vanaf de dag dat
dit draait. Anders dan de boekingen van het demonstratiebedrijf zijn ze gepubliceerd: een concept staat op geen
intranet.

    bench --site <site> execute openaec_bouw.demo_intranet.maak
"""

import frappe
from frappe.utils import add_days, today

from openaec_bouw import bedrijfsinstellingen, demo, intranet, profiel

KLEUREN = {
	"holding": "#1f3a5f",
	"bouw": "#c2410c",
	"installatie": "#0f766e",
	"advies": "#4338ca",
	"sonderingen": "#7c5c2e",
	"hout": "#3f6212",
	"materieel": "#b45309",
}

WELKOM = {
	"holding": "Het intranet van de holding: cijfers, personeelszaken en wat de groep aangaat.",
	"bouw": "Nieuws van de werken, de werf en kantoor. Iets te melden? Stuur het naar personeelszaken.",
	"installatie": "Nieuws van de vestigingen Zwolle en Deventer, van projecten en van service.",
	"advies": "Nieuws van het bureau: projecten, kennis en wie waar zit.",
	"sonderingen": "Nieuws van het veld en van het lab.",
	"hout": "Nieuws van de handel, de zagerij en het magazijn.",
	"materieel": "Nieuws van de werkplaats en de verhuur.",
}

# Per bedrijf: (titel, dagen geleden, samenvatting, alinea's, extra). Extra: groep, vast, tot (dagen vanaf vandaag).
BERICHTEN = {
	"holding": [
		(
			"Nieuwjaarsbijeenkomst van de groep op 15 januari",
			3,
			"Alle bedrijven van de groep bij elkaar in de werkplaats van Materieel. Aanmelden kan tot 8 januari.",
			[
				"Op donderdag 15 januari is de nieuwjaarsbijeenkomst van de hele groep, dit jaar in de werkplaats van Materieel in Zwolle. Vanaf 16.00 uur ben je welkom; om 17.00 uur blikt de directie terug op het jaar en vooruit op wat komt.",
				"Partners zijn welkom. Geef je voor 8 januari op bij personeelszaken, met dieetwensen erbij, zodat de keuken weet waar ze aan toe is.",
			],
			{"groep": 1, "vast": 1},
		),
		(
			"Verlof rond de feestdagen: vraag het op tijd aan",
			9,
			"De bouw ligt stil van 24 december tot en met 2 januari. Kantoor is tussen kerst en oud en nieuw beperkt bezet.",
			[
				"De bouwplaatsen liggen stil van woensdag 24 december tot en met vrijdag 2 januari. Welke dagen collectief vrij zijn, staat in de kalender op dit intranet.",
				"Werk je op kantoor en wil je vrij tussen kerst en oud en nieuw, vraag het dan deze week aan. Per afdeling blijft er iemand bereikbaar.",
			],
			{"groep": 1},
		),
		(
			"Derde kwartaal: omzet op plan, marge onder druk",
			24,
			"De cijfers van het derde kwartaal zijn besproken met de directies van de werkmaatschappijen.",
			[
				"De groep sloot het derde kwartaal af met een omzet volgens plan. De marge blijft achter: materiaal werd duurder en twee werken liepen uit.",
				"Elke directie bespreekt de eigen cijfers in het werkoverleg van deze maand. Vragen kunnen naar de financieel directeur.",
			],
			{"groep": 1},
		),
		(
			"Griepprik op kantoor (voorbij)",
			40,
			"De bedrijfsarts was op 4 november op kantoor.",
			["De bedrijfsarts zette op 4 november de griepprik voor wie zich had opgegeven."],
			{"groep": 1, "tot": -20},
		),
	],
	"bouw": [
		(
			"Hoogste punt bereikt in Dalfsen",
			2,
			"De staalconstructie van de bedrijfshal staat. Vrijdag pannenbier op de bouwplaats.",
			[
				"Dinsdag is het laatste spant van de bedrijfshal in Dalfsen geplaatst, een week eerder dan gepland. De dakplaten volgen na de jaarwisseling.",
				"Vrijdag om 15.00 uur is er pannenbier op de bouwplaats voor iedereen die aan het werk heeft meegewerkt. Helm en schoenen mee: het terrein is nog bouwplaats.",
			],
			{"vast": 1},
		),
		(
			"Scannen in de container: zo werkt het",
			6,
			"Op de vier grootste werken staat een container met voorraad. Pak je iets, scan het dan met je telefoon.",
			[
				"Op de vier grootste lopende werken staat sinds kort een container met schroeven, kit, plaatmateriaal en beschermingsmiddelen. Wat je pakt, scan je met je telefoon; dan weet de werf wat er aangevuld moet worden en komt het verbruik op het goede project.",
				"De scanner staat onder Snel naar op dit intranet. Kies je werk, scan de verpakking en kies het aantal. Ligt er iets niet meer, pak het en scan het toch: kantoor ziet dan dat de voorraad niet klopt.",
			],
			{},
		),
		(
			"Toolbox: werken op hoogte in de winter",
			13,
			"Gladde steigers en vroeg donker. De toolbox van deze maand gaat over valgevaar.",
			[
				"Deze maand gaat de toolbox over werken op hoogte in de winter: gladde steigerdelen, rijp op het dak en vroeg donker. De uitvoerder houdt hem op elk werk in de eerste week van de maand.",
				"Teken de presentielijst; die gaat naar de veiligheidskundige.",
			],
			{},
		),
		(
			"Welkom aan onze nieuwe werkvoorbereider",
			20,
			"Het kantoor is sinds deze maand een werkvoorbereider rijker.",
			["Sinds het begin van de maand werkt er een nieuwe werkvoorbereider op kantoor, voor de utiliteitswerken. Loop gerust even langs op de eerste verdieping."],
			{},
		),
	],
	"installatie": [
		(
			"Storingsdienst rond de feestdagen",
			4,
			"Het rooster voor de storingsdienst van 24 december tot en met 2 januari staat vast.",
			[
				"Het rooster voor de storingsdienst rond de feestdagen staat vast en hangt in beide vestigingen. Ruilen kan in overleg met de servicecoördinator, tot een week van tevoren.",
				"Denk aan de busvoorraad: vul voor de kerst aan, de groothandel is tussen kerst en oud en nieuw beperkt open.",
			],
			{"vast": 1},
		),
		(
			"Vestiging Deventer verhuist naar de Hanzeweg",
			16,
			"Per 1 februari zit de vestiging Deventer op een nieuw adres, met een groter magazijn.",
			["Per 1 februari verhuist de vestiging Deventer naar een pand aan de Hanzeweg. Er komt een groter magazijn en een eigen ruimte voor prefab. De verhuizing zelf is in de laatste week van januari."],
			{},
		),
		(
			"Cursus warmtepompen: nog drie plekken",
			27,
			"In februari is er een tweedaagse cursus over het inregelen van warmtepompen.",
			["In februari geeft de leverancier een tweedaagse cursus over het inregelen van lucht-waterwarmtepompen. Er zijn nog drie plekken; geef je op bij je vestigingsleider."],
			{},
		),
	],
	"advies": [
		(
			"Kennisuur: rekenen aan houten verdiepingsvloeren",
			5,
			"Donderdag om 16.00 uur in de grote vergaderzaal, ook online te volgen.",
			["Donderdag om 16.00 uur is het kennisuur van deze maand: rekenen aan houten verdiepingsvloeren, met de trillingstoets als onderwerp. In de grote vergaderzaal en online."],
			{"vast": 1},
		),
		(
			"Nieuwe opdracht: constructief ontwerp voor een school in Kampen",
			18,
			"Het bureau maakt het constructief ontwerp voor een nieuwe basisschool.",
			["Het bureau heeft de opdracht gekregen voor het constructief ontwerp van een nieuwe basisschool in Kampen. Het team wordt deze week samengesteld."],
			{},
		),
		(
			"Urenstaten voor de 5e van de maand",
			31,
			"Een herinnering: de uren van de vorige maand staan er voor de 5e in.",
			["De facturen gaan op de 6e de deur uit. Zorg dat je uren van de vorige maand er voor de 5e in staan en zijn ingediend."],
			{},
		),
	],
	"sonderingen": [
		(
			"Nieuwe sondeerrups in gebruik",
			7,
			"De tweede rups is afgeleverd en gekeurd. Hij staat deze week in Hasselt.",
			["De tweede sondeerrups is afgeleverd en gekeurd. Deze week draait hij zijn eerste werk in Hasselt. De instructie voor de bediening staat in het handboek."],
			{"vast": 1},
		),
		(
			"Veldwerk bij vorst",
			19,
			"Bij vorst in de grond beslist de veldwerkleider de avond ervoor of een werk doorgaat.",
			["Bij vorst in de grond beslist de veldwerkleider de avond ervoor of een werk doorgaat. Je krijgt bericht voor 18.00 uur."],
			{},
		),
	],
	"hout": [
		(
			"Zagerij dicht voor onderhoud op 12 januari",
			3,
			"De lintzaag krijgt een grote beurt. Zaagwerk op maat kan die dag niet.",
			[
				"Op maandag 12 januari is de zagerij dicht voor onderhoud aan de lintzaag. Zaagwerk op maat kan die dag niet; afhalen uit voorraad gaat gewoon door.",
				"Plan orders met zaagwerk voor die week een dag later in.",
			],
			{"vast": 1},
		),
		(
			"Houtherkomst: wat verandert er per 30 december",
			11,
			"Vanaf 30 december moet bij elke partij hout de herkomst zijn vastgelegd.",
			[
				"Vanaf 30 december geldt de Europese verordening tegen ontbossing voor ons hout. Bij elke partij moet de herkomst zijn vastgelegd voor ze verkocht wordt.",
				"Bij de inkoop leggen we dat vast op de partij. Komt er een partij binnen zonder papieren, zet haar dan apart en meld het bij inkoop.",
			],
			{},
		),
		(
			"Nieuwe partij azobé binnen",
			22,
			"Er ligt een nieuwe partij azobé, in balken en in damwandplanken.",
			["Er is een nieuwe partij azobé binnen, in balken en in damwandplanken. De partij ligt in loods 2 en staat in de voorraad."],
			{},
		),
	],
	"materieel": [
		(
			"Keuring van het klein materieel in januari",
			5,
			"Alle handgereedschap met een stekker wordt in januari gekeurd. Lever het in bij de werkplaats.",
			["In januari keurt de werkplaats al het elektrisch handgereedschap. Lever in wat je in de bus of op het werk hebt liggen; je krijgt het dezelfde week terug met een nieuwe sticker."],
			{"vast": 1},
		),
		(
			"Twee nieuwe verreikers in de verhuur",
			17,
			"De vloot is uitgebreid met twee verreikers van zeven meter.",
			["De verhuurvloot is uitgebreid met twee verreikers met een hefhoogte van zeven meter. Reserveren kan bij de planning van Materieel."],
			{},
		),
	],
}


def _schrijver(bedrijf: str) -> str | None:
	"""De directeur van het bedrijf tekent voor het nieuws."""
	return frappe.db.get_value("Employee", {"company": bedrijf, "designation": "Directeur", "status": "Active"}, "employee_name", order_by="date_of_joining asc")


def maak() -> dict:
	"""Kleur, welkomsttekst en nieuws per bedrijf van de groep. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	intranet.na_migratie()
	bedrijven = {b["sleutel"]: b["naam"] for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])}
	if not bedrijven:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	vandaag, gemaakt = today(), 0
	for sleutel, naam in bedrijven.items():
		bedrijfsinstellingen.voor(naam)
		# Alleen invullen wat leeg is: wat iemand zelf koos, blijft staan.
		huidig = frappe.db.get_value("Bedrijfsinstellingen", naam, ["huisstijl_kleur", "intranet_welkom"], as_dict=True)
		if not huidig.huisstijl_kleur:
			frappe.db.set_value("Bedrijfsinstellingen", naam, "huisstijl_kleur", KLEUREN[sleutel])
		if not huidig.intranet_welkom:
			frappe.db.set_value("Bedrijfsinstellingen", naam, "intranet_welkom", WELKOM[sleutel])
		schrijver = _schrijver(naam)
		for titel, geleden, samenvatting, alineas, extra in BERICHTEN.get(sleutel, []):
			if frappe.db.exists("Intranetbericht", {"bedrijf": naam, "titel": titel}):
				continue
			frappe.get_doc(
				{
					"doctype": "Intranetbericht",
					"titel": titel,
					"bedrijf": naam,
					"voor_groep": extra.get("groep", 0),
					"vastgepind": extra.get("vast", 0),
					"gepubliceerd": 1,
					"datum": add_days(vandaag, -geleden),
					"tot": add_days(vandaag, extra["tot"]) if "tot" in extra else None,
					"samenvatting": samenvatting,
					"tekst": "".join(f"<p>{frappe.utils.escape_html(a)}</p>" for a in alineas),
					"auteur": schrijver,
				}
			).insert(ignore_permissions=True)
			gemaakt += 1
	profiel._vastleggen()
	return {"bedrijven": len(bedrijven), "berichten": gemaakt, "totaal": frappe.db.count("Intranetbericht", {"bedrijf": ("in", list(bedrijven.values()))})}
