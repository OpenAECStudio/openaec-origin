"""Het demonstratiebedrijf, deel keuringen: de installaties in de gebouwen van de groep zijn gekeurd.

Wat dit laat zien: per installatie de keuring die erbij hoort (de ketel, de verdeelkast, de blusmiddelen, de lift),
de meeste geldig, een paar die binnenkort verlopen en een paar verlopen. Bij een deel van de elementen
een conditiemeting volgens NEN 2767.

    bench --site <site> execute openaec_bouw.demo_keuringen.maak
"""

import random

import frappe
from frappe.utils import add_days, add_months, today

from openaec_bouw import demo, keuringen

# Soort element (zoals het uit het model komt) → de keuring die erbij hoort.
BIJ = {
	"Ketel": "Stookinstallatie",
	"Verdeelkast": "Elektrische installatie",
	"Transformator": "Elektrische installatie",
	"Zonnepanelen": "Zonnestroominstallatie",
	"Melder of alarm": "Brandmeldinstallatie",
	"Brandblusser": "Blusmiddelen",
	"Blusmiddel": "Blusmiddelen",
	"Lift of transport": "Lift",
	"Warmtepomp": "Koelinstallatie en warmtepomp",
	"Klimaatunit": "Koelinstallatie en warmtepomp",
	"Compressor": "Koelinstallatie en warmtepomp",
	"Vat of tank": "Drukvat",
}
KEURDERS = ("Inspectiebureau Vechtstreek", "Keurmeester Oost", "Brandveilig Salland", "Liftinstituut Noord")
SCORES = ("1 - Uitstekend", "2 - Goed", "2 - Goed", "3 - Redelijk", "3 - Redelijk", "4 - Matig")


def maak(zaad: int = 2026) -> dict:
	"""Keuringen bij de installaties van het demonstratiebedrijf. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	keuringen.na_migratie()
	rng, uit = random.Random(zaad), {"keuringen": 0, "conditiemetingen": 0}
	for e in frappe.get_all("Gebouwelement", filters={"soort": ("in", list(BIJ))}, fields=["name", "soort"], order_by="name"):
		soort = BIJ[e.soort]
		if frappe.db.exists("Keuring", {"element": e.name, "soort": soort}):
			continue
		maanden = frappe.db.get_value("Keuringsoort", soort, "interval_maanden") or 12
		# De meeste lopen nog; ongeveer één op de zes verloopt binnenkort, één op de twaalf is verlopen.
		lot = rng.random()
		over = rng.randint(-120, -5) if lot < 0.08 else rng.randint(3, 55) if lot < 0.25 else rng.randint(70, maanden * 30 - 20)
		geldig_tot = add_days(today(), over)
		afgekeurd = lot > 0.97
		frappe.get_doc(
			{
				"doctype": "Keuring",
				"element": e.name,
				"soort": soort,
				"datum": add_days(add_months(geldig_tot, -maanden), 1),
				"geldig_tot": geldig_tot,
				"uitslag": "Afgekeurd" if afgekeurd else "Goedgekeurd met opmerkingen" if lot > 0.8 else "Goedgekeurd",
				"keurder": rng.choice(KEURDERS),
				"bevindingen": f"{demo.MERK}." + (" Kleine gebreken genoteerd in het rapport." if lot > 0.8 else ""),
				"herstel": "Onderdeel vervangen en opnieuw laten keuren." if afgekeurd else "",
			}
		).insert(ignore_permissions=True)
		uit["keuringen"] += 1
		if rng.random() < 0.4:
			frappe.get_doc(
				{"doctype": "Keuring", "element": e.name, "soort": "Conditiemeting", "datum": add_days(today(), -rng.randint(30, 700)), "uitslag": "Goedgekeurd", "conditie": rng.choice(SCORES), "keurder": rng.choice(KEURDERS), "bevindingen": f"{demo.MERK}."}
			).insert(ignore_permissions=True)
			uit["conditiemetingen"] += 1
	frappe.db.commit()
	return uit
