"""Het demonstratiebedrijf, deel functiehuis: functieprofielen bij de functies van de groep, salarisschalen per cao
met treden, en de contracten van de medewerkers die hun loon uit schaal en trede halen.

De bedragen zijn **voorbeeldbedragen**, geen loontabel uit een cao: elke schaal zegt dat in een opmerking. Wie het
functiehuis echt gebruikt, neemt de tabel over uit de cao-tekst.

    bench --site <site> execute openaec_bouw.demo_functiehuis.maak
"""

import random

import frappe
from frappe.utils import date_diff, today

from openaec_bouw import cao_gegevens, demo

BOUW, TECHNIEK, HOUT, ARCHITECT = "Bouw & Infra", "Technisch Installatiebedrijf", "Houthandel", "Architectenbureaus"

# Schaal: cao, functiegroep, maandloon bij voltijd op trede 0, aantal treden. Elke trede ongeveer 3% meer.
SCHALEN = {
	"BI Bouwplaats C": (BOUW, "C", 2860, 6),
	"BI Bouwplaats D": (BOUW, "D", 3120, 6),
	"BI UTA D": (BOUW, "D", 3150, 8),
	"BI UTA E": (BOUW, "E", 3520, 8),
	"BI UTA F": (BOUW, "F", 3980, 8),
	"BI UTA G": (BOUW, "G", 4520, 8),
	"TI C": (TECHNIEK, "C", 2840, 7),
	"TI E": (TECHNIEK, "E", 3480, 7),
	"HH B": (HOUT, "B", 2620, 5),
	"AR 7": (ARCHITECT, "7", 3650, 8),
	"AR 9": (ARCHITECT, "9", 4480, 8),
}

# Functie: schaal, werknemersgroep in de cao, taken, verantwoordelijkheden, kwalificaties.
FUNCTIES = {
	"Timmerman": ("BI Bouwplaats C", "Bouwplaats",
		"Bekistingen, kozijnen, wanden en dakconstructies maken en stellen volgens tekening en werkvoorbereiding. Materiaal controleren bij levering. Gereedschap en materieel op orde houden.",
		"De kwaliteit en maatvoering van het eigen werk. Veilig werken volgens het V&G-plan en de toolboxen.",
		"MBO 2 of 3 Timmerman, VCA Basis"),
	"Sondeermeester": ("BI Bouwplaats D", "Bouwplaats",
		"Sonderingen en boringen uitvoeren volgens het meetplan, de apparatuur kalibreren en onderhouden, de meetgegevens aanleveren.",
		"De juistheid van de metingen en het veilig werken op de locatie, ook langs de weg en het spoor.",
		"MBO 3 Geotechniek, VCA Basis, rijbewijs C"),
	"Administratie": ("BI UTA D", "UTA",
		"Facturen boeken, debiteuren en crediteuren bijhouden, de uren en de projectadministratie verwerken.",
		"Een kloppende administratie per maand en tijdige signalering van afwijkingen.",
		"MBO 4 Financiële administratie"),
	"Werkvoorbereider": ("BI UTA E", "UTA",
		"Tekeningen en bestek uitwerken tot werkvoorbereiding, inkoop van materiaal en onderaanneming voorbereiden, de planning en het keuringsplan opstellen.",
		"Een volledige en tijdige werkvoorbereiding, zodat de uitvoering zonder wachten kan beginnen.",
		"MBO 4 of HBO Bouwkunde"),
	"Calculator": ("BI UTA E", "UTA",
		"Begrotingen en offertes maken uit tekening en bestek, prijzen bij leveranciers en onderaannemers opvragen, nacalculatie.",
		"Kloppende en concurrerende offertes; de marge per werk bewaken samen met de projectleider.",
		"HBO Bouwkunde of MBO 4 met ervaring"),
	"Uitvoerder": ("BI UTA F", "UTA",
		"De bouwplaats leiden: mensen en onderaannemers inzetten, dagrapporten, keuringen en opleveringen, contact met de opdrachtgever op het werk.",
		"Kwaliteit, tijd, veiligheid en kosten van de uitvoering van zijn werken.",
		"MBO 4 Uitvoerder, VCA VOL"),
	"Projectleider": ("BI UTA G", "UTA",
		"Projecten van verkoop tot nazorg leiden: opdrachtgever, planning, budget, meerwerk en het team.",
		"Het resultaat van het project en de verhouding met de opdrachtgever.",
		"HBO Bouwkunde, VCA VOL"),
	"Monteur": ("TI C", "Werknemers",
		"Installaties aanleggen, in bedrijf stellen en onderhouden: werktuigbouwkundig en elektrotechnisch, op de bouw en bij de klant.",
		"Een veilige en goed werkende installatie, de werkbon volledig ingevuld.",
		"MBO 2 of 3 Monteur installatietechniek, VCA Basis, NEN 3140 VP"),
	"Magazijnmedewerker": ("HH B", "Werknemers",
		"Goederen ontvangen, opslaan en verzamelen, de voorraad tellen, orders klaarzetten voor afhalen en bezorgen.",
		"Een kloppende voorraad en orders die compleet en op tijd klaarstaan.",
		"Heftruckcertificaat"),
	"Chauffeur": ("HH B", "Werknemers",
		"Bezorgen bij de klant en op de bouwplaats, laden en lossen met de kraan, de vrachtbrief afhandelen.",
		"Veilig vervoer en een correcte aflevering.",
		"Rijbewijs CE, Code 95, kraancertificaat"),
	"Verkoper": ("HH B", "Werknemers",
		"Klanten adviseren aan de balie en aan de telefoon, offertes en orders maken, zaagwerk opnemen.",
		"Klanttevredenheid en de omzet van de eigen klanten.",
		"MBO 3 Handel"),
	"Modelleur": ("AR 7", "Werknemers",
		"Het BIM-model opbouwen en bijhouden, tekeningen uit het model maken, botsingen controleren.",
		"Een kloppend en tijdig model volgens het BIM-protocol.",
		"MBO 4 of HBO Bouwkunde, Revit of vergelijkbaar"),
	"Constructeur": ("AR 9", "Werknemers",
		"Constructieve berekeningen en tekeningen maken, funderingen en draagconstructies ontwerpen, de uitvoering toetsen.",
		"De constructieve veiligheid van het ontwerp.",
		"HBO of WO Civiele techniek"),
}


def _schalen() -> int:
	gemaakt = 0
	for naam, (cao, groep, basis, treden) in SCHALEN.items():
		if frappe.db.exists("Employee Grade", naam) or not frappe.db.exists("Cao", cao):
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Employee Grade", "__newname": naam, "xyz_cao": cao, "xyz_functiegroep": groep,
				"xyz_treden": [{"trede": t, "maandloon": round(basis * 1.03 ** t), "opmerking": "Voorbeeldbedrag" if t == 0 else None} for t in range(treden + 1)],
			}
		)
		doc.insert(ignore_permissions=True)
		doc.add_comment("Info", "Voorbeeldbedragen voor de demo, geen loontabel uit de cao. Neem de tabel over uit de cao-tekst.")
		gemaakt += 1
	return gemaakt


def _functies() -> int:
	bijgewerkt = 0
	for functie, (schaal, _groep, taken, verantwoordelijk, kwalificaties) in FUNCTIES.items():
		if not frappe.db.exists("Designation", functie) or not frappe.db.exists("Employee Grade", schaal):
			continue
		if frappe.db.get_value("Designation", functie, "xyz_salarisschaal"):
			continue
		cao, groep = SCHALEN[schaal][0], SCHALEN[schaal][1]
		frappe.db.set_value(
			"Designation", functie,
			{"xyz_cao": cao, "xyz_functiegroep": groep, "xyz_salarisschaal": schaal, "xyz_taken": taken, "xyz_verantwoordelijkheden": verantwoordelijk, "xyz_kwalificaties": kwalificaties},
		)
		bijgewerkt += 1
	return bijgewerkt


def _contracten(rng: random.Random) -> dict:
	"""De lopende contracten van de groep met een functie uit het functiehuis: cao, schaal en een trede naar de jaren in
	dienst, en het loon uit de schaal."""
	bedrijven = [b["naam"] for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])]
	tel = {"contracten": 0, "fout": 0}
	for c in frappe.get_all("Arbeidscontract", filters={"bedrijf": ("in", bedrijven or [""]), "status": "Lopend", "loon_volgt_schaal": 0}, fields=["name", "medewerker", "van"]):
		functie = frappe.db.get_value("Employee", c.medewerker, "designation")
		if functie not in FUNCTIES:
			continue
		schaal, groep = FUNCTIES[functie][0], FUNCTIES[functie][1]
		jaren = max(0, date_diff(today(), c.van) // 365)
		trede = min(jaren + rng.randint(0, 1), SCHALEN[schaal][3])
		doc = frappe.get_doc("Arbeidscontract", c.name)
		doc.update({"cao": SCHALEN[schaal][0], "werknemersgroep": groep, "functie": functie, "schaal": schaal, "trede": str(trede), "loon_volgt_schaal": 1})
		try:
			doc.save(ignore_permissions=True)
			tel["contracten"] += 1
		except frappe.ValidationError:
			frappe.clear_messages()
			tel["fout"] += 1
	return tel


def maak(zaad: int = 2026) -> dict:
	frappe.only_for("System Manager")
	if not frappe.db.exists("DocType", "Employee Grade"):
		frappe.throw("Frappe HR staat niet op deze omgeving.")
	cao_gegevens.laden()
	uit = {"schalen": _schalen(), "functies": _functies()}
	uit.update(_contracten(random.Random(f"{zaad}-functiehuis")))
	frappe.db.commit()
	return uit
