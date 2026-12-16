"""Het demonstratiebedrijf, deel service en onderhoud: het installatiebedrijf bij zijn klanten.

Wat dit laat zien:

- **panden van klanten** met elk een paar installaties (ketel, ventilatie, brandmeldinstallatie), met de klant op de
  plek;
- **onderhoudscontracten**: de meeste lopend, met terugkerend onderhoud per installatie, een prijs per jaar en een
  dekking; bij één contract is de beurt aan de beurt en staat de werkbon klaar;
- **werkbonnen**: uitgevoerde beurten met een keuring en een handtekening, een storing die gefactureerd is, en open
  werk van vandaag en morgen bij een monteur, waaronder een storing met spoed.

Alles is verzonnen, net als de bedrijven.

    bench --site <site> execute openaec_bouw.demo_service.maak
"""

import random

import frappe
from frappe.utils import add_days, add_months, add_to_date, get_datetime, today

from openaec_bouw import bedrijfsinstellingen, demo, keuringen, service, vastgoed

# (naam van de installatie, soort, merk, keuringsoort, om de hoeveel maanden)
INSTALLATIES = (
	("Cv-ketel", "Ketel", "Remeha Quinta Ace 65", "Stookinstallatie", 12),
	("Warmtepomp", "Klimaatunit", "Daikin Altherma 3", "Koelinstallatie en warmtepomp", 12),
	("Ventilatie-unit met warmteterugwinning", "Warmteterugwinning", "Zehnder ComfoAir Q450", None, 12),
	("Brandmeldcentrale", "Melder of alarm", "Hertek Penta 5000", "Brandmeldinstallatie", 12),
	("Noodverlichting", "Verlichtingsarmatuur", "Van Lien Evago", "Noodverlichting", 12),
)
STORINGEN = ("Geen warm water sinds vanochtend", "Ketel valt uit op storing E4", "Ventilatie maakt een tikkend geluid", "Brandmeldcentrale geeft een storingsmelding", "Lekkage onder de verdeler")
BEVINDINGEN = ("Beurt uitgevoerd volgens de checklist; brander gereinigd, druk bijgevuld.", "Filters vervangen en debiet gemeten; binnen de waarden.", "Melders getest, accu's gemeten; alles in orde.", "Onderdeel vervangen en installatie opnieuw in bedrijf gesteld.")
HANDTEKENING = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="


def _pand(rng: random.Random, bedrijf: str, klant: frappe._dict, nummer: int) -> tuple[str, list[str]]:
	naam = f"Pand {klant.customer_name}"[:120]
	if frappe.db.exists("Location", naam):
		return naam, frappe.get_all("Gebouwelement", filters={"gebouw": naam}, pluck="name")
	frappe.get_doc(
		{
			"doctype": "Location", "location_name": naam, "is_group": 1, "xyz_soort_locatie": "Gebouw", "xyz_bedrijf": bedrijf, "xyz_klant": klant.name,
			"xyz_straat_huisnummer": f"{rng.choice(demo.STRATEN)} {rng.randint(1, 180)}", "xyz_postcode": f"{rng.randint(7400, 8299)} {rng.choice('ABCDEGHJK')}{rng.choice('LMNPRSTVX')}", "xyz_plaats": rng.choice(demo.PLAATSEN), "xyz_eigendom": "Beheer voor derden",
		}
	).insert(ignore_permissions=True)
	elementen = []
	for inst in rng.sample(INSTALLATIES, rng.randint(2, 4)):
		doc = frappe.get_doc(
			{"doctype": "Gebouwelement", "naam": inst[0], "soort": inst[1], "status": "In gebruik", "locatie": naam, "merk": inst[2].split(" ")[0], "type_aanduiding": inst[2], "installatiedatum": add_months(today(), -rng.randint(14, 96)), "opmerking": demo.MERK}
		)
		doc.insert(ignore_permissions=True)
		elementen.append(doc.name)
	return naam, elementen


def _contract(rng: random.Random, bedrijf: str, klant: frappe._dict, pand: str, elementen: list[str], nummer: int) -> str:
	soorten = {i[0]: i for i in INSTALLATIES}
	regels = []
	for e in elementen:
		inst = soorten[frappe.db.get_value("Gebouwelement", e, "naam")]
		# Bij het eerste contract is de beurt deze maand aan de beurt; bij de rest een paar maanden geleden gedaan.
		laatst = add_months(today(), -12) if nummer == 0 else add_months(today(), -rng.randint(2, 9))
		regels.append({"omschrijving": f"Jaarlijkse beurt {inst[0].lower()}", "element": e, "interval_maanden": inst[4], "keuringsoort": inst[3] if inst[3] and frappe.db.exists("Keuringsoort", inst[3]) else None, "laatst": laatst})
	return frappe.get_doc(
		{
			"doctype": "Onderhoudscontract", "titel": f"Onderhoud installaties {klant.customer_name}"[:140], "klant": klant.name, "bedrijf": bedrijf, "locatie": pand, "status": "Lopend",
			"van": add_months(today(), -rng.randint(10, 30)), "prijs_per_jaar": 350 * len(regels) + rng.choice((0, 150, 300)), "facturering": rng.choice(("Jaarlijks", "Per kwartaal")),
			"volgende_factuur": add_days(today(), rng.randint(20, 200)), "dekking": rng.choice(("Alleen onderhoud", "Onderhoud en storingen", "Onderhoud en storingen", "Alles inclusief")), "responstijd_uren": rng.choice((4, 8, 24)),
			"regels": regels, "opmerking": demo.MERK,
		}
	).insert(ignore_permissions=True).name


def maak(zaad: int = 2026) -> dict:
	"""Panden met installaties bij klanten, contracten en werkbonnen. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	bedrijf = next((b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "installatie" and frappe.db.exists("Company", b["naam"])), None)
	if not bedrijf:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	if frappe.db.exists("Onderhoudscontract", {"bedrijf": bedrijf}):
		return {"bestond_al": True}
	vastgoed.na_migratie()
	keuringen.na_migratie()
	bedrijfsinstellingen.voor(bedrijf)
	frappe.db.set_value("Bedrijfsinstellingen", bedrijf, {"verkoop_uurtarief": 78, "voorrijkosten": 49.5})
	rng = random.Random(f"{zaad}-service")
	klanten = frappe.get_all("Customer", filters={"disabled": 0}, fields=["name", "customer_name"], order_by="name", limit=8)
	monteurs = frappe.get_all("Employee", filters={"company": bedrijf, "status": "Active"}, pluck="name", order_by="name", limit=5)
	uit = {"panden": 0, "installaties": 0, "contracten": 0, "werkbonnen": 0}
	dossiers = []
	for nummer, klant in enumerate(klanten):
		pand, elementen = _pand(rng, bedrijf, klant, nummer)
		uit["panden"] += 1
		uit["installaties"] += len(elementen)
		# De laatste twee klanten hebben geen contract: daar wordt een storing gewoon gefactureerd.
		contract = _contract(rng, bedrijf, klant, pand, elementen, nummer) if nummer < len(klanten) - 2 else None
		uit["contracten"] += bool(contract)
		dossiers.append((klant, pand, elementen, contract))

	def bon(klant, pand, element, **velden):
		doc = frappe.get_doc({"doctype": "Werkbon", "klant": klant.name, "bedrijf": bedrijf, "locatie": pand, "element": element, **velden})
		doc.insert(ignore_permissions=True)
		uit["werkbonnen"] += 1
		return doc

	# Wat al gedaan is: beurten met een keuring, en storingen waarvan één gefactureerd.
	for nummer, (klant, pand, elementen, contract) in enumerate(dossiers):
		element = elementen[0]
		soort = frappe.db.get_value("Onderhoudscontract Regel", {"parent": contract, "element": element}, "keuringsoort") if contract else None
		klaar = bon(klant, pand, element, soort="Inspectie" if soort else "Onderhoud", melding=f"Jaarlijkse beurt {frappe.db.get_value('Gebouwelement', element, 'naam').lower()}", keuringsoort=soort, monteur=rng.choice(monteurs) if monteurs else None, gepland_op=add_days(today(), -rng.randint(20, 70)))
		service.begin(klaar.name)
		service.rond_af(klaar.name, bevindingen=rng.choice(BEVINDINGEN[:3]), uren=rng.choice((1, 1.5, 2)), uitslag="Goedgekeurd" if soort else None, ondertekenaar=f"{rng.choice(demo.VOORNAMEN_V)} {rng.choice(demo.ACHTERNAMEN)}", handtekening=HANDTEKENING)
		if nummer >= len(dossiers) - 2:
			storing = bon(klant, pand, element, soort="Storing", spoed=1, melding=rng.choice(STORINGEN), monteur=rng.choice(monteurs) if monteurs else None)
			service.begin(storing.name)
			service.rond_af(storing.name, bevindingen=BEVINDINGEN[3], uren=rng.choice((1.5, 2, 3)), materiaal=[{"omschrijving": rng.choice(("Ontstekingselektrode", "Driewegklep", "Expansievat 18 l")), "aantal": 1, "prijs": rng.choice((38.5, 96, 64.9))}], ondertekenaar=f"{rng.choice(demo.VOORNAMEN_M)} {rng.choice(demo.ACHTERNAMEN)}", handtekening=HANDTEKENING)
			if nummer == len(dossiers) - 1:
				service.factuur(storing.name)

	# Wat er nu staat: het terugkerende onderhoud dat aan de beurt is, en storingen van vandaag.
	uit["klaargezet"] = service.plan_onderhoud()
	uit["werkbonnen"] += uit["klaargezet"]
	morgen = get_datetime(add_days(today(), 1))
	for nummer, naam in enumerate(frappe.get_all("Werkbon", filters={"bedrijf": bedrijf, "status": "Open"}, pluck="name", order_by="creation")):
		if monteurs and nummer % 3 != 2:
			frappe.get_doc("Werkbon", naam).update({"monteur": monteurs[nummer % len(monteurs)], "gepland_op": add_to_date(morgen, hours=8 + 2 * (nummer % 4))}).save(ignore_permissions=True)
	for nummer, (klant, pand, elementen, contract) in enumerate(dossiers[:3]):
		doc = bon(klant, pand, elementen[-1], soort="Storing", spoed=int(nummer != 2), melding=STORINGEN[nummer])
		if monteurs and nummer == 0:
			doc.update({"monteur": monteurs[0], "gepland_op": add_to_date(get_datetime(today()), hours=14)}).save(ignore_permissions=True)
	frappe.db.commit()
	frappe.clear_messages()
	uit["per_status"] = dict(frappe.db.sql("select status, count(*) from `tabWerkbon` group by status"))
	return uit
