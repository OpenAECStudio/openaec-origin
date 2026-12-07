"""Het demonstratiebedrijf, deel vergaderingen: verslagen met deelnemers en actiepunten bij de lopende werken.

    bench --site <site> execute openaec_bouw.demo_vergaderingen.maak

Laat zien wat vergaderverslagen doen, rond vandaag:

- **de aannemer** houdt per lopend werk een reeks bouwvergaderingen (eens per drie weken). Elk verslag heeft interne
  en externe deelnemers (opdrachtgever, architect, constructeur, installateur, kwaliteitsborger) en actiepunten; wat
  open blijft, schuift door naar het volgende verslag. De oudere verslagen zijn vastgesteld, het laatste is een
  concept. Het laatste verslag van het eerste werk is gemaakt uit de transcriptie van de vergadering (videobellen);
- **het adviesbureau** heeft per opdracht een ontwerpoverleg met de opdrachtgever;
- **elk bedrijf** heeft een intern werkoverleg met alleen interne actiepunten.

Actiepunten worden taken in het project; een deel daarvan is al afgerond. Alles is verzonnen: de bureaus en de
mensen bestaan niet. Opnieuw draaien maakt niets dubbel.
"""

import random

import frappe
from frappe.utils import add_days, getdate, today

from openaec_bouw import demo, vergaderingen

EXTERN = [
	("Architectenbureau Lijn & Licht", "Architect"),
	("Constructiebureau Stevig BV", "Constructeur"),
	("Installatietechniek Noord BV", "Installateur"),
	("Borgingsbureau Kwaliteit Noord BV", "Kwaliteitsborger"),
]
AGENDA = ["Opening en mededelingen", "Verslag vorige vergadering", "Planning en voortgang", "Kwaliteit en veiligheid (Wkb)", "Meer- en minderwerk", "Rondvraag"]
# Actiepunten van de bouwvergadering: (tekst, wie: "intern" of de rol van een externe partij, dagen vanaf de vergadering)
BOUW = [
	("Werktekeningen kozijnen ter goedkeuring sturen", "Architect", 10),
	("Wapeningstekening begane-grondvloer aanpassen na sonderingen", "Constructeur", 7),
	("Sparingen leidingwerk intekenen op de vloerplaten", "Installateur", 14),
	("Borgingsplan bijwerken met de controlemomenten van de gevel", "Kwaliteitsborger", 21),
	("Bemonstering gevelsteen bij de opdrachtgever aanvragen", "intern", 7),
	("Planning ruwbouw bijwerken na de vertraging van de heipalen", "intern", 5),
	("Meerwerkopgave extra buitenkraan opstellen", "intern", 10),
	("Keuze sanitair van de kopers verzamelen", "Opdrachtgever", 21),
	("V&G-plan uitvoering aanvullen met het hijsplan", "intern", 7),
	("Opleverpunten casco vastleggen met foto's", "intern", 14),
	("Kleurstaal voegwerk akkoord geven", "Opdrachtgever", 10),
	("Bouwmelding: verklaring kwaliteitsborger aanleveren", "Kwaliteitsborger", 14),
]
ONTWERP = [
	("Schetsontwerp aanpassen op de nieuwe bouwenvelop", "intern", 14),
	("Programma van eisen definitief maken", "Opdrachtgever", 10),
	("Vooroverleg met de gemeente plannen", "intern", 21),
	("Kostenraming bij het voorlopig ontwerp opstellen", "intern", 28),
]
WERKOVERLEG = [
	("Rooster vakantieperiode rondmaken", 14),
	("Gereedschapskeuring inplannen", 21),
	("Toolbox valgevaar organiseren", 10),
	("Ziekteverzuim: re-integratiegesprek plannen", 7),
]
TRANSCRIPTIE = """[00:00] Voorzitter: Goedemorgen allemaal, welkom bij de bouwvergadering. We beginnen met de mededelingen.
[00:42] Opdrachtgever: Vanuit ons nog de vraag over de gevelsteen; de kopers willen het monster zien.
[01:10] Uitvoerder: Dat regelen we, we vragen de bemonstering aan en zetten het op de bouwplaats.
[03:25] Constructeur: De sonderingen wijken af bij as C; we passen de wapeningstekening van de begane-grondvloer aan.
[05:02] Kwaliteitsborger: Voor de bouwmelding heb ik nog jullie borgingsplan nodig met de controlemomenten.
[07:48] Voorzitter: Dan de rondvraag. Niets meer? Dan sluiten we af; volgende vergadering over drie weken."""


def _medewerkers(bedrijf: str) -> list[frappe._dict]:
	return frappe.get_all(
		"Employee", filters={"company": bedrijf, "status": "Active"}, fields=["name", "employee_name", "designation"], order_by="name", limit=6
	)


def _projecten(bedrijf: str, aantal: int) -> list[frappe._dict]:
	return frappe.get_all(
		"Project", filters={"company": bedrijf, "status": "Open"}, fields=["name", "project_name", "customer"], order_by="expected_start_date desc, name", limit=aantal
	)


def _notulen(titel: str, punten: list) -> str:
	regels = [f"<h3>{titel}</h3>"]
	for i, kop in enumerate(AGENDA, start=1):
		regels.append(f"<p><strong>{i}. {kop}</strong><br>")
		mee = [p for p in punten if p["nummer"].startswith(f"{i}.")]
		regels.append(" ".join(f"Afgesproken: {p['omschrijving'].lower()}." for p in mee) or "Geen bijzonderheden.")
		regels.append("</p>")
	return "\n".join(regels) + f"\n<p><em>{demo.MERK}</em></p>"


def _verslag(rng, bedrijf, project, soort, titel, datum, mensen, extern, punten, status, transcriptie=None) -> str | None:
	if frappe.db.exists("Vergaderverslag", {"title": titel}):
		return None
	intern = mensen[:3]
	doc = frappe.new_doc("Vergaderverslag")
	doc.update(
		{
			"title": titel,
			"soort": soort,
			"status": status,
			"meeting_date": datum,
			"begin": "09:00:00",
			"einde": "10:30:00",
			"locatie": "Bouwkeet" if soort == "Bouwvergadering" else "Kantoor",
			"vergaderlink": f"https://meet.jit.si/demo-{frappe.scrub(titel)[:40]}",
			"project": project.name if project else None,
			"bedrijf": bedrijf,
			"voorzitter": intern[0].name if intern else None,
			"notulist": intern[1].name if len(intern) > 1 else None,
		}
	)
	for m in intern:
		doc.append("deelnemers", {"naam": m.employee_name, "soort": "Intern", "medewerker": m.name, "rol": m.designation, "organisatie": bedrijf})
	for org, rol in extern:
		naam = f"{rng.choice(demo.VOORNAMEN_M + demo.VOORNAMEN_V)} {rng.choice(demo.ACHTERNAMEN)}"
		doc.append("deelnemers", {"naam": naam, "soort": "Extern", "organisatie": org, "rol": rol, "aanwezig": rng.choice(["Aanwezig"] * 5 + ["Afgemeld"])})
	partij = {rol: org for org, rol in extern}
	for p in punten:
		rij = dict(p)
		if rij.pop("wie") == "intern":
			rij.update(soort="Intern", medewerker=rng.choice(intern).name)
		else:
			rij.update(soort="Extern", partij=partij.get(p["wie"], p["wie"]))
		doc.append("actiepunten", rij)
	doc.notes = _notulen(titel, punten)
	if transcriptie:
		doc.update({"bron": "Transcriptie", "transcriptie": transcriptie})
	doc.insert()
	vergaderingen.neem_open_punten_over(doc.name)
	vergaderingen.maak_taken(doc.name)
	return doc.name


def _punten(rng, lijst, datum, aantal, al: set | None = None) -> list[dict]:
	"""Nieuwe punten, zonder een punt dat in een eerder verslag van hetzelfde werk al aan de orde was."""
	vrij = [p for p in lijst if p[0] not in (al or set())]
	gekozen = rng.sample(vrij, min(aantal, len(vrij)))
	if al is not None:
		al.update(p[0] for p in gekozen)
	return [
		{"nummer": f"{rng.choice((3, 4, 5))}.{i}", "omschrijving": tekst, "wie": wie, "uiterlijk": add_days(datum, dagen), "status": "Open"}
		for i, (tekst, wie, dagen) in enumerate(gekozen, start=1)
	]


def _rond_af(rng, verslag: str, deel: float) -> None:
	"""Een deel van de taken uit een ouder verslag is klaar; de actiepunten volgen via de taak. Het eerste punt blijft
	open, zodat het volgende verslag altijd iets overneemt."""
	for i, a in enumerate(frappe.get_doc("Vergaderverslag", verslag).actiepunten):
		if i and a.taak and rng.random() < deel:
			taak = frappe.get_doc("Task", a.taak)
			taak.status = "Completed"
			taak.save()


def maak(zaad: int = 2026) -> dict:
	"""Maakt de vergaderverslagen van de aannemer, het adviesbureau en het interne overleg."""
	frappe.only_for("System Manager")
	bedrijven = {b["sleutel"]: b["naam"] for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])}
	if not bedrijven:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	rng, vandaag, gemaakt = random.Random(zaad), getdate(today()), []
	if "bouw" in bedrijven:
		bedrijf = bedrijven["bouw"]
		mensen = _medewerkers(bedrijf)
		for w, project in enumerate(_projecten(bedrijf, 3)):
			extern = [(project.customer or "Opdrachtgever", "Opdrachtgever"), *EXTERN]
			al = set()
			for nr, terug in enumerate((42, 21, 0), start=1):
				datum = add_days(vandaag, -terug - w)
				laatste = terug == 0
				naam = _verslag(
					rng, bedrijf, project, "Bouwvergadering", f"Bouwvergadering {nr} — {project.project_name}", datum, mensen, extern,
					_punten(rng, BOUW, datum, 4, al), "Concept" if laatste else "Vastgesteld",
					TRANSCRIPTIE if laatste and w == 0 else None,
				)
				if naam:
					gemaakt.append(naam)
					if not laatste:
						_rond_af(rng, naam, 0.6)
	if "advies" in bedrijven:
		bedrijf = bedrijven["advies"]
		mensen = _medewerkers(bedrijf)
		for project in _projecten(bedrijf, 2):
			datum = add_days(vandaag, -rng.randint(3, 12))
			punten = [{"nummer": f"2.{i}", "omschrijving": t, "wie": w, "uiterlijk": add_days(datum, d), "status": "Open"} for i, (t, w, d) in enumerate(ONTWERP, start=1)]
			naam = _verslag(rng, bedrijf, project, "Ontwerpoverleg", f"Ontwerpoverleg — {project.project_name}", datum, mensen,
				[(project.customer or "Opdrachtgever", "Opdrachtgever")], punten, "Concept")
			if naam:
				gemaakt.append(naam)
	for sleutel, bedrijf in bedrijven.items():
		mensen = _medewerkers(bedrijf)
		if sleutel == "holding" or len(mensen) < 2:
			continue
		datum = add_days(vandaag, -rng.randint(1, 9))
		punten = [{"nummer": f"3.{i}", "omschrijving": t, "wie": "intern", "uiterlijk": add_days(datum, d), "status": "Open"} for i, (t, d) in enumerate(rng.sample(WERKOVERLEG, 2), start=1)]
		naam = _verslag(rng, bedrijf, None, "Werkoverleg", f"Werkoverleg — {bedrijf}", datum, mensen, [], punten, "Concept")
		if naam:
			gemaakt.append(naam)
	frappe.db.commit()
	return {
		"verslagen": len(gemaakt),
		"actiepunten": frappe.db.count("Vergaderactiepunt", {"parent": ("in", gemaakt)}) if gemaakt else 0,
		"taken": frappe.db.count("Vergaderactiepunt", {"parent": ("in", gemaakt), "taak": ("is", "set")}) if gemaakt else 0,
	}
