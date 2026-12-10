"""Het demonstratiebedrijf, deel kwaliteit en veiligheid: certificaten, werkplekinspecties en incidenten.

Wat dit laat zien:

- **certificaten** bij de mensen op de bouwplaats, in de werkplaats en op de wagen: de meeste geldig, een paar die
  binnenkort verlopen en een paar die verlopen zijn;
- **werkplekinspecties** op de laatste projecten van de aannemer en de installateur, met punten die niet in orde waren;
- **incidenten**: een ongeval met verzuim, bijna-ongevallen en gevaarlijke situaties, in verschillende standen.

Alles is verzonnen, net als de bedrijven. De holding en het adviesbureau doen niet mee: die staan niet op de
bouwplaats.

    bench --site <site> execute openaec_bouw.demo_veiligheid.maak
"""

import random

import frappe
from frappe.utils import add_days, add_years, today

from openaec_bouw import demo, profiel, veiligheid

# Per bedrijf: welk certificaat welk deel van de mensen heeft.
CERTIFICATEN = {
	"bouw": {"VCA Basis": 0.8, "VCA VOL": 0.15, "BHV": 0.15, "Hoogwerker": 0.2, "Steigerbouw": 0.1, "Hijsen en aanslaan": 0.15},
	"installatie": {"VCA Basis": 0.8, "VCA VOL": 0.1, "BHV": 0.1, "NEN 3140 VP": 0.5, "Hoogwerker": 0.25},
	"sonderingen": {"VCA Basis": 0.9, "BHV": 0.2, "Code 95": 0.3},
	"hout": {"BHV": 0.2, "Heftruck": 0.5, "EHBO": 0.1},
	"materieel": {"VCA Basis": 0.6, "BHV": 0.2, "Heftruck": 0.4, "Verreiker": 0.3, "Code 95": 0.3},
}
INSPECTIES = {"bouw": 8, "installatie": 5}
BEVINDINGEN = {
	"Orde en netheid": "Looproute langs de gevel ligt vol met afkortsels.",
	"Persoonlijke beschermingsmiddelen": "Twee man zonder helm bij het lossen.",
	"Steigers, ladders en trappen": "Steigerkaart ontbreekt bij de opgang aan de oostzijde.",
	"Valgevaar: randen, sparingen en vloeropeningen": "Sparing op de eerste verdieping niet afgedekt.",
	"Elektra en verlichting": "Bouwkast staat open, kabel over de looproute.",
	"Gevaarlijke stoffen": "Jerrycans zonder lekbak naast de keet.",
	"Afzetting, toegang en verkeer": "Bouwhek aan de straatzijde stond open na werktijd.",
}
INCIDENTEN = [
	("bouw", "Ongeval met verzuim", "Midden", "Gestruikeld over wapening, enkel verstuikt", -64, "Afgehandeld", 4, "Looproutes dagelijks vrijmaken"),
	("bouw", "Bijna-ongeval", "Hoog", "Steigerdeel losgeschoten bij het hijsen", -31, "In onderzoek", 0, "Hijsbanden keuren en vervangen"),
	("bouw", "Gevaarlijke situatie", "Midden", "Sparing zonder afdekking op de verdieping", -12, "Gemeld", 0, "Sparingen afdekken en markeren"),
	("installatie", "Bijna-ongeval", "Midden", "Spanning op een groep die uit hoorde te staan", -47, "Afgehandeld", 0, "Altijd meten voor je begint; werkinstructie herhalen"),
	("installatie", "Schade", "Laag", "Waterleiding aangeboord bij het monteren", -20, "Afgehandeld", 0, "Leidingzoeker gebruiken voor het boren"),
	("sonderingen", "Gevaarlijke situatie", "Midden", "Sondeerwagen weggezakt in de berm", -8, "In onderzoek", 0, "Draagkracht van de opstelplaats vooraf bepalen"),
	("hout", "Ongeval zonder verzuim", "Laag", "Snijwond aan de hand bij de afkortzaag", -39, "Afgehandeld", 0, "Beschermkap herstellen en instructie geven"),
	("materieel", "Milieu", "Laag", "Hydrauliekolie gelekt op het terrein", -15, "Gemeld", 0, "Absorptiekorrels en lekbak bij de werkplaats"),
]


def _certificaten(rng: random.Random, sleutel: str, bedrijf: str) -> int:
	gemaakt = 0
	for medewerker in frappe.get_all("Employee", filters={"company": bedrijf, "status": "Active"}, pluck="name", order_by="name"):
		for soort, aandeel in CERTIFICATEN[sleutel].items():
			if rng.random() > aandeel or frappe.db.exists("Certificaat", {"medewerker": medewerker, "soort": soort}):
				continue
			jaren = frappe.db.get_value("Certificaatsoort", soort, "geldig_jaren") or 5
			# De meeste lopen nog jaren; ongeveer één op de acht verloopt binnenkort en één op de vijftien is verlopen.
			lot = rng.random()
			over = rng.randint(-200, -5) if lot < 0.07 else rng.randint(3, 55) if lot < 0.2 else rng.randint(90, jaren * 365 - 30)
			geldig_tot = add_days(today(), over)
			frappe.get_doc(
				{
					"doctype": "Certificaat",
					"medewerker": medewerker,
					"soort": soort,
					"nummer": f"{rng.randint(100000, 999999)}",
					"afgegeven_op": add_days(add_years(geldig_tot, -jaren), 1),
					"geldig_tot": geldig_tot,
					"opmerking": demo.MERK,
				}
			).insert(ignore_permissions=True)
			gemaakt += 1
	return gemaakt


def _inspecties(rng: random.Random, sleutel: str, bedrijf: str) -> int:
	# De lopende projecten eerst; zijn dat er te weinig, dan ook de laatste die klaar zijn.
	alle = frappe.get_all("Project", filters={"company": bedrijf, "status": ("!=", "Cancelled")}, fields=["name", "project_name", "status"], order_by="name desc")
	projecten = sorted(alle, key=lambda p: p.status != "Open")[: INSPECTIES[sleutel]]
	inspecteur = frappe.db.get_value("Employee", {"company": bedrijf, "status": "Active", "user_id": ("is", "set")}, "user_id") or "Administrator"
	gemaakt = 0
	for nummer, project in enumerate(projecten):
		datum = add_days(today(), -7 * (nummer + 1) - rng.randint(0, 4))
		if frappe.db.exists("Werkplekinspectie", {"project": project.name, "datum": datum}):
			continue
		mis = set(rng.sample(sorted(BEVINDINGEN), rng.choice([0, 1, 1, 2, 3])))
		frappe.get_doc(
			{
				"doctype": "Werkplekinspectie",
				"project": project.name,
				"bedrijf": bedrijf,
				"plek": project.project_name,
				"datum": datum,
				"inspecteur": inspecteur,
				"status": "Afgerond" if nummer else "Concept",
				"samenvatting": f"{demo.MERK}. " + ("Bouwplaats op orde." if not mis else f"{len(mis)} punten opgepakt met de uitvoerder."),
				"punten": [
					{
						"onderwerp": onderwerp,
						"oordeel": "Niet in orde" if onderwerp in mis else "N.v.t." if onderwerp == "Hijsen en materieel" and rng.random() < 0.4 else "In orde",
						"opmerking": BEVINDINGEN[onderwerp] if onderwerp in mis else "",
						"uiterlijk": add_days(datum, 7) if onderwerp in mis else None,
					}
					for onderwerp in veiligheid.PUNTEN
				],
			}
		).insert(ignore_permissions=True)
		gemaakt += 1
	return gemaakt


def _incidenten(bedrijven: dict) -> int:
	gemaakt = 0
	for sleutel, soort, ernst, titel, geleden, status, verzuim, maatregel in INCIDENTEN:
		bedrijf = bedrijven.get(sleutel)
		if not bedrijf or frappe.db.exists("Incident", {"bedrijf": bedrijf, "titel": titel}):
			continue
		project = frappe.db.get_value("Project", {"company": bedrijf, "status": "Open"}, "name")
		klaar = status == "Afgehandeld"
		frappe.get_doc(
			{
				"doctype": "Incident",
				"titel": titel,
				"soort": soort,
				"ernst": ernst,
				"status": status,
				"datum": f"{add_days(today(), geleden)} 10:30:00",
				"project": project,
				"bedrijf": bedrijf,
				"betrokkene": frappe.db.get_value("Employee", {"company": bedrijf, "status": "Active"}, "name") if "ngeval" in soort else None,
				"omschrijving": f"{titel}. {demo.MERK}.",
				"direct_gedaan": "Werk stilgelegd, plek afgezet en de uitvoerder gewaarschuwd.",
				"oorzaak": "Onderzocht met de ploeg; zie de maatregel." if status != "Gemeld" else "",
				"verzuim_dagen": verzuim,
				"maatregelen": [{"omschrijving": maatregel, "uiterlijk": add_days(today(), geleden + 14), "gereed": int(klaar)}],
			}
		).insert(ignore_permissions=True)
		gemaakt += 1
	return gemaakt


def maak(zaad: int = 2026) -> dict:
	"""Certificaten, inspecties en incidenten bij de bedrijven van de groep. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	bedrijven = {b["sleutel"]: b["naam"] for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])}
	if not bedrijven:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	if not veiligheid.aan():
		profiel.zet_module(veiligheid.MODULE, 1)
	rng, uit = random.Random(zaad), {"certificaten": 0, "inspecties": 0}
	for sleutel in CERTIFICATEN:
		if sleutel in bedrijven:
			uit["certificaten"] += _certificaten(rng, sleutel, bedrijven[sleutel])
	for sleutel in INSPECTIES:
		if sleutel in bedrijven:
			uit["inspecties"] += _inspecties(rng, sleutel, bedrijven[sleutel])
	uit["incidenten"] = _incidenten(bedrijven)
	frappe.db.commit()
	return uit
