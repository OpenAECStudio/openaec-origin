"""Het demonstratiebedrijf, deel afdelingen: elk bedrijf een volledige indeling met een hoofd per afdeling.

- **Afdelingen per soort bedrijf** (`AFDELINGEN`): een bouwer heeft calculatie, werkvoorbereiding, uitvoering en een
  timmerwerkplaats; de holding directie, financiën, personeelszaken, ICT, KAM, juridische zaken en marketing. Elke
  afdeling krijgt de soort (`xyz_soort`) waarop haar dashboard rekent.
- **De Engelse standaardafdelingen van ERPNext** (Accounts, Sales …) gaan uit; wie erin zat, gaat naar de Nederlandse
  afdeling van dezelfde soort.
- **Een hoofd per afdeling** (`xyz_hoofd`): wie de hoogste functie heeft en het langst in dienst is. Een afdeling
  zonder mensen krijgt er een (`NIEUW`). De directeur van een werkmaatschappij gaat naar de directie.
- **Wie aan wie rapporteert**: de mensen van een afdeling aan hun hoofd, de hoofden aan de directeur, de directeuren
  aan de algemeen directeur van de holding.

Alles is verzonnen. Opnieuw draaien maakt niets dubbel.

    bench --site <site> execute openaec_bouw.demo_afdelingen.maak
"""

import random

import frappe
from frappe.utils import add_days, getdate, today

from openaec_bouw import afdelingen, demo

# Per soort bedrijf: afdeling → soort.
AFDELINGEN = {
	"holding": [
		("Directie", "Directie"), ("Financiën", "Financiën en administratie"), ("Personeelszaken", "Personeelszaken"), ("ICT", "ICT"),
		("KAM", "KAM"), ("Juridische zaken", "Juridische zaken"), ("Marketing en communicatie", "Marketing en communicatie"), ("Facilitair", "Facilitair"),
	],
	"bouw": [
		("Directie", "Directie"), ("Verkoop en acquisitie", "Verkoop"), ("Calculatie", "Calculatie"), ("Werkvoorbereiding", "Werkvoorbereiding"),
		("Uitvoering", "Uitvoering"), ("Timmerwerkplaats", "Productie"), ("Inkoop", "Inkoop"), ("Administratie", "Financiën en administratie"), ("KAM", "KAM"),
	],
	"installatie": [
		("Directie", "Directie"), ("Verkoop", "Verkoop"), ("Projecten", "Uitvoering"), ("Service en onderhoud", "Service"), ("Werkvoorbereiding", "Werkvoorbereiding"),
		("Magazijn", "Magazijn en logistiek"), ("Inkoop", "Inkoop"), ("Administratie", "Financiën en administratie"), ("KAM", "KAM"),
	],
	"advies": [
		("Directie", "Directie"), ("Acquisitie", "Verkoop"), ("Constructies", "Engineering"), ("Bouwfysica", "Engineering"),
		("BIM en tekenwerk", "Engineering"), ("Projectleiding", "Uitvoering"), ("Administratie", "Financiën en administratie"),
	],
	"sonderingen": [
		("Directie", "Directie"), ("Verkoop", "Verkoop"), ("Veldwerk", "Uitvoering"), ("Laboratorium", "Engineering"),
		("Geotechnisch advies", "Engineering"), ("Administratie", "Financiën en administratie"),
	],
	"hout": [
		("Directie", "Directie"), ("Verkoop", "Verkoop"), ("Inkoop", "Inkoop"), ("Zagerij", "Productie"),
		("Magazijn en expeditie", "Magazijn en logistiek"), ("Administratie", "Financiën en administratie"),
	],
	"materieel": [
		("Directie", "Directie"), ("Verhuur", "Verkoop"), ("Werkplaats en keuringen", "Service"), ("Transport", "Magazijn en logistiek"),
		("Administratie", "Financiën en administratie"),
	],
}
# Een afdeling zonder mensen krijgt een hoofd met deze functie (anders leidt de directeur haar zelf).
NIEUW = {
	"KAM": "KAM-coördinator",
	"Juridische zaken": "Bedrijfsjurist",
	"Marketing en communicatie": "Communicatieadviseur",
	"Facilitair": "Facilitair coördinator",
	"Verkoop en acquisitie": "Hoofd acquisitie",
	"Verkoop": "Accountmanager",
	"Inkoop": "Inkoper",
	"Magazijn": "Magazijnmedewerker",
}
# Hoe hoger in de lijst, hoe eerder iemand hoofd wordt.
RANG = (
	"Directeur", "Financieel directeur", "Hoofd personeelszaken", "Vestigingsleider", "Hoofd acquisitie", "Projectleider", "Geotechnicus",
	"Constructeur", "Adviseur bouwfysica", "Uitvoerder", "Calculator", "Werkvoorbereider", "Bedrijfsjurist", "KAM-coördinator",
	"Communicatieadviseur", "Facilitair coördinator", "Accountmanager", "Inkoper", "Verkoper", "ICT-beheerder", "Administratie",
)


def _rang(m) -> tuple:
	functie = m.designation or ""
	return (RANG.index(functie) if functie in RANG else len(RANG), str(m.date_of_joining or ""), m.name)


def _afdeling(b: dict, naam: str, soort: str) -> str:
	bestaand = frappe.db.get_value("Department", {"company": b["naam"], "department_name": naam}, "name")
	if bestaand:
		frappe.db.set_value("Department", bestaand, {"department_name": naam, "xyz_soort": soort, "disabled": 0}, update_modified=False)
		return bestaand
	return frappe.get_doc({"doctype": "Department", "department_name": naam, "company": b["naam"], "parent_department": "All Departments", "xyz_soort": soort}).insert(ignore_permissions=True).name


def _nieuw_hoofd(rng: random.Random, b: dict, afdeling: str, functie: str) -> str:
	from openaec_bouw.demo_loopbaan import _functie

	vrouw = rng.random() < 0.4
	begin = getdate(add_days(today(), -rng.randint(400, 1600))).replace(day=1)
	doc = frappe.get_doc(
		{
			"doctype": "Employee",
			"first_name": rng.choice(demo.VOORNAMEN_V if vrouw else demo.VOORNAMEN_M),
			"last_name": rng.choice(demo.ACHTERNAMEN),
			"gender": "Female" if vrouw else "Male",
			"date_of_birth": f"{rng.randint(1968, 1992)}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
			"date_of_joining": begin,
			"company": b["naam"],
			"department": afdeling,
			"designation": _functie(functie),
			"status": "Active",
		}
	).insert(ignore_permissions=True)
	# Een contract alleen waar het personeelsdeel aan staat (de velden op de medewerker bestaan).
	if frappe.db.exists("DocType", "Arbeidscontract") and frappe.get_meta("Employee").has_field("xyz_huidig_contract"):
		frappe.get_doc(
			{"doctype": "Arbeidscontract", "medewerker": doc.name, "soort": "Onbepaalde tijd", "van": begin, "uren_per_week": 40, "functie": functie, "opmerking": demo.MERK}
		).insert(ignore_permissions=True)
	return doc.name


def _bedrijf(rng: random.Random, b: dict, uit: dict) -> str | None:
	"""De afdelingen en hoofden van één bedrijf; geeft de directeur terug."""
	indeling = AFDELINGEN.get(b["sleutel"], [])
	namen = {naam: _afdeling(b, naam, soort) for naam, soort in indeling}
	per_soort = {}
	for naam, soort in indeling:
		per_soort.setdefault(soort, namen[naam])
	uit["afdelingen"] += len(namen)

	# De rest gaat uit; wie erin zit, verhuist naar een afdeling van dezelfde soort.
	eigen = set(namen.values())
	for d in frappe.get_all("Department", filters={"company": b["naam"], "is_group": 0, "name": ("not in", list(eigen))}, fields=["name", "department_name", "xyz_soort", "disabled"]):
		doel = per_soort.get(afdelingen.soort(d)) or namen.get("Administratie") or namen.get("Financiën") or namen["Directie"]
		for m in frappe.get_all("Employee", filters={"department": d.name}, pluck="name"):
			frappe.db.set_value("Employee", m, "department", doel, update_modified=False)
			uit["verhuisd"] += 1
		if not d.disabled:
			frappe.db.set_value("Department", d.name, "disabled", 1, update_modified=False)
			uit["uitgezet"] += 1

	# De directeur naar de directie.
	directeur = frappe.db.get_value("Employee", {"company": b["naam"], "status": "Active", "designation": "Directeur"}, "name", order_by="date_of_joining asc")
	if directeur:
		frappe.db.set_value("Employee", directeur, "department", namen["Directie"], update_modified=False)

	for naam, afdeling in namen.items():
		mensen = frappe.get_all("Employee", filters={"department": afdeling, "status": "Active"}, fields=["name", "designation", "date_of_joining"])
		if naam == "Directie":
			hoofd = directeur or (min(mensen, key=_rang).name if mensen else None)
		elif mensen:
			hoofd = min(mensen, key=_rang).name
		elif naam in NIEUW:
			hoofd = _nieuw_hoofd(rng, b, afdeling, NIEUW[naam])
			uit["nieuw"] += 1
		else:
			hoofd = directeur
		if not hoofd:
			continue
		frappe.db.set_value("Department", afdeling, "xyz_hoofd", hoofd, update_modified=False)
		frappe.db.set_value("Department", afdeling, "xyz_hoofd_naam", frappe.db.get_value("Employee", hoofd, "employee_name"), update_modified=False)
		uit["hoofden"] += 1
		# De lijn: medewerkers aan hun hoofd, het hoofd aan de directeur.
		for m in mensen:
			if m.name != hoofd:
				frappe.db.set_value("Employee", m.name, "reports_to", hoofd, update_modified=False)
		if hoofd != directeur and directeur:
			frappe.db.set_value("Employee", hoofd, "reports_to", directeur, update_modified=False)
	return directeur


def maak(zaad: int = 2026) -> dict:
	"""Afdelingen, hoofden en de lijn bij de bedrijven van de groep."""
	frappe.only_for("System Manager")
	afdelingen.na_migratie()
	rng = random.Random(f"{zaad}-afdelingen")
	uit = {k: 0 for k in ("afdelingen", "uitgezet", "verhuisd", "hoofden", "nieuw")}
	directeuren = {}
	for b in demo.BEDRIJVEN:
		if frappe.db.exists("Company", b["naam"]):
			directeuren[b["sleutel"]] = _bedrijf(rng, b, uit)
	# De directeuren van de werkmaatschappijen rapporteren aan de algemeen directeur van de holding.
	top = directeuren.get("holding")
	for sleutel, directeur in directeuren.items():
		if top and directeur and sleutel != "holding":
			frappe.db.set_value("Employee", directeur, "reports_to", top, update_modified=False)
	frappe.db.commit()
	return uit
