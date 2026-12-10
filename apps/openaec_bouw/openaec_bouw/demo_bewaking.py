"""Het demonstratiebedrijf, deel projectbewaking en onderaanneming.

Wat dit laat zien:

- **projectbewaking** op de laatste projecten van de aannemer en de installateur: een budget per kostensoort naast wat
  er werkelijk is uitgegeven, met projecten die binnen het budget blijven en projecten die erover gaan;
- **onderaannemers** met een dossier: de meeste compleet, één met een verlopen verklaring betalingsgedrag en één
  zonder G-rekening;
- **mandagenregisters** van de laatste weken op een lopend project.

Alles is verzonnen, net als de bedrijven.

    bench --site <site> execute openaec_bouw.demo_bewaking.maak
"""

import random

import frappe
from frappe.utils import add_days, flt, getdate, today

from openaec_bouw import demo, onderaanneming, projectbewaking

PROJECTEN = {"bouw": 8, "installatie": 5}
NAMEN = ("Jan de Boer", "Piotr Kowalski", "Mehmet Yilmaz", "Kees Visser", "Andrei Popescu", "Tom Hendriks")


def _bewaking(rng: random.Random, bedrijf: str, aantal: int) -> int:
	gemaakt = 0
	alle = frappe.get_all("Project", filters={"company": bedrijf, "status": ("!=", "Cancelled")}, fields=["name", "status"], order_by="name desc")
	for project in sorted(alle, key=lambda p: p.status != "Open")[:aantal]:
		if frappe.db.exists("Projectbewaking", {"project": project.name}):
			continue
		c = projectbewaking.cijfers(project.name)
		# Het budget ligt rond wat er is uitgegeven: de meeste projecten blijven erbinnen, een paar gaan erover.
		over = rng.random() < 0.3
		regels = []
		for soort in projectbewaking.SOORTEN:
			werkelijk = c.werkelijk[soort] + c.verplicht[soort]
			if not werkelijk:
				continue
			budget = round(werkelijk * (rng.uniform(0.85, 0.97) if over else rng.uniform(1.05, 1.3)), -2)
			regels.append({"kostensoort": soort, "budget": budget, "nog_te_besteden": round(max(budget - werkelijk, 0) * rng.uniform(0.6, 1.0), -2) if project.status == "Open" else 0})
		if not regels:
			continue
		budget = sum(r["budget"] for r in regels)
		frappe.get_doc(
			{
				"doctype": "Projectbewaking",
				"project": project.name,
				"peildatum": today(),
				"aanneemsom": flt(frappe.db.get_value("Project", project.name, "xyz_aanneemsom")) or round(budget * rng.uniform(1.06, 1.14), -2),
				"regels": regels,
				"toelichting": f"{demo.MERK}." + (" Meerwerk in het metselwerk nog niet doorbelast." if over else ""),
			}
		).insert(ignore_permissions=True)
		gemaakt += 1
	return gemaakt


def _onderaannemers(rng: random.Random, bedrijf: str) -> list[str]:
	"""De leveranciers met facturen op onderaanneming krijgen een dossier."""
	namen = [
		r[0]
		for r in frappe.db.sql(
			"""select distinct p.supplier from `tabPurchase Invoice` p join `tabPurchase Invoice Item` i on i.parent = p.name
			join `tabAccount` a on a.name = i.expense_account where p.company = %s and a.account_number like '71%%' order by p.supplier limit 8""",
			bedrijf,
		)
	]
	for nummer, naam in enumerate(namen):
		if frappe.db.get_value("Supplier", naam, "xyz_onderaannemer"):
			continue
		# De tweede heeft een verlopen verklaring, de derde geen G-rekening; de rest is compleet.
		frappe.db.set_value(
			"Supplier",
			naam,
			{
				"xyz_onderaannemer": 1,
				"xyz_loonheffingennummer": f"{rng.randint(100000000, 999999999)}L01",
				"xyz_kvk_nummer": frappe.db.get_value("Supplier", naam, "xyz_kvk_nummer") or f"{rng.randint(10000000, 99999999)}",
				"xyz_verklaring_betalingsgedrag": add_days(today(), -rng.randint(110, 160) if nummer == 1 else -rng.randint(5, 70)),
				"xyz_g_rekening_iban": None if nummer == 2 else frappe.db.get_value("Supplier", naam, "xyz_g_rekening_iban") or f"NL{rng.randint(10, 99)}DEMO{rng.randint(1000000000, 9999999999)}",
				"xyz_g_percentage": 0 if nummer == 2 else flt(frappe.db.get_value("Supplier", naam, "xyz_g_percentage")) or 40,
			},
		)
	return namen


def _mandagen(rng: random.Random, bedrijf: str, onderaannemers: list[str]) -> int:
	project = frappe.db.get_value("Project", {"company": bedrijf, "status": "Open"}, "name") or frappe.db.get_value("Project", {"company": bedrijf}, "name")
	if not project or not onderaannemers:
		return 0
	vandaag, gemaakt = getdate(today()), 0
	deze_week = add_days(vandaag, -vandaag.weekday())
	for leverancier in onderaannemers[:3]:
		ploeg = rng.sample(NAMEN, rng.randint(2, 3))
		for week in range(1, 5):
			maandag = add_days(deze_week, -7 * week)
			if frappe.db.exists("Mandagenregister", {"project": project, "leverancier": leverancier, "week_van": maandag}):
				continue
			frappe.get_doc(
				{
					"doctype": "Mandagenregister",
					"project": project,
					"leverancier": leverancier,
					"week_van": maandag,
					"regels": [
						{"datum": add_days(maandag, dag), "naam": naam, "bsn": f"{rng.randint(100000000, 999999999)}", "document": rng.choice(["Paspoort", "Identiteitskaart"]), "document_gezien": 1, "uren": 8}
						for naam in ploeg
						for dag in range(5)
						if rng.random() < 0.9
					],
				}
			).insert(ignore_permissions=True)
			gemaakt += 1
	return gemaakt


def maak(zaad: int = 2026) -> dict:
	"""Projectbewaking, dossiers van onderaannemers en mandagenregisters. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	onderaanneming.na_migratie()
	bedrijven = {b["sleutel"]: b["naam"] for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])}
	if not bedrijven:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	rng, uit = random.Random(zaad), {"standen": 0, "onderaannemers": 0, "mandagenregisters": 0}
	for sleutel, aantal in PROJECTEN.items():
		bedrijf = bedrijven.get(sleutel)
		if not bedrijf:
			continue
		uit["standen"] += _bewaking(rng, bedrijf, aantal)
		namen = _onderaannemers(rng, bedrijf)
		uit["onderaannemers"] += len(namen)
		uit["mandagenregisters"] += _mandagen(rng, bedrijf, namen)
	frappe.db.commit()
	return uit
