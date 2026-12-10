"""Het demonstratiebedrijf, deel uren en weekstaat.

Wat dit laat zien:

- **weekstaten** van de laatste weken bij de aannemer, de houtbouwer en het adviesbureau: per medewerker een week met
  de uren op de lopende projecten en een regel zonder project (overleg, intern);
- de oudere weken **goedgekeurd**, met een urenstaat waar de projecten mee rekenen; de laatste week deels nog
  **ingediend**, een paar **concepten** en één **afgekeurd** met een reden;
- bij het adviesbureau gaan de projecturen **naar de klant**: daar staat per project wat er door te belasten is;
- een **arbeidscontract** met een rooster voor wie er nog geen heeft, zodat het verschil met het rooster iets zegt;
- **ritten en onkosten** in die weken: ze staan op de weekstaat en zijn mee goedgekeurd;
- het **klaarzetten**: de aannemer zet elke week voor iedereen een weekstaat klaar, de houtbouwer alleen voor wie is
  ingepland; de weken van deze week staan er al.

Alles is verzonnen, net als de bedrijven.

    bench --site <site> execute openaec_bouw.demo_uren.maak
"""

import random

import frappe
from frappe.utils import add_days, getdate, today

from openaec_bouw import demo, uren

# sleutel van het bedrijf → (aantal medewerkers, activiteiten op een project, gaat naar de klant)
BEDRIJVEN = {
	"bouw": (10, ("Uitvoering", "Toezicht", "Werkvoorbereiding"), False),
	"hout": (5, ("Uitvoering", "Werkvoorbereiding"), False),
	"advies": (6, ("Berekeningen", "Tekenwerk en modelleren", "Projectleiding"), True),
}
ZONDER_PROJECT = ("Overleg", "Intern")
# activiteit → (kostprijs, tarief) per uur, waar de activiteit nog geen tarief heeft
TARIEVEN = {
	"Uitvoering": (44, 62),
	"Toezicht": (52, 78),
	"Werkvoorbereiding": (50, 74),
	"Berekeningen": (58, 105),
	"Tekenwerk en modelleren": (48, 88),
	"Projectleiding": (64, 115),
	"Overleg": (50, 0),
	"Intern": (50, 0),
}
WEKEN = 6
RITTEN = (("Zwolle", "Kampen", 17), ("Zwolle", "Deventer", 38), ("Zwolle", "Dalfsen", 16), ("Zwolle", "Hattem", 8), ("Zwolle", "Raalte", 22))
ONKOSTEN = (("Parkeren", "Parkeergarage bij de klant", 6.5), ("Materiaal", "Bevestigingsmateriaal bouwmarkt", 23.8), ("Reiskosten", "Treinkaartje overleg", 18.4), ("Overig", "Lunch met de opdrachtgever", 31.0))
# sleutel van het bedrijf → hoe de weekstaat klaargezet wordt
KLAARZETTEN = {"bouw": "Elke week", "hout": "Alleen als ingepland"}
REDEN = "Op donderdag stond je op de planning van een ander project; wil je de verdeling nakijken?"


def _tarieven() -> None:
	for activiteit, (kosten, tarief) in TARIEVEN.items():
		if not frappe.db.exists("Activity Type", activiteit):
			frappe.get_doc({"doctype": "Activity Type", "activity_type": activiteit, "costing_rate": kosten, "billing_rate": tarief}).insert(ignore_permissions=True)
		elif not frappe.db.get_value("Activity Type", activiteit, "costing_rate"):
			frappe.db.set_value("Activity Type", activiteit, {"costing_rate": kosten, "billing_rate": tarief})


def _contract(rng: random.Random, medewerker: frappe._dict) -> bool:
	if frappe.db.exists("Arbeidscontract", {"medewerker": medewerker.name}):
		return False
	per_week = rng.choice((40, 40, 40, 36, 32))
	dagen = ("Maandag", "Dinsdag", "Woensdag", "Donderdag", "Vrijdag")[: 4 if per_week == 32 else 5]
	frappe.get_doc(
		{
			"doctype": "Arbeidscontract",
			"medewerker": medewerker.name,
			"soort": "Onbepaalde tijd",
			"van": medewerker.date_of_joining or "2020-01-01",
			"uren_per_week": per_week,
			"werkpatroon": [{"weekdag": dag, "uren": per_week / len(dagen)} for dag in dagen],
			"opmerking": demo.MERK,
		}
	).insert(ignore_permissions=True)
	return True


def _regels(rng: random.Random, projecten: list[str], activiteiten: tuple, naar_klant: bool, vrijdag_vrij: bool) -> list[dict]:
	"""Een week: twee of drie regels op projecten en een paar uur zonder project."""
	dagen = uren.DAGEN[:4] if vrijdag_vrij else uren.DAGEN[:5]
	over = {dag: 8.0 for dag in dagen}
	regels = []
	intern = {"activiteit": rng.choice(ZONDER_PROJECT), "omschrijving": "Werkoverleg"}
	dag = rng.choice(dagen)
	intern[dag] = rng.choice((1, 1.5, 2))
	over[dag] -= intern[dag]
	gekozen = rng.sample(projecten, min(len(projecten), rng.randint(1, 2)))
	for nummer, project in enumerate(gekozen):
		regel = {"project": project, "activiteit": rng.choice(activiteiten), "doorbelasten": int(naar_klant)}
		for dag in dagen:
			laatste = nummer == len(gekozen) - 1
			deel = over[dag] if laatste else rng.choice((0, 2, 4, over[dag]))
			deel = min(deel, over[dag])
			if deel:
				regel[dag] = deel
				over[dag] -= deel
		if any(regel.get(dag) for dag in dagen):
			regels.append(regel)
	# Af en toe een uur langer door, of een zaterdagochtend.
	if regels and rng.random() < 0.25:
		regels[0]["do"] = regels[0].get("do", 0) + 1
	if regels and not naar_klant and rng.random() < 0.12:
		regels[0]["za"] = 4
	return [*regels, intern]


def _vergoedingen(rng: random.Random, medewerker: str, week, projecten: list[str], uit: dict) -> None:
	"""Een paar ritten met de eigen auto en af en toe een bonnetje; ze staan er voordat de week wordt ingediend."""
	if rng.random() < 0.45:
		for dag in rng.sample(range(5), rng.randint(1, 3)):
			van, naar, km = rng.choice(RITTEN)
			frappe.get_doc(
				{"doctype": "Kilometerregistratie", "employee": medewerker, "datum": add_days(week, dag), "van": van, "naar": naar, "kilometers": km, "retour": 1, "project": rng.choice(projecten), "omschrijving": demo.MERK}
			).insert(ignore_permissions=True)
			uit["ritten"] += 1
	if rng.random() < 0.2:
		soort, tekst, bedrag = rng.choice(ONKOSTEN)
		if frappe.db.exists("Onkostensoort", soort):
			frappe.get_doc(
				{"doctype": "Onkosten", "employee": medewerker, "datum": add_days(week, rng.randint(0, 4)), "soort": soort, "bedrag": bedrag, "btw_bedrag": round(bedrag * 21 / 121, 2), "omschrijving": f"{tekst}. {demo.MERK}", "project": rng.choice(projecten)}
			).insert(ignore_permissions=True)
			uit["onkosten"] += 1


def _klaarzetten(bedrijven: dict) -> dict:
	"""De instelling per bedrijf, en de weken van deze week alvast klaar."""
	uit = {"gemaakt": 0, "niet_ingepland": 0}
	for sleutel, keuze in KLAARZETTEN.items():
		bedrijf = bedrijven.get(sleutel)
		if not bedrijf or not frappe.db.exists("Bedrijfsinstellingen", bedrijf):
			continue
		frappe.db.set_value("Bedrijfsinstellingen", bedrijf, {"weekstaat_maken": keuze, "weekstaat_activiteit": "Uitvoering"})
		for k, v in uren.maak_weken(bedrijf=bedrijf).items():
			uit[k] += v
	return uit


def _bedrijf(rng: random.Random, bedrijf: str, aantal: int, activiteiten: tuple, naar_klant: bool) -> dict:
	uit = {"weekstaten": 0, "contracten": 0, "ritten": 0, "onkosten": 0}
	alle = frappe.get_all("Project", filters={"company": bedrijf, "status": "Open"}, pluck="name", order_by="name desc", limit=3)
	projecten = alle or frappe.get_all("Project", filters={"company": bedrijf, "status": ("!=", "Cancelled")}, pluck="name", order_by="name desc", limit=2)
	if not projecten:
		return uit
	deze_week = uren.maandag()
	medewerkers = frappe.get_all("Employee", filters={"company": bedrijf, "status": "Active", "reports_to": ("is", "set")}, fields=["name", "date_of_joining"], order_by="name", limit=aantal)
	for nummer, mw in enumerate(medewerkers):
		uit["contracten"] += _contract(rng, mw)
		vrijdag_vrij = frappe.db.get_value("Arbeidscontract", {"medewerker": mw.name}, "uren_per_week") == 32
		for terug in range(WEKEN, 0, -1):
			week = add_days(deze_week, -7 * terug)
			if frappe.db.exists("Weekstaat", {"medewerker": mw.name, "week_van": week}):
				continue
			_vergoedingen(rng, mw.name, week, projecten, uit)
			doc = frappe.get_doc(
				{"doctype": "Weekstaat", "medewerker": mw.name, "week_van": week, "regels": _regels(rng, projecten, activiteiten, naar_klant, vrijdag_vrij), "opmerking": demo.MERK}
			).insert(ignore_permissions=True)
			uit["weekstaten"] += 1
			# De laatste week: twee concepten, één afgekeurd, de rest wacht op de leidinggevende.
			if terug == 1 and nummer in (1, 4):
				continue
			uren.indien(doc.name)
			if terug == 1 and nummer == 2:
				uren.keur_af(doc.name, REDEN)
			elif terug > 1:
				uren.keur_goed(doc.name)
	return uit


def maak(zaad: int = 2026) -> dict:
	"""Weekstaten van de laatste weken, met contracten en tarieven. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	bedrijven = {b["sleutel"]: b["naam"] for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])}
	if not bedrijven:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	_tarieven()
	uren.na_migratie()
	rng, uit = random.Random(zaad), {"weekstaten": 0, "contracten": 0, "ritten": 0, "onkosten": 0}
	for sleutel, (aantal, activiteiten, naar_klant) in BEDRIJVEN.items():
		if sleutel not in bedrijven:
			continue
		for k, v in _bedrijf(rng, bedrijven[sleutel], aantal, activiteiten, naar_klant).items():
			uit[k] += v
	uit["klaargezet"] = _klaarzetten(bedrijven)
	frappe.db.commit()
	uit["per_status"] = dict(frappe.db.sql("select status, count(*) from `tabWeekstaat` group by status"))
	uit["door_te_belasten"] = [(r.project_name, float(r.uren), float(r.bedrag)) for r in uren._open()]
	uit["te_vergoeden"] = float(frappe.db.sql("select coalesce(sum(vergoeding), 0) from `tabWeekstaat`")[0][0])
	uit["stand"] = str(getdate(today()))
	return uit
