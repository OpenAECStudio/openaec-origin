"""Het demonstratiebedrijf, deel vergunningen: de vergunningen en meldingen bij de lopende werken.

    bench --site <site> execute openaec_bouw.demo_vergunningen.maak

Laat zien wat de module doet, met de termijnen rond vandaag:

- **de aannemer** heeft bij zijn lopende werken elk een paar vergunningen in een andere stand: een verleende
  omgevingsvergunning met voorwaarden (die taken worden in het project), een bouwmelding van de Wkb met een
  kwaliteitsborger, een kapvergunning die binnenkort beslist moet zijn, een uitrit waar een aanvulling op is
  gevraagd, een watervergunning voor de bemaling waarvan de beslistermijn net verstreken is, en een ontheffing in
  voorbereiding;
- **het adviesbureau** vraagt voor een opdrachtgever een buitenplanse omgevingsplanactiviteit aan (uitgebreide
  procedure, 26 weken).

Alles is verzonnen: gemeenten bestaan, zaaknummers en bedragen niet. Opnieuw draaien maakt niets dubbel; de datums
schuiven niet mee, zodat wat er staat zo blijft.
"""

import random

import frappe
from frappe.utils import add_days, getdate, today

from openaec_bouw import demo, profiel, vergunningen

BORGER = "Borgingsbureau Kwaliteit Noord BV"

# (soort, korte titel, status, dagen geleden ontvangen of None, extra velden, voorwaarden)
# Een voorwaarde: (tekst, dagen vanaf vandaag).
AANNEMER = [
	(
		"Omgevingsvergunning bouwactiviteit",
		"Bouwen",
		"Verleend onder voorwaarden",
		120,
		{"besluit": -64, "bekendgemaakt": -62, "onherroepelijk": -20, "leges": 18450},
		[
			("Constructieve berekening en tekeningen van de fundering indienen", 10),
			("Kleur- en materiaalmonsters van de gevel laten goedkeuren door de welstandscommissie", 24),
			("Aansluiting op het riool aanvragen bij de gemeente", 38),
		],
	),
	("Bouwmelding Wkb", "Bouwmelding", "Ingediend", 6, {"start_bouw": 40, "ingebruikname": 300, "leges": 0}, []),
	("Kapvergunning", "Kap twee eiken op het bouwterrein", "In behandeling", 50, {"leges": 412}, []),
	("Uitrit", "Bouwuitrit", "Aanvulling gevraagd", 40, {"opgeschort_dagen": 14, "leges": 186}, []),
	("Watervergunning", "Bemaling bouwput", "In behandeling", 60, {"leges": 0}, []),
	("Ontheffing", "Ontheffing werktijden betonstort", "In voorbereiding", None, {}, []),
]
# Welke regels van AANNEMER het tweede en derde werk krijgen.
DEEL = [range(len(AANNEMER)), (0, 1, 2), (0, 3, 5)]
ADVIES = [
	(
		"Omgevingsplanactiviteit buitenplans",
		"Functiewijziging kantoor naar wonen",
		"In behandeling",
		100,
		{"aanvrager": "Opdrachtgever", "leges": 9600},
		[("Ruimtelijke onderbouwing aanvullen met een geluidsonderzoek", 21)],
	),
]


def _borger() -> str:
	naam = frappe.db.get_value("Supplier", {"supplier_name": BORGER}, "name")
	if naam:
		return naam
	return frappe.get_doc({"doctype": "Supplier", "supplier_name": BORGER, "supplier_group": demo._groep("Supplier Group", "Diensten"), "country": "Netherlands"}).insert().name


def _projecten(bedrijf: str, aantal: int) -> list[frappe._dict]:
	return frappe.get_all(
		"Project",
		filters={"company": bedrijf, "status": "Open"},
		fields=["name", "project_name", "customer"],
		order_by="expected_start_date desc, name",
		limit=aantal,
	)


def _plaats(project: frappe._dict, rng: random.Random) -> str:
	return next((p for p in demo.PLAATSEN if p in (project.project_name or "")), rng.choice(demo.PLAATSEN))


def _maak(rng, project, soort, titel, status, ontvangen, extra, voorwaarden, borger) -> bool:
	titel = f"{titel} — {project.project_name}"
	if frappe.db.exists("Vergunning", {"titel": titel}):
		return False
	vandaag = getdate(today())
	plaats = _plaats(project, rng)
	gezag = frappe.db.get_value("Vergunningsoort", soort, "bevoegd_gezag") or "Gemeente"
	doc = frappe.new_doc("Vergunning")
	doc.update(
		{
			"titel": titel,
			"soort": soort,
			"status": status,
			"project": project.name,
			"opdrachtgever": project.customer,
			"bevoegd_gezag": {"Waterschap": "Waterschap Drents Overijsselse Delta", "Omgevingsdienst": "Omgevingsdienst IJsselland"}.get(gezag, f"Gemeente {plaats}"),
			"adres": f"{rng.choice(demo.STRATEN)} {rng.randint(1, 120)}, {plaats}",
			"notities": demo.MERK,
		}
	)
	if ontvangen is not None:
		doc.ingediend = add_days(vandaag, -ontvangen - 2)
		doc.ontvangen = add_days(vandaag, -ontvangen)
		doc.zaaknummer_olo = f"OLO{rng.randint(4000000, 9999999)}"
		doc.zaaknummer_gezag = f"Z/{vandaag.year % 100}/{rng.randint(100000, 999999)}"
	for veld, waarde in extra.items():
		doc.set(veld, add_days(vandaag, waarde) if veld in ("besluit", "bekendgemaakt", "onherroepelijk", "start_bouw", "ingebruikname") else waarde)
	if frappe.db.get_value("Vergunningsoort", soort, "wkb"):
		doc.kwaliteitsborger = borger
	for tekst, dagen in voorwaarden:
		doc.append("voorwaarden", {"omschrijving": tekst, "uiterlijk": add_days(vandaag, dagen)})
	doc.insert()
	if voorwaarden:
		vergunningen.maak_taken(doc.name)
	return True


def maak(zaad: int = 2026) -> dict:
	"""Zet de module aan en maakt de vergunningen van de aannemer en het adviesbureau."""
	frappe.only_for("System Manager")
	bedrijven = {b["sleutel"]: b["naam"] for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])}
	if not bedrijven:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	if not vergunningen.aan():
		profiel.zet_module(vergunningen.MODULE, 1)
	rng, borger, gemaakt = random.Random(zaad), _borger(), 0
	for sleutel, lijst, aantal in (("bouw", AANNEMER, 3), ("advies", ADVIES, 2)):
		if sleutel not in bedrijven:
			continue
		for i, project in enumerate(_projecten(bedrijven[sleutel], aantal)):
			# Het eerste werk heeft alles; de volgende een deel, zodat niet elk project dezelfde vergunningen heeft.
			keus = DEEL[i] if sleutel == "bouw" and i < len(DEEL) else range(len(lijst))
			for j in keus:
				gemaakt += _maak(rng, project, *lijst[j], borger)
	frappe.db.commit()
	return {"vergunningen": gemaakt, "in_de_agenda": frappe.db.count("Event", {"reference_doctype": "Vergunning"})}
