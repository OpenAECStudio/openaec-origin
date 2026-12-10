"""Het demonstratiebedrijf, deel materieel en handel.

Wat dit laat zien:

- **materieel** bij de aannemer en het materieelbedrijf: een paar dozijn stukken met een eigen nummer, de meeste met
  een geldige keuring, een paar die binnenkort verlopen, één verlopen en één afgekeurd;
- **uitgiftes**: wat er de laatste weken op de lopende werken stond en wat er nu staat, en verhuur aan een klant
  waarvan één keer een conceptfactuur is gemaakt;
- **de balie** van de houthandel: orders van vandaag en morgen om af te halen of te bezorgen, een deel met zaagwerk
  op maat, met de zaag- en bezorgkosten op de order; één order staat al klaar en één is van gisteren blijven liggen.

Alles is verzonnen, net als de bedrijven.

    bench --site <site> execute openaec_bouw.demo_materieel.maak
"""

import random

import frappe
from frappe.utils import add_days, add_months, today

from openaec_bouw import bedrijfsinstellingen, demo, handel, materieel, profiel

# soort → (aantal bij de aannemer, aantal bij het materieelbedrijf, merk en type)
STUKKEN = {
	"Rolsteiger": (3, 4, "Alumexx 135x250"),
	"Ladder en trap": (4, 2, "Altrex Mounter 3x10"),
	"Hoogwerker": (0, 2, "Genie Z-45 XC"),
	"Bouwlift en ladderlift": (1, 2, "Geda 200 Z"),
	"Valbeveiliging": (4, 0, "Harnasgordel met vallijn"),
	"Elektrisch handgereedschap": (6, 0, "Boorhamer SDS-max"),
	"Aggregaat": (1, 2, "Stage V 20 kVA"),
	"Verdichtingsmaterieel": (1, 2, "Trilplaat 90 kg"),
	"Bouwkeet en container": (2, 4, "Schaftkeet 6 m"),
	"Meetgereedschap": (2, 0, "Rotatielaser"),
}
ZAAGWERK = ((2440, 600, 4), (1220, 1220, 2), (2000, 0, 6), (900, 450, 8), (3000, 0, 3))


def _materieel(rng: random.Random, bedrijf: str, kolom: int, voorvoegsel: str) -> list[str]:
	namen, nummer = [], 0
	for soort, gegevens in STUKKEN.items():
		if not frappe.db.exists("Materieelsoort", soort):
			continue
		for n in range(gegevens[kolom]):
			nummer += 1
			eigen = f"{voorvoegsel}-{nummer:03d}"
			bestaand = frappe.db.get_value("Materieel", {"nummer": eigen}, "name")
			if bestaand:
				namen.append(bestaand)
				continue
			maanden = frappe.db.get_value("Materieelsoort", soort, "keuring_maanden")
			keuringen = []
			if maanden:
				# De meeste zijn een paar maanden geleden gekeurd; een enkele bijna een jaar, of langer.
				geleden = rng.choice((1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 11, 14))
				keuringen = [{"datum": add_months(today(), -geleden - 12), "uitslag": "Goedgekeurd", "keurder": "Keurbedrijf Oost"}, {"datum": add_months(today(), -geleden), "uitslag": "Goedgekeurd", "keurder": "Keurbedrijf Oost"}]
			doc = frappe.get_doc({"doctype": "Materieel", "naam": f"{soort} {n + 1}" if gegevens[kolom] > 1 else soort, "nummer": eigen, "soort": soort, "bedrijf": bedrijf, "merk": gegevens[2], "keuringen": keuringen, "opmerking": demo.MERK})
			doc.insert(ignore_permissions=True)
			namen.append(doc.name)
	return namen


def _uitgiftes(rng: random.Random, stukken: list[str], bedrijf: str) -> int:
	projecten = frappe.get_all("Project", filters={"company": bedrijf, "status": "Open"}, pluck="name", limit=4)
	if not projecten or frappe.db.exists("Materieeluitgifte", {"bedrijf": bedrijf}):
		return 0
	aantal = 0
	for naam in stukken:
		if frappe.db.get_value("Materieel", naam, "keuring_status") in materieel.NIET_UIT or rng.random() < 0.35:
			continue
		# Een eerdere periode die terug is, en voor de helft een die nog loopt.
		begin = rng.randint(25, 45)
		frappe.get_doc({"doctype": "Materieeluitgifte", "materieel": naam, "project": rng.choice(projecten), "van": add_days(today(), -begin), "tot": add_days(today(), -begin + rng.randint(4, 12))}).insert(ignore_permissions=True)
		aantal += 1
		if rng.random() < 0.5:
			materieel.geef_uit(naam, project=rng.choice(projecten), datum=add_days(today(), -rng.randint(1, 9)))
			aantal += 1
	return aantal


def _verhuur(rng: random.Random, stukken: list[str], bedrijf: str) -> dict:
	klanten = frappe.get_all("Customer", filters={"disabled": 0}, pluck="name", order_by="name", limit=6)
	uit = {"verhuur": 0, "facturen": 0}
	if not klanten or frappe.db.exists("Materieeluitgifte", {"bedrijf": bedrijf}):
		return uit
	vrij = [n for n in stukken if frappe.db.get_value("Materieel", n, "keuring_status") not in materieel.NIET_UIT]
	for nummer, naam in enumerate(vrij[:8]):
		klant = rng.choice(klanten)
		if nummer < 4:
			# Terug: de eerste is al gefactureerd, de rest wacht daarop.
			begin = rng.randint(14, 30)
			doc = frappe.get_doc({"doctype": "Materieeluitgifte", "materieel": naam, "klant": klant, "van": add_days(today(), -begin), "tot": add_days(today(), -begin + rng.randint(3, 10))}).insert(ignore_permissions=True)
			if nummer == 0:
				materieel.verhuurfactuur(doc.name)
				uit["facturen"] += 1
		else:
			materieel.geef_uit(naam, klant=klant, datum=add_days(today(), -rng.randint(1, 12)))
		uit["verhuur"] += 1
	return uit


def _dienst(naam: str) -> str:
	if frappe.db.exists("Item", naam):
		return naam
	groep = frappe.db.get_value("Item Group", {"is_group": 0}, "name")
	return frappe.get_doc({"doctype": "Item", "item_code": naam, "item_name": naam, "item_group": groep, "stock_uom": "Nos", "is_stock_item": 0, "description": demo.MERK}).insert(ignore_permissions=True).name


def _balie(rng: random.Random, bedrijf: str) -> int:
	if frappe.db.exists("Sales Order", {"company": bedrijf, "xyz_levering": ("in", ("Afhalen", "Bezorgen"))}):
		return 0
	bedrijfsinstellingen.voor(bedrijf)
	frappe.db.set_value(
		"Bedrijfsinstellingen", bedrijf, {"zaagkosten_artikel": _dienst("Zaagkosten"), "zaagkosten_per_snede": 1.75, "bezorgkosten_artikel": _dienst("Bezorgkosten"), "bezorgkosten": 47.5, "gratis_bezorgen_vanaf": 750}
	)
	artikelen = frappe.get_all("Item", filters={"item_group": ("in", ("Plaat en hout", "Bevestigingsmiddelen", "Lijm en kit")), "disabled": 0}, fields=["name", "valuation_rate", "item_group"], limit=30)
	klanten = frappe.get_all("Customer", filters={"disabled": 0}, pluck="name", order_by="name", limit=12)
	if not artikelen or not klanten:
		return 0
	hout = [a for a in artikelen if a.item_group == "Plaat en hout"] or artikelen
	gemaakt = 0
	# (dag ten opzichte van vandaag, afhalen of bezorgen, dagdeel, staat klaar)
	for dag, levering, dagdeel, klaar in ((-1, "Afhalen", "Middag", True), (0, "Afhalen", "Ochtend", True), (0, "Afhalen", "Ochtend", False), (0, "Afhalen", "Middag", False), (0, "Bezorgen", "Ochtend", True), (0, "Bezorgen", "Middag", False), (0, "Bezorgen", "Middag", False), (1, "Afhalen", "Ochtend", False), (1, "Bezorgen", "Ochtend", False)):
		datum = add_days(today(), dag)
		regels = []
		for a in rng.sample(artikelen, min(len(artikelen), rng.randint(2, 4))):
			regels.append({"item_code": a.name, "qty": rng.randint(2, 20), "rate": round(max(float(a.valuation_rate or 0), 1.5) * rng.uniform(1.25, 1.6), 2), "delivery_date": datum})
		if rng.random() < 0.6:
			lengte, breedte, stuks = rng.choice(ZAAGWERK)
			a = rng.choice(hout)
			regels.append({"item_code": a.name, "qty": rng.randint(1, 6), "rate": round(max(float(a.valuation_rate or 0), 10) * 1.4, 2), "delivery_date": datum, "xyz_zaaglengte": lengte, "xyz_zaagbreedte": breedte or None, "xyz_zaagstuks": stuks})
		order = frappe.get_doc(
			{
				"doctype": "Sales Order", "company": bedrijf, "customer": rng.choice(klanten), "transaction_date": add_days(today(), min(dag, 0) - rng.randint(1, 4)), "delivery_date": datum, "xyz_levering": levering, "xyz_dagdeel": dagdeel,
				"xyz_leverinstructie": rng.choice(("", "", "Bellen bij aankomst", "Achterom lossen, poort is open", "Wordt opgehaald door de uitvoerder")) or None, "items": regels,
			}
		)
		order.flags.ignore_permissions = True
		order.insert()
		order.submit()
		if klaar:
			handel.zet_klaar(order.name)
		gemaakt += 1
	return gemaakt


def maak(zaad: int = 2026) -> dict:
	"""Materieel met keuringen en uitgiftes, verhuur, en de balie van de houthandel. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	bedrijven = {b["sleutel"]: b["naam"] for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])}
	if "bouw" not in bedrijven:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	handel.na_migratie()
	for module in (materieel.MODULE, handel.MODULE):
		if module not in (profiel.ingeschakeld() or []):
			profiel.zet_module(module, 1)
	rng, uit = random.Random(f"{zaad}-materieel"), {}
	bouw = _materieel(rng, bedrijven["bouw"], 0, "NKB")
	uit["stukken"] = len(bouw)
	uit["uitgiftes"] = _uitgiftes(rng, bouw, bedrijven["bouw"])
	if "materieel" in bedrijven:
		verhuur = _materieel(rng, bedrijven["materieel"], 1, "NKM")
		uit["stukken"] += len(verhuur)
		uit.update(_verhuur(rng, verhuur, bedrijven["materieel"]))
	# Eén stuk is afgekeurd: dat mag niemand meenemen.
	afgekeurd = frappe.db.get_value("Materieel", {"bedrijf": bedrijven["bouw"], "status": "Beschikbaar", "keuring_status": "Geldig"}, "name")
	if afgekeurd and not frappe.db.exists("Materieel", {"keuring_status": "Afgekeurd"}):
		doc = frappe.get_doc("Materieel", afgekeurd)
		doc.append("keuringen", {"datum": add_days(today(), -3), "uitslag": "Afgekeurd", "keurder": "Keurbedrijf Oost", "opmerking": "Borgpen ontbreekt, leuning verbogen."})
		doc.save(ignore_permissions=True)
	uit["keuring"] = dict(frappe.db.sql("select coalesce(keuring_status, 'Geen keuring nodig'), count(*) from `tabMaterieel` group by 1"))
	if "hout" in bedrijven:
		uit["orders_balie"] = _balie(rng, bedrijven["hout"])
		dag = handel.dagoverzicht(bedrijf=bedrijven["hout"])
		uit["vandaag"] = {"afhalen": len(dag["afhalen"]), "bezorgen": len(dag["bezorgen"]), "zaagregels": len(handel.zaagstaat(bedrijf=bedrijven["hout"]))}
	frappe.db.commit()
	frappe.clear_messages()
	return uit
