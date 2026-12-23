"""Het demonstratiebedrijf, deel contractgeld: inhoudingen, garanties en vragen aan de ontwerpende partij.

Bij de aannemer van de groep (`demo.BEDRIJVEN`, sleutel "bouw"):

- **inhoudingen** op drie lopende en de vier laatst opgeleverde werken (het vierde lopende werk heeft een garantie
  in plaats van een inhouding): 5% met een maximum en een datum van vrijval op het project, het ingehouden bedrag op de conceptfacturen aan de opdrachtgever en op de conceptfacturen
  van onderaannemers. Eén werk is al vrijgegeven, één valt binnenkort vrij en één is over de datum. Alleen
  conceptfacturen worden aangepast; een geboekte factuur blijft zoals ze is;
- **twaalf garanties**: afgegeven aan opdrachtgevers en ontvangen van onderaannemers, als bankgarantie,
  concerngarantie, borgtocht en waarborgsom, in elke stand (aangevraagd, lopend, vrijgegeven, ingeroepen, verlopen);
- **vijfentwintig projectvragen** op vijf werken: concept, gesteld (drie te laat), beantwoord, gesloten en
  vervallen, met de gevolgen voor kosten en planning.

Alles is verzonnen: de bureaus, de nummers en de bedragen. Opnieuw draaien maakt niets dubbel: een project dat al een
percentage heeft, een garantie met hetzelfde nummer en een vraag met hetzelfde onderwerp worden overgeslagen.

    bench --site <site> execute openaec_bouw.demo_contractgeld.maak
"""

import random

import frappe
from frappe.utils import add_days, flt, getdate, today

from openaec_bouw import demo, inhoudingen

PERCENTAGE = 5
ONDERHOUDSTERMIJN = 182  # dagen na de oplevering van een lopend werk
# De opgeleverde werken, het laatst opgeleverde eerst: dagen vanaf vandaag tot de vrijval, en of er al is vrijgegeven.
OPGELEVERD = [(130, False), (21, False), (-12, False), (-75, True)]

AFGEGEVEN, ONTVANGEN = "Afgegeven aan opdrachtgever", "Ontvangen van onderaannemer of leverancier"
EINDDATUM, OPLEVERING, ONDERHOUD = "Tot een einddatum", "Tot de oplevering", "Tot het einde van de onderhoudstermijn"

# (werk, soort, richting, bedrag of deel van de aanneemsom, ingang in dagen vanaf vandaag, looptijd, einde in dagen,
# status, provisie per jaar, opmerking). Werk: "L0".."L3" lopend, "O0".."O3" opgeleverd.
GARANTIES = [
	("L0", "Bankgarantie", AFGEGEVEN, 0.05, -200, ONDERHOUD, None, "Lopend", 1.25, "In plaats van de inhouding van 5%; model van de opdrachtgever."),
	("L1", "Bankgarantie", AFGEGEVEN, 0.05, -150, EINDDATUM, 400, "Lopend", 1.25, "Uitvoeringsgarantie volgens het bestek."),
	("L2", "Concerngarantie", AFGEGEVEN, 0.10, -90, OPLEVERING, None, "Lopend", 0, "Afgegeven door de holding; geen bank."),
	("L3", "Bankgarantie", AFGEGEVEN, 0.05, 14, EINDDATUM, 600, "Aangevraagd", 1.4, "Aangevraagd bij de bank; de opdrachtgever wil haar voor de eerste termijn."),
	("O0", "Bankgarantie", AFGEGEVEN, 0.05, -420, EINDDATUM, 25, "Lopend", 1.25, "Loopt af aan het einde van de onderhoudstermijn; het origineel terugvragen."),
	("O1", "Bankgarantie", AFGEGEVEN, 0.05, -500, EINDDATUM, 75, "Lopend", 1.1, "Onderhoudsgarantie na de oplevering."),
	("O2", "Bankgarantie", AFGEGEVEN, 0.05, -640, EINDDATUM, -40, "Vrijgegeven", 1.25, "Origineel terug van de opdrachtgever en ingeleverd bij de bank."),
	("O3", "Bankgarantie", AFGEGEVEN, 0.05, -800, EINDDATUM, -70, "Verlopen", 1.25, "Verlopen zonder dat het origineel terug is; navragen bij de opdrachtgever."),
	("L0", "Bankgarantie", ONTVANGEN, 45000, -160, EINDDATUM, 210, "Lopend", 0, "Zekerheid van de onderaannemer voor de vooruitbetaling op het staalwerk."),
	("L1", "Waarborgsom", ONTVANGEN, 15000, -120, OPLEVERING, None, "Lopend", 0, "Gestort op de rekening van het bedrijf; terug na de oplevering zonder gebreken."),
	("L2", "Borgtocht", ONTVANGEN, 60000, -60, EINDDATUM, 330, "Lopend", 0, "Borgtocht van de moedermaatschappij van de onderaannemer."),
	("O1", "Bankgarantie", ONTVANGEN, 30000, -380, EINDDATUM, -20, "Ingeroepen", 0, "Ingeroepen: de onderaannemer heeft de lekkage aan het dak na twee aanmaningen niet hersteld."),
]

BUREAUS = {
	"architect": ("Architectenbureau Havenzicht (verzonnen)", "De projectarchitect"),
	"constructeur": ("Constructiebureau IJsselstaal (verzonnen)", "De constructeur van het werk"),
	"installatie": ("Adviesbureau Klimaat en Installatie Oost (verzonnen)", "De installatieadviseur"),
	"opdrachtgever": (None, "De projectleider van de opdrachtgever"),
}

# (werk, onderwerp, vraag, discipline, aan, verwijzing, status, gesteld (dagen geleden), antwoord nodig over (dagen
# na het stellen), beantwoord na (dagen), antwoord, kosten, planning, toelichting)
VRAGEN = [
	("L0", "Peil van de begane grondvloer bij de entree", "Op de plattegrond staat het peil bij de entree op P = 0, op doorsnede B-B op P - 20 mm. Welke maat geldt, en loopt de vloer af naar de pui?", "Bouwkundig", "architect", "BK-101 versie C en BK-301 versie B", "Gesloten", 96, 7, 5, "De doorsnede geldt: P - 20 mm ter plaatse van de pui, afschot over de eerste 1,5 meter. De plattegrond wordt aangepast in versie D.", 0, 0, ""),
	("L0", "Sparing in de kernwand voor de hoofdleiding", "De sparing van 400 x 400 mm in kernwand K2 staat niet op de wapeningstekening. Mag ze na het storten geboord worden of moet de wapening worden aangepast?", "Constructie", "constructeur", "C-204 versie B, as 4/C", "Gesloten", 80, 5, 9, "Niet boren. De sparing komt in de bekisting met vier wisselstaven rond 16 om de opening; de gewijzigde wapeningstekening volgt.", 1, 1, "Extra wapening en een dag vertraging van de stort van de kernwand."),
	("L0", "Kleur van de aluminium kozijnen", "In het bestek staat RAL 7016, op de geveltekening RAL 7021. Welke kleur bestellen we?", "Bouwkundig", "architect", "Bestek 30.31 en BK-401 versie B", "Beantwoord", 34, 7, 6, "RAL 7021, structuurlak. Het bestek wordt met een nota van wijziging gelijkgetrokken.", 0, 0, ""),
	("L0", "Positie van de hemelwaterafvoeren aan de achtergevel", "De hemelwaterafvoeren vallen op de tekening voor de te openen ramen. Mogen ze 600 mm naar links?", "Bouwkundig", "architect", "BK-402 versie A", "Gesteld", 12, 21, None, "", 0, 0, ""),
	("L0", "Belasting op de verdiepingsvloer door de luchtbehandelingskast", "De kast weegt volgens de leverancier 1.850 kg in plaats van de 1.200 kg uit het ontwerp. Kan de kanaalplaatvloer dat hebben, of komt er een staalframe onder?", "Constructie", "constructeur", "C-310 versie A en de productbladen van de leverancier", "Gesteld", 21, 7, None, "", 0, 0, ""),
	("L0", "Brandwerendheid van de doorvoeringen in de meterkast", "Welke brandwerendheid geldt voor de doorvoeringen tussen de meterkast en het trappenhuis: 30 of 60 minuten?", "Installaties", "installatie", "W-110 versie B", "Concept", None, None, None, "", 0, 0, ""),
	("L1", "Bestaande balklaag op de eerste verdieping", "Bij het slopen blijkt de balklaag 63 x 160 mm hart op hart 610 mm in plaats van 71 x 196 mm. Voldoet dat voor de nieuwe kantoorfunctie?", "Constructie", "constructeur", "C-102 versie A, bestaande toestand", "Gesloten", 110, 5, 4, "Voldoet niet. Tussen elke twee balken komt een balk 71 x 196 mm bij; zie de aanvullende berekening.", 1, 1, "Extra hout en twee dagen timmerwerk; de vloerafwerking schuift een week op."),
	("L1", "Hoogte van het verlaagde plafond in de gang", "De kanalen van de ventilatie vragen 420 mm, het plafond hangt volgens de doorsnede op 300 mm onder de vloer. Mag het plafond in de gang naar 2.400 mm?", "Installaties", "installatie", "W-201 versie B en BK-302 versie B", "Gesloten", 75, 7, 12, "Akkoord met 2.400 mm in de gang; in de kantoren blijft het 2.600 mm. De kanalen kruisen alleen in de gang.", 0, 0, ""),
	("L1", "Monumentale trap: behouden of vervangen", "De trap heeft houtworm in de onderste vier treden. Herstellen we met behoud of vervangen we de onderste steek?", "Bouwkundig", "opdrachtgever", "Opnamerapport bestaande toestand, foto 14 tot en met 19", "Beantwoord", 28, 10, 13, "Herstellen met behoud; de vier treden vervangen in eiken en de rest behandelen. Graag een prijs voor het akkoord.", 1, 0, "Prijsopgave voor het herstel volgt."),
	("L1", "Aansluiting van het nieuwe kozijn op het bestaande metselwerk", "Het detail gaat uit van een spouw van 60 mm; de bestaande gevel is steens zonder spouw. Hoe wordt de aansluiting waterdicht?", "Bouwkundig", "architect", "Detail D-12 versie A", "Gesteld", 19, 28, None, "", 0, 0, ""),
	("L1", "Plaats van de verdeelkast", "De verdeelkast staat op de tekening in de vluchtroute. Mag ze naar de berging naast de pantry?", "Installaties", "installatie", "E-101 versie A", "Gesteld", 6, 10, None, "", 0, 0, ""),
	("L1", "Type vloerafwerking in de natte ruimten", "Het bestek noemt een gietvloer, de afwerkstaat tegels. Wat wordt het?", "Bouwkundig", "architect", "Bestek 42.10 en de afwerkstaat versie B", "Vervallen", 60, 7, None, "", 0, 0, ""),
	("L2", "Ankers van de staalconstructie in de fundering", "De ankergroepen op as 3 en as 7 botsen met de wapening van de funderingsbalk. Mogen de ankers 50 mm verschuiven?", "Constructie", "constructeur", "C-110 versie B en S-201 versie A", "Gesloten", 88, 3, 3, "Verschuiven mag tot 40 mm in de lengterichting van de balk; de voetplaten krijgen slobgaten. Zie de aangepaste S-201 versie B.", 0, 0, ""),
	("L2", "Dikte van de bedrijfsvloer bij de laadkuil", "Is de vloer bij de laadkuil ook 180 mm, of geldt daar de verzwaarde vloer van 220 mm?", "Constructie", "constructeur", "C-120 versie A", "Beantwoord", 25, 5, 4, "Bij de laadkuil 220 mm over een strook van 6 meter, met dubbele netten.", 1, 0, "Meer beton en wapening over 6 x 24 meter."),
	("L2", "Overheaddeuren: vrije doorrijhoogte", "De opdrachtgever noemt 4,50 meter, de tekening 4,20 meter. Welke hoogte geldt?", "Bouwkundig", "opdrachtgever", "BK-201 versie B", "Gesteld", 16, 7, None, "", 0, 0, ""),
	("L2", "Capaciteit van de hemelwaterafvoer van het dak", "Voldoet het aantal noodoverstorten bij de nieuwe dakrand? De berekening hoort bij de oude dakrandhoogte.", "Installaties", "installatie", "W-301 versie A", "Gesteld", 4, 14, None, "", 0, 0, ""),
	("L2", "Brandscheiding tussen hal en kantoor", "De wand staat als 60 minuten op de plattegrond, maar het kozijn erin heeft geen eis. Welke eis geldt voor het kozijn en het glas?", "Bouwkundig", "architect", "BK-101 versie C en het brandveiligheidsrapport", "Concept", None, None, None, "", 0, 0, ""),
	("L3", "Fundering van de aanbouw naast de bestaande kelder", "De nieuwe strook komt 600 mm hoger dan de aanleg van de bestaande kelderwand. Moet er ondersabeld worden?", "Constructie", "constructeur", "C-101 versie A", "Gesloten", 70, 5, 6, "Geen ondersabeling; de nieuwe strook wordt getrapt aangelegd tot op het niveau van de kelder over 1,2 meter.", 1, 0, "Meer grondwerk en beton bij de aansluiting."),
	("L3", "Dakbeschot zichtbaar of afgewerkt", "Blijft het dakbeschot in de woonkamer in het zicht, of komt er een gipsplafond tegen?", "Bouwkundig", "opdrachtgever", "BK-301 versie A", "Beantwoord", 18, 7, 9, "In het zicht, vuren geschaafd en wit gebeitst.", 0, 0, ""),
	("L3", "Positie van de warmtepomp buiten", "De buitenunit staat op de tekening binnen 2 meter van de erfgrens. Voldoet dat aan de geluidseis, of moet ze naar de achtergevel?", "Installaties", "installatie", "W-101 versie A", "Gesteld", 23, 10, None, "", 0, 0, ""),
	("L3", "Latei boven de schuifpui", "De overspanning van de schuifpui is 4,8 meter geworden. Welk profiel komt er als latei?", "Constructie", "constructeur", "C-103 versie A", "Gesteld", 9, 14, None, "", 0, 0, ""),
	("L3", "Kleur van het voegwerk", "Graag de keuze voor de kleur van de voeg bij de gekozen gevelsteen.", "Bouwkundig", "architect", "Monsterbord gevelsteen", "Concept", None, None, None, "", 0, 0, ""),
	("O0", "Vloerverwarming in de behandelkamers", "Mogen de verdelers in de gangkast, zodat er geen leidingen door de behandelkamers lopen?", "Installaties", "installatie", "W-102 versie C", "Gesloten", 300, 7, 5, "Akkoord; de verdelers komen in de gangkast van elke vleugel.", 0, 0, ""),
	("O0", "Dilataties in het gevelmetselwerk", "Op de geveltekening staan geen dilataties. Graag de posities, ook in verband met de lateien.", "Bouwkundig", "architect", "BK-401 versie B", "Gesloten", 280, 7, 16, "Dilataties op de assen 2, 5 en 8 en bij elke hoek op 3 meter; zie het dilatatieadvies van de steenfabrikant.", 0, 1, "Het metselwerk van de noordgevel begon een week later."),
	("O0", "Ballast op het sedumdak", "De constructeur rekent met 90 kg/m², de dakdekker geeft 120 kg/m² verzadigd op. Is dat akkoord?", "Constructie", "constructeur", "C-401 versie B", "Vervallen", 260, 5, None, "", 0, 0, ""),
]


def _werken(bedrijf: str) -> dict:
	"""De vier lopende ("L0".."L3") en de vier laatst opgeleverde werken ("O0".."O3") van de aannemer."""
	velden = ["name", "project_name", "customer", "xyz_aanneemsom", "expected_end_date"]
	lopend = frappe.get_all("Project", filters={"company": bedrijf, "status": "Open"}, fields=velden, order_by="expected_end_date asc, name asc", limit=4)
	klaar = frappe.get_all("Project", filters={"company": bedrijf, "status": "Completed"}, fields=velden, order_by="expected_end_date desc, name desc", limit=4)
	return {**{f"L{i}": p for i, p in enumerate(lopend)}, **{f"O{i}": p for i, p in enumerate(klaar)}}


def _onderaannemers(project: str) -> list:
	"""De conceptfacturen van onderaannemers op het project: de regels op een rekening die met 71 begint."""
	return frappe.db.sql(
		"""select distinct p.name, p.supplier, p.net_total, p.posting_date from `tabPurchase Invoice` p
		join `tabPurchase Invoice Item` i on i.parent = p.name join `tabAccount` a on a.name = i.expense_account
		where p.project = %s and p.docstatus = 0 and a.account_number like '71%%' order by p.posting_date, p.name""",
		project,
		as_dict=True,
	)


def _inhoudingen(werken: dict) -> dict:
	uit = {"projecten": 0, "verkoopfacturen": 0, "inkoopfacturen": 0}
	vandaag = getdate(today())
	for sleutel, p in werken.items():
		# Het eerste lopende werk heeft een garantie in plaats van een inhouding.
		if sleutel == "L0" or flt(frappe.db.get_value("Project", p.name, "xyz_inhouding_percentage")):
			continue
		if sleutel.startswith("L"):
			vrijval, vrijgegeven = add_days(p.expected_end_date or vandaag, ONDERHOUDSTERMIJN), False
		else:
			dagen, vrijgegeven = OPGELEVERD[int(sleutel[1])]
			vrijval = add_days(vandaag, dagen)
		# Het maximum is 5% van de aanneemsom.
		maximum = round(flt(p.xyz_aanneemsom) * PERCENTAGE / 100, -2)
		frappe.db.set_value("Project", p.name, {"xyz_inhouding_percentage": PERCENTAGE, "xyz_inhouding_maximum": maximum, "xyz_inhouding_vrijval": vrijval}, update_modified=False)
		uit["projecten"] += 1
		vrij = {"xyz_inhouding_vrijgegeven": 1, "xyz_inhouding_vrijgegeven_op": add_days(vrijval, 9)} if vrijgegeven else {}
		# Alleen concepten: een geboekte factuur blijft zoals ze is.
		for f in frappe.get_all("Sales Invoice", filters={"project": p.name, "docstatus": 0, "is_return": 0}, fields=["name", "net_total"], order_by="posting_date asc, name asc"):
			bedrag = inhoudingen.voorstel(p.name, f.net_total, zonder=f.name)
			if bedrag:
				frappe.db.set_value("Sales Invoice", f.name, {"xyz_inhouding_bedrag": bedrag, **vrij}, update_modified=False)
				uit["verkoopfacturen"] += 1
		for f in _onderaannemers(p.name):
			frappe.db.set_value("Purchase Invoice", f.name, {"xyz_inhouding_bedrag": flt(flt(f.net_total) * PERCENTAGE / 100, 2), **vrij}, update_modified=False)
			uit["inkoopfacturen"] += 1
	return uit


def _garanties(zaad: int, bedrijf: str, werken: dict) -> int:
	vandaag, gemaakt = getdate(today()), 0
	bank = demo.BANK if frappe.db.exists("Bank", demo.BANK) else None
	for n, (werk, soort, richting, bedrag, ingang, looptijd, einde, status, provisie, opmerking) in enumerate(GARANTIES, start=1):
		p = werken.get(werk)
		if not p:
			continue
		# Een eigen reeks per garantie: hetzelfde zaad geeft hetzelfde nummer, ook als de lijst langer wordt.
		nummer = f"DG-{random.Random(f'{zaad}-garantie-{n}').randint(100000, 999999)}"
		if frappe.db.exists("Bankgarantie", {"garantienummer": nummer}):
			continue
		if richting == AFGEGEVEN:
			partij_soort, partij = "Customer", p.customer
		else:
			onder = _onderaannemers(p.name)
			partij_soort, partij = "Supplier", onder[n % len(onder)].supplier if onder else None
		if not partij:
			continue
		if bedrag < 1:
			bedrag = round(flt(p.xyz_aanneemsom) * bedrag, -2)
		einddatum = add_days(vandaag, einde) if einde is not None else (frappe.db.get_value("Project", p.name, "xyz_inhouding_vrijval") if looptijd == ONDERHOUD else None)
		frappe.get_doc(
			{
				"doctype": "Bankgarantie",
				"bedrijf": bedrijf,
				"soort": soort,
				"richting": richting,
				"status": status,
				"partij_soort": partij_soort,
				"partij": partij,
				"project": p.name,
				"bank": bank if soort == "Bankgarantie" else None,
				"garantienummer": nummer,
				"bedrag": bedrag,
				"ingangsdatum": add_days(vandaag, ingang),
				"looptijd": looptijd,
				"einddatum": einddatum,
				"provisie": provisie,
				"opmerking": f"{opmerking} ({demo.MERK})",
			}
		).insert(ignore_permissions=True)
		gemaakt += 1
	return gemaakt


def _vragen(werken: dict) -> int:
	vandaag, gemaakt = getdate(today()), 0
	for werk, onderwerp, vraag, discipline, aan, verwijzing, status, gesteld, nodig, beantwoord, antwoord, kosten, planning, toelichting in VRAGEN:
		p = werken.get(werk)
		if not p or frappe.db.exists("Projectvraag", {"project": p.name, "onderwerp": onderwerp}):
			continue
		naam, contact = BUREAUS[aan]
		gesteld_op = add_days(vandaag, -gesteld) if gesteld is not None else None
		doc = frappe.new_doc("Projectvraag")
		doc.update(
			{
				"project": p.name,
				"onderwerp": onderwerp,
				"vraag": vraag,
				"discipline": discipline,
				"verwijzing": verwijzing,
				"status": status,
				"aan_soort": "Customer" if aan == "opdrachtgever" and p.customer else None,
				"aan": p.customer if aan == "opdrachtgever" else None,
				"aan_naam": naam,
				"contact": contact,
				"gesteld_op": gesteld_op,
				"antwoord_voor": add_days(gesteld_op, nodig) if gesteld_op and nodig is not None else (add_days(vandaag, 10) if status == "Concept" else None),
				"antwoord": antwoord or None,
				"beantwoord_door": contact if antwoord else None,
				"beantwoord_op": add_days(gesteld_op, beantwoord) if gesteld_op and beantwoord is not None and antwoord else None,
				"gevolg_kosten": kosten,
				"gevolg_planning": planning,
				"gevolgen_toelichting": toelichting or None,
			}
		)
		doc.insert(ignore_permissions=True)
		gemaakt += 1
	return gemaakt


def maak(zaad: int = 2026) -> dict:
	"""Inhoudingen, garanties en projectvragen bij de aannemer van het demonstratiebedrijf. Herhaalbaar."""
	frappe.only_for("System Manager")
	bedrijf = next((b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "bouw" and frappe.db.exists("Company", b["naam"])), None)
	if not bedrijf:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	inhoudingen.na_migratie()
	werken = _werken(bedrijf)
	if not werken:
		frappe.throw(f"{bedrijf} heeft nog geen projecten: draai eerst openaec_bouw.demo.maak")
	uit = {"inhoudingen": _inhoudingen(werken)}
	uit["garanties"] = _garanties(int(zaad), bedrijf, werken)
	uit["projectvragen"] = _vragen(werken)
	frappe.db.commit()
	return uit
