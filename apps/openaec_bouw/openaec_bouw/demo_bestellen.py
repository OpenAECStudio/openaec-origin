"""Het demonstratiebedrijf, deel bestellen en tellen: het magazijn van de aannemer een stap verder.

Wat dit laat zien (`magazijn.py`, `docs/voorraad-en-magazijn.md`):

- de producten hebben een **leverancier**, zodat het besteladvies weet waar het besteld wordt;
- een paar **aanvragen** vanaf de bouwplaats, voor wat daar op raakt;
- het **besteladvies** uit het verbruik van de laatste weken staat op de **bestellijst**; voor de eerste leverancier
  is de inkooporder gemaakt en is de **levering** voor een deel binnen, voor de tweede staat de order als concept
  klaar, de rest wacht nog op de lijst;
- een **telronde** die is goedgekeurd, met een paar verschillen, en een die nog loopt.

Dit vraagt voorraad die er echt ligt: de mutaties van `demo_magazijn` worden hier geboekt als ze nog concept waren.
Alles is verzonnen, net als de bedrijven.

    bench --site <site> execute openaec_bouw.demo_bestellen.maak
"""

import random

import frappe
from frappe.utils import flt

from openaec_bouw import demo, demo_magazijn, magazijn, voorraad


def _boek_voorraad(bedrijf: str) -> int:
	"""De conceptmutaties van het magazijn boeken, in volgorde van datum en tijd, zodat de voorraad nooit negatief wordt."""
	geboekt = 0
	for naam in frappe.get_all("Stock Entry", filters={"company": bedrijf, "docstatus": 0, "remarks": ("like", f"%{demo.MERK}%")}, pluck="name", order_by="posting_date, posting_time", limit_page_length=0):
		frappe.get_doc("Stock Entry", naam).submit()
		geboekt += 1
	return geboekt


def _leveranciers(rng: random.Random) -> list[str]:
	"""Elk product krijgt een leverancier; een artikelgroep koop je bij dezelfde."""
	namen = frappe.get_all("Supplier", filters={"disabled": 0}, pluck="name", order_by="name", limit_page_length=3)
	if not namen:
		return []
	groepen = {}
	for p in frappe.get_all("Voorraadproduct", filters={"leverancier": ("is", "not set"), "opmerking": demo.MERK}, fields=["name", "artikel"], limit_page_length=0):
		groep = frappe.db.get_value("Item", p.artikel, "item_group")
		leverancier = groepen.setdefault(groep, namen[len(groepen) % len(namen)])
		frappe.db.set_value("Voorraadproduct", p.name, {"leverancier": leverancier, "artikelnummer_leverancier": f"{rng.randint(100000, 999999)}"})
	return namen


def _tel(rng: random.Random, container: str, deel: float, omschrijving: str) -> str:
	"""Een telronde op een container: de meeste regels kloppen, een enkele niet."""
	ronde = magazijn.tel_start(container, omschrijving)
	for r in frappe.get_doc("Telronde", ronde).regels:
		if rng.random() > deel:
			continue
		afwijking = rng.choice((0, 0, 0, 0, 0, -1, -2, 1)) * max(1, round(flt(r.verwacht) * 0.03))
		magazijn.tel(ronde, r.artikel, max(0, flt(r.verwacht) + afwijking), r.magazijn, los=1)
	return ronde


def maak(zaad: int = 2026) -> dict:
	"""Leveranciers op de producten, aanvragen, bestellijst, een levering en twee telrondes. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	bouw = next((b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "bouw" and frappe.db.exists("Company", b["naam"])), None)
	if not bouw or not voorraad.aan():
		frappe.throw("Het magazijn van het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo_magazijn.maak")
	if frappe.db.exists("Telronde", {"bedrijf": bouw}) or frappe.db.exists("Bestelregel", {"bedrijf": bouw}):
		return {"bestond_al": True}
	rng = random.Random(f"{zaad}-bestellen")
	uit = {"voorraad_geboekt": _boek_voorraad(bouw)}
	leveranciers = _leveranciers(rng)
	werf = frappe.db.get_value("Warehouse", {"company": bouw, "warehouse_name": demo_magazijn.WERF}, "name")
	containers = frappe.get_all("Warehouse", filters={"company": bouw, "xyz_project": ("is", "set"), "is_group": 0}, fields=["name", "xyz_project"], order_by="name")

	# Aanvragen vanaf de bouwplaats: wat daar het minst ligt.
	uit["aanvragen"] = 0
	for c in containers[:2]:
		for b in frappe.get_all("Bin", filters={"warehouse": c.name}, fields=["item_code"], order_by="actual_qty asc", limit_page_length=2):
			magazijn.vraag_aan(b.item_code, rng.randint(2, 6), c.name, c.xyz_project)
			uit["aanvragen"] += 1

	uit["op_de_lijst"] = magazijn.advies_op_lijst(bedrijf=bouw)
	uit["orders"] = []
	for nummer, leverancier in enumerate(leveranciers[:2]):
		if not frappe.db.exists("Bestelregel", {"status": "Open", "leverancier": leverancier, "bedrijf": bouw}):
			continue
		order = magazijn.verstuur(leverancier, bouw, boek=1 if nummer == 0 else 0)
		uit["orders"].append((order["inkooporder"], order["geboekt"], round(order["bedrag"], 2)))
		if nummer == 0 and order["geboekt"]:
			# De pallet komt binnen: alles compleet, behalve de laatste regel, daar is de helft van geleverd.
			regels = frappe.get_all("Purchase Order Item", filters={"parent": order["inkooporder"]}, fields=["name", "qty"], order_by="idx")
			gekregen = [{"regel": r.name, "aantal": r.qty if r != regels[-1] else round(r.qty / 2)} for r in regels]
			uit["levering"] = magazijn.levering_boek(order["inkooporder"], gekregen)
	uit["nog_op_de_lijst"] = frappe.db.count("Bestelregel", {"status": "Open", "bedrijf": bouw})

	if containers:
		klaar = _tel(rng, containers[0].name, 1.0, f"Maandtelling. {demo.MERK}")
		uit["telronde_goedgekeurd"] = magazijn.tel_keur_goed(klaar)
	if len(containers) > 1:
		loopt = _tel(rng, containers[1].name, 0.6, f"Telling loopt nog. {demo.MERK}")
		uit["telronde_open"] = magazijn._stand(frappe.get_doc("Telronde", loopt))
	frappe.db.commit()
	uit["werf"] = werf
	uit["verbruik"] = [(p["naam"], round(p["verbruik"], 2), p["budget"]) for p in magazijn.verbruik(bedrijf=bouw)]
	frappe.clear_messages()
	return uit
