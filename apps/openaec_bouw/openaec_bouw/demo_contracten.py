"""Het demonstratiebedrijf, deel contracten: elke actieve medewerker zonder arbeidscontract krijgt er een, zodat hij
een rooster heeft en verlof opbouwt. De groep laat zo de verschillen zien die een HR-afdeling tegenkomt:

- **cao per bedrijf**: de aannemer en de sonderingen Bouw & Infra (bouwplaats of UTA), de installateur Technisch
  Installatiebedrijf, de houthandel Houthandel, het adviesbureau Architectenbureaus; de holding, het materieelbedrijf
  en de directie hebben geen cao en bouwen het wettelijke minimum op;
- **contractsoort**: wie korter dan twee jaar in dienst is, heeft bepaalde tijd; een leerling BBL; bij de houthandel
  een oproep- en een min-maxcontract, bij het materieelbedrijf een ingehuurde chauffeur; de rest onbepaalde tijd;
- **uren**: voltijd, 36 of 38 uur, vier dagen van acht uur of drie dagen;
- **functiehuis**: wie een functie uit het functiehuis heeft binnen de cao van zijn bedrijf, krijgt schaal en trede.

Wie al een contract heeft (ook een afgelopen), blijft zoals hij is. Opnieuw draaien maakt niets dubbel.

    bench --site <site> execute openaec_bouw.demo_contracten.maak
"""

import random

import frappe
from frappe.utils import add_years, date_diff, getdate, today

from openaec_bouw import cao_gegevens, demo, demo_functiehuis

BOUW, TECHNIEK, HOUT, ARCHITECT = demo_functiehuis.BOUW, demo_functiehuis.TECHNIEK, demo_functiehuis.HOUT, demo_functiehuis.ARCHITECT

# Bedrijf (sleutel) → cao; geen cao: het wettelijke minimum.
CAO = {"bouw": BOUW, "sonderingen": BOUW, "installatie": TECHNIEK, "hout": HOUT, "advies": ARCHITECT}
# In Bouw & Infra werken deze functies op de bouwplaats; de rest valt onder UTA.
BOUWPLAATS = {"Timmerman", "Metselaar", "Leerling-metselaar", "Sondeermeester"}
# De directie valt buiten de cao.
DIRECTIE = {"Directeur", "Financieel directeur"}
LEERLING = {"Leerling-metselaar"}
DAGEN = ("Maandag", "Dinsdag", "Woensdag", "Donderdag", "Vrijdag")


def _cao(sleutel: str, functie: str | None) -> tuple:
	cao = CAO.get(sleutel)
	if not cao or functie in DIRECTIE or not frappe.db.exists("Cao", cao):
		return None, None
	groepen = [r.groep for r in frappe.get_cached_doc("Cao", cao).werknemersgroepen]
	if cao == BOUW:
		return cao, "Bouwplaats" if functie in BOUWPLAATS else "UTA"
	return cao, groepen[0]


def _soort(rng: random.Random, sleutel: str, functie: str | None, begin, bijzonder: set) -> str:
	"""De contractsoort; de bijzondere soorten (oproep, min-max, inhuur) komen elk één keer per bedrijf voor."""
	if functie in LEERLING:
		return "BBL"
	for soort, bedrijf, functies in (
		("Oproepcontract", "hout", {"Verkoper", "Magazijnmedewerker"}),
		("Min-maxcontract", "hout", {"Magazijnmedewerker", "Chauffeur"}),
		("Inhuur", "materieel", {"Chauffeur", "Monteur"}),
	):
		if sleutel == bedrijf and functie in functies and soort not in bijzonder:
			bijzonder.add(soort)
			return soort
	if date_diff(today(), begin) < 2 * 365 and functie not in DIRECTIE:
		return "Bepaalde tijd"
	return "Onbepaalde tijd"


def _uren(rng: random.Random, functie: str | None) -> tuple[float, list[dict]]:
	"""Uren per week en het werkpatroon: de meesten voltijd, de administratie vaker deeltijd."""
	keuzes = (40, 32, 32, 24, 36) if functie == "Administratie" else (40, 40, 40, 40, 38, 36, 32)
	per_week = rng.choice(keuzes)
	dagen = DAGEN[: {32: 4, 24: 3}.get(per_week, 5)]
	return per_week, [{"weekdag": dag, "uren": round(per_week / len(dagen), 2)} for dag in dagen]


def contract_voor(rng: random.Random, sleutel: str, m: frappe._dict, bijzonder: set) -> frappe._dict:
	"""De velden van het contract van één medewerker, zonder op te slaan."""
	begin = getdate(m.date_of_joining or "2020-01-01")
	functie = m.designation
	soort = _soort(rng, sleutel, functie, begin, bijzonder)
	cao, groep = _cao(sleutel, functie)
	c = frappe._dict(doctype="Arbeidscontract", medewerker=m.name, soort=soort, van=begin, cao=cao, werknemersgroep=groep, functie=functie, opmerking=demo.MERK)
	if soort in ("Oproepcontract",):
		c.werkpatroon = []
	elif soort == "Min-maxcontract":
		c.update(min_uren=16, max_uren=32, uren_per_week=16, werkpatroon=[{"weekdag": dag, "uren": 8} for dag in DAGEN[:2]])
	else:
		c.uren_per_week, c.werkpatroon = _uren(rng, functie)
	if soort in ("Bepaalde tijd", "BBL"):
		# Een of twee jaar; is dat al voorbij, dan het lopende jaar van de keten (de vorige jaren zijn verlengd).
		jaren = rng.choice((1, 2))
		while getdate(add_years(begin, jaren)) <= getdate(today()):
			begin = getdate(add_years(begin, jaren))
		c.van, c.tot = begin, add_years(begin, jaren)
	gegevens = demo_functiehuis.FUNCTIES.get(functie)
	if cao and gegevens and demo_functiehuis.SCHALEN[gegevens[0]][0] == cao and frappe.db.exists("Employee Grade", gegevens[0]):
		schaal = gegevens[0]
		trede = min(max(0, date_diff(today(), m.date_of_joining or today()) // 365), demo_functiehuis.SCHALEN[schaal][3])
		c.update(werknemersgroep=gegevens[1], schaal=schaal, trede=str(trede), loon_volgt_schaal=1)
	return c


def aanvullen(zaad: int = 2026) -> dict:
	"""Een contract voor elke actieve medewerker van de groep die er nog geen heeft. Telt per soort en per cao."""
	cao_gegevens.laden()
	uit = {"contracten": 0, "fout": 0, "soorten": {}, "caos": {}}
	for b in demo.BEDRIJVEN:
		if not frappe.db.exists("Company", b["naam"]):
			continue
		bijzonder = set(frappe.get_all("Arbeidscontract", filters={"bedrijf": b["naam"], "soort": ("in", ("Oproepcontract", "Min-maxcontract", "Inhuur"))}, pluck="soort"))
		met = set(frappe.get_all("Arbeidscontract", filters={"bedrijf": b["naam"]}, pluck="medewerker"))
		for m in frappe.get_all("Employee", filters={"company": b["naam"], "status": "Active"}, fields=["name", "designation", "date_of_joining"], order_by="name"):
			if m.name in met or frappe.db.exists("Arbeidscontract", {"medewerker": m.name}):
				continue
			c = contract_voor(random.Random(f"{zaad}-contract-{m.name}"), b["sleutel"], m, bijzonder)
			frappe.db.savepoint("contract")
			try:
				frappe.get_doc(c).insert(ignore_permissions=True)
			except frappe.ValidationError:
				frappe.db.rollback(save_point="contract")
				frappe.clear_messages()
				uit["fout"] += 1
				continue
			uit["contracten"] += 1
			uit["soorten"][c.soort] = uit["soorten"].get(c.soort, 0) + 1
			sleutel = c.cao or "geen cao"
			uit["caos"][sleutel] = uit["caos"].get(sleutel, 0) + 1
	frappe.clear_messages()
	return uit


def maak(zaad: int = 2026) -> dict:
	frappe.only_for("System Manager")
	uit = aanvullen(zaad)
	frappe.db.commit()
	return uit
