"""Het demonstratiebedrijf, deel juridische zaken: de geschillen die een bouwgroep van deze omvang heeft.

Een opdrachtgever die de aannemer aansprakelijk stelt voor vochtschade, een projectontwikkelaar die het meerwerk niet
betaalt, een zorginstelling na een legionellabesmetting, een verzekeraar na scheurvorming door een constructiefout,
een ontbindingsverzoek bij de kantonrechter, een kort geding om gehuurd materieel terug te krijgen, een geweigerde
vergunning en een kabelschade die geschikt is. Met forum, zaaknummer, advocaat, vordering, voorziening, kans, de
advocaatkosten als inkoopfacturen en de zittingen: gehouden, gepland (de eerste in januari) en uitgesteld.

Alles is verzonnen: de zaken, de advocatenkantoren en de zaaknummers. Opnieuw draaien maakt niets dubbel.

    bench --site <site> execute openaec_bouw.demo_juridisch.maak
"""

import random

import frappe
from frappe.utils import add_days, getdate, today

from openaec_bouw import demo, juridisch

ADVOCATEN = [
	("Hanzekade Advocaten (verzonnen)", "mr. E. Lindeboom"),
	("Van Ravesteyn & Ter Veld Advocaten (verzonnen)", "mr. J.P. ter Veld"),
	("Arbeidsrecht Salland Advocaten (verzonnen)", "mr. S. Okafor"),
]

# Per zaak: bedrijf (sleutel), wederpartij (klant, leverancier, medewerker of los), en de zittingen als (dagen vanaf
# vandaag, soort, locatie, status). De dagen zijn zo gekozen dat er altijd iets gehouden en iets gepland is.
ZAKEN = [
	{
		"sleutel": "bouw", "titel": "Vochtschade renovatie portiekwoningen", "soort": "Bouwgeschil", "rol": "Gedaagde",
		"klant": "Woonstichting De Veste", "forum": "Raad van Arbitrage voor de Bouw", "instantie": "Raad van Arbitrage voor de Bouw, Utrecht",
		"zaaknummer": "RvA 74.512", "advocaat": 0, "status": "Procedure loopt", "begin": -240, "vordering": 485000, "voorziening": 120000, "kans": "Redelijk",
		"samenvatting": "De woningcorporatie stelt dat na de renovatie van 48 portiekwoningen in meerdere woningen vocht en schimmel is ontstaan door een ontbrekende dampremmende laag. Zij vordert herstel en vervangende woonruimte voor de bewoners.",
		"standpunt": "De dampremmende laag is aangebracht volgens bestek en tekening; het vocht komt volgens het eigen onderzoek door het stookgedrag en een ventilatiesysteem dat de corporatie zelf heeft geleverd. Een deel van de klachten erkennen we; daar is herstel aangeboden.",
		"zittingen": [(-150, "Schikkingsoverleg", "Kantoor van de corporatie", "Gehouden"), (-60, "Zitting arbiters", "Raad van Arbitrage, Utrecht", "Uitgesteld"), (32, "Zitting arbiters", "Raad van Arbitrage, Utrecht", "Gepland")],
		"kosten": [(-200, 6850), (-120, 9400), (-45, 4200)],
	},
	{
		"sleutel": "bouw", "titel": "Onbetaald meerwerk nieuwbouw bedrijfshal", "soort": "Incasso", "rol": "Eiser",
		"klant": "Hanzepoort Ontwikkeling BV", "forum": "Rechtbank", "instantie": "Rechtbank Overijssel, locatie Zwolle",
		"zaaknummer": "C/08/301457 / HA ZA 26-212", "advocaat": 1, "status": "Procedure loopt", "begin": -300, "vordering": 212400, "voorziening": 0, "kans": "Groot",
		"samenvatting": "De ontwikkelaar betaalt de meerwerkfacturen voor de verzwaarde vloer en de extra brandscheidingen niet. Hij stelt dat het meerwerk niet schriftelijk is opgedragen.",
		"standpunt": "Het meerwerk is per e-mail opgedragen door de projectmanager van de ontwikkelaar en in de bouwvergaderingen vastgelegd; de notulen zijn ondertekend.",
		"zittingen": [(-70, "Comparitie", "Rechtbank Overijssel, Zwolle", "Gehouden"), (55, "Getuigenverhoor", "Rechtbank Overijssel, Zwolle", "Gepland")],
		"kosten": [(-280, 3200), (-90, 7650), (-60, 1450)],
	},
	{
		"sleutel": "installatie", "titel": "Legionella in de warmwaterinstallatie zorgcentrum", "soort": "Aansprakelijkheid", "rol": "Gedaagde",
		"klant": "Zorggroep Het Hooge Veld", "forum": "Mediation", "instantie": "Mediationbureau Oost (verzonnen)",
		"zaaknummer": "", "advocaat": 0, "status": "Mediation", "begin": -120, "vordering": 95000, "voorziening": 35000, "kans": "Redelijk",
		"samenvatting": "Na een legionellabesmetting in een vleugel van het zorgcentrum stelt de zorggroep ons aansprakelijk voor de kosten van het spoelen, de vervangende voorzieningen en de gederfde inkomsten.",
		"standpunt": "De installatie is in 2023 opgeleverd en goedgekeurd. Het beheersplan legionella lag bij de zorggroep; de temperatuurlogging laat zien dat de circulatie maandenlang uit stond.",
		"zittingen": [(-30, "Mediationgesprek", "Mediationbureau Oost, Deventer", "Gehouden"), (20, "Mediationgesprek", "Mediationbureau Oost, Deventer", "Gepland")],
		"kosten": [(-100, 2400)],
	},
	{
		"sleutel": "advies", "titel": "Scheurvorming parkeerdek door rekenfout", "soort": "Aansprakelijkheid", "rol": "Gedaagde",
		"klant": "Kampereiland Vastgoed BV", "forum": "Rechtbank", "instantie": "Rechtbank Gelderland, locatie Zutphen",
		"zaaknummer": "C/05/402318 / HA ZA 26-388", "advocaat": 1, "status": "Dagvaarding", "begin": -90, "vordering": 340000, "voorziening": 75000, "kans": "Klein",
		"samenvatting": "In het parkeerdek ontstonden scheuren; de eigenaar stelt dat de wapening te licht is berekend en dagvaardt het adviesbureau. De beroepsaansprakelijkheidsverzekeraar is ingelicht.",
		"standpunt": "Een rekenfout in de doorbuiging is erkend; de schade is volgens de eigen deskundige beperkt tot het herstel van twee velden. De verzekeraar voert het verweer.",
		"zittingen": [(76, "Mondelinge behandeling", "Rechtbank Gelderland, Zutphen", "Gepland")],
		"kosten": [(-60, 5100)],
	},
	{
		"sleutel": "bouw", "titel": "Ontbinding arbeidsovereenkomst na disfunctioneren", "soort": "Arbeidszaak", "rol": "Verzoeker",
		"medewerker": True, "forum": "Kantonrechter", "instantie": "Rechtbank Overijssel, team kanton Zwolle",
		"zaaknummer": "11234567 \\ AR VERZ 26-118", "advocaat": 2, "status": "Uitspraak", "begin": -110, "vordering": 0, "voorziening": 18500, "kans": "Groot",
		"samenvatting": "Verzoek tot ontbinding van de arbeidsovereenkomst op de d-grond (disfunctioneren) na twee matige beoordelingen en een verbetertraject dat niet tot verbetering heeft geleid.",
		"standpunt": "Het dossier is compleet: beoordelingen, verbeterplan met begeleiding en tussentijdse gesprekken. De transitievergoeding is voorzien.",
		"zittingen": [(-40, "Mondelinge behandeling", "Rechtbank Overijssel, Zwolle", "Gehouden"), (26, "Uitspraak", "Rechtbank Overijssel, Zwolle", "Gepland")],
		"kosten": [(-100, 3900), (-40, 2650)],
	},
	{
		"sleutel": "materieel", "titel": "Teruggave verreiker en huurachterstand", "soort": "Contractgeschil", "rol": "Eiser",
		"klant": "Bouwcombinatie Veluwerand VOF", "forum": "Voorzieningenrechter (kort geding)", "instantie": "Rechtbank Gelderland, locatie Arnhem",
		"zaaknummer": "C/05/419902 / KG ZA 26-301", "advocaat": 1, "status": "Uitspraak", "begin": -75, "vordering": 48300, "voorziening": 0, "kans": "Groot",
		"samenvatting": "De huurder gebruikt de verreiker na het einde van de huur en betaalt vier maanden huur niet. In kort geding is teruggave en betaling gevorderd.",
		"standpunt": "De huurovereenkomst is opgezegd; de keuring is verlopen, dus de machine mag niet meer worden ingezet.",
		"afloop": "De voorzieningenrechter heeft teruggave binnen drie dagen op straffe van een dwangsom en betaling van € 31.200 toegewezen. De verreiker is opgehaald; voor het restant loopt de incasso.",
		"zittingen": [(-50, "Kort geding", "Rechtbank Gelderland, Arnhem", "Gehouden"), (-36, "Uitspraak", "Rechtbank Gelderland, Arnhem", "Gehouden")],
		"kosten": [(-55, 4300)],
	},
	{
		"sleutel": "hout", "titel": "Geweigerde vergunning uitbreiding houtloods", "soort": "Bestuursrecht", "rol": "Eiser",
		"klant": "Gemeente Noordermeer", "forum": "Rechtbank", "instantie": "Rechtbank Overijssel, bestuursrecht",
		"zaaknummer": "ZWO 26/1873", "advocaat": 0, "status": "Procedure loopt", "begin": -210, "vordering": 0, "voorziening": 0, "kans": "Redelijk",
		"samenvatting": "De omgevingsvergunning voor de uitbreiding van de houtloods is geweigerd vanwege geluid naar de nieuwe woonwijk. Het bezwaar is ongegrond verklaard; nu loopt het beroep.",
		"standpunt": "Het akoestisch onderzoek laat zien dat de normen met een geluidscherm worden gehaald; de gemeente heeft dat onderzoek niet meegewogen.",
		"zittingen": [(97, "Mondelinge behandeling", "Rechtbank Overijssel, Zwolle", "Gepland")],
		"kosten": [(-180, 2900), (-30, 1800)],
	},
	{
		"sleutel": "sonderingen", "titel": "Kabelschade bij sondering", "soort": "Aansprakelijkheid", "rol": "Gedaagde",
		"klant": "Netbeheer Oostland NV (verzonnen)", "forum": "Onderhandeling", "instantie": "",
		"zaaknummer": "", "advocaat": None, "status": "Geschikt", "begin": -260, "vordering": 18400, "voorziening": 0, "kans": "",
		"samenvatting": "Bij een sondering is een middenspanningskabel geraakt die niet op de KLIC-tekening stond. De netbeheerder vorderde de herstelkosten en de kosten van de storing.",
		"standpunt": "De KLIC-melding was gedaan en de kabel lag buiten de getekende ligging; de netbeheerder is mede verantwoordelijk.",
		"afloop": "Geschikt voor € 9.000 zonder erkenning van aansprakelijkheid; betaald door de aansprakelijkheidsverzekeraar boven het eigen risico van € 2.500.",
		"zittingen": [(-200, "Schikkingsoverleg", "Kantoor netbeheerder", "Gehouden")],
		"kosten": [],
	},
]


def _advocaat(index: int) -> frappe._dict:
	naam, persoon = ADVOCATEN[index]
	bestaand = frappe.db.get_value("Supplier", {"supplier_name": naam}, "name")
	if not bestaand:
		bestaand = frappe.get_doc({"doctype": "Supplier", "supplier_name": naam, "supplier_group": demo._groep("Supplier Group", "Adviseur"), "country": "Netherlands"}).insert(ignore_permissions=True).name
	return frappe._dict(name=bestaand, naam=naam, persoon=persoon)


def _wederpartij(z: dict, bedrijf: str) -> tuple:
	if z.get("medewerker"):
		# Iemand die na matige beoordelingen is vertrokken (demo_loopbaan), anders de eerste de beste.
		from openaec_bouw.demo_loopbaan import REDENEN

		m = frappe.db.get_value("Employee", {"company": bedrijf, "status": "Left", "reason_for_leaving": REDENEN[4]}, ["name", "employee_name"], as_dict=True, order_by="relieving_date desc")
		return ("Employee", m.name, m.employee_name) if m else (None, None, "Een voormalig medewerker")
	klant = frappe.db.get_value("Customer", {"customer_name": z["klant"]}, "name")
	return ("Customer", klant, z["klant"]) if klant else (None, None, z["klant"])


def _behandelaar(bedrijf: str) -> str | None:
	"""Het hoofd juridische zaken van de holding, anders de directeur van het bedrijf."""
	hoofd = frappe.db.get_value("Department", {"xyz_soort": "Juridische zaken", "disabled": 0, "xyz_hoofd": ("is", "set")}, "xyz_hoofd")
	return hoofd or frappe.db.get_value("Employee", {"company": bedrijf, "status": "Active", "designation": "Directeur"}, "name")


def maak(zaad: int = 2026) -> dict:
	"""De juridische zaken van de groep, met zittingen en advocaatkosten."""
	frappe.only_for("System Manager")
	juridisch.na_migratie()
	rng = random.Random(f"{zaad}-juridisch")
	uit = {"zaken": 0, "zittingen": 0, "facturen": 0, "fouten": 0}
	per_sleutel = {b["sleutel"]: b for b in demo.BEDRIJVEN}
	for z in ZAKEN:
		b = per_sleutel[z["sleutel"]]
		if not frappe.db.exists("Company", b["naam"]) or frappe.db.exists("Juridische Zaak", {"bedrijf": b["naam"], "titel": z["titel"]}):
			continue
		frappe.db.savepoint("juridisch")
		try:
			soort, partij, naam = _wederpartij(z, b["naam"])
			advocaat = _advocaat(z["advocaat"]) if z["advocaat"] is not None else None
			project = frappe.db.get_value("Project", {"company": b["naam"], "customer": partij}, "name") if soort == "Customer" else None
			doc = frappe.get_doc(
				{
					"doctype": "Juridische Zaak",
					"titel": z["titel"],
					"bedrijf": b["naam"],
					"soort": z["soort"],
					"rol": z["rol"],
					"project": project,
					"wederpartij_soort": soort,
					"wederpartij": partij,
					"wederpartij_naam": naam,
					"status": z["status"],
					"datum_begin": add_days(today(), z["begin"]),
					"forum": z["forum"],
					"instantie": z["instantie"],
					"zaaknummer": z["zaaknummer"],
					"advocaat": advocaat.name if advocaat else None,
					"advocaat_naam": advocaat.persoon if advocaat else None,
					"behandelaar": _behandelaar(b["naam"]),
					"vordering": z["vordering"],
					"voorziening": z["voorziening"],
					"kans": z["kans"],
					"samenvatting": f"<p>{z['samenvatting']}</p>",
					"standpunt": z["standpunt"],
					"afloop": z.get("afloop"),
					"zittingen": [
						{"datum": f"{add_days(today(), dagen)} {rng.choice(('09:30', '10:00', '11:15', '13:30', '14:00'))}:00", "soort": s, "locatie": plek, "status": status}
						for dagen, s, plek, status in z["zittingen"]
					],
				}
			).insert(ignore_permissions=True)
			uit["zaken"] += 1
			uit["zittingen"] += len(doc.zittingen)
			if advocaat:
				bedrijf = frappe._dict(name=b["naam"], sleutel=b["sleutel"])
				for dagen, bedrag in z["kosten"]:
					datum = str(max(getdate(add_days(today(), dagen)), getdate(doc.datum_begin)))
					factuur = demo._inkoop(rng, bedrijf, advocaat, datum, project, "juridisch", bedrag, bijlage=False)
					factuur.db_set("xyz_juridische_zaak", doc.name, update_modified=False)
					uit["facturen"] += 1
				doc.reload()
				doc.save(ignore_permissions=True)  # de kosten tellen
		except Exception:
			frappe.db.rollback(save_point="juridisch")
			frappe.log_error(title=f"Demo juridisch {z['titel']}")
			uit["fouten"] += 1
	frappe.db.commit()
	return uit
