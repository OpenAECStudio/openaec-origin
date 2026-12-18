"""Het demonstratiebedrijf, deel verkoop: twee jaar leads, verkoopkansen en offertes per werkmaatschappij.

De trechter zoals een verkoopafdeling hem ziet: aanvragen komen binnen via de website, een beurs, een bestaande klant
of een verwijzing (`Lead` met `utm_source`); een deel wordt een verkoopkans (`Opportunity`) met een fase, een kans en
een bedrag; een deel daarvan krijgt een offerte (`Quotation`). Oude offertes zijn gewonnen, verloren (met reden) of
verlopen; recente staan nog open. Bestaande klanten komen zonder lead direct als verkoopkans binnen.

Bedragen en aantallen passen bij het soort bedrijf (`TRECHTER`). Alles is verzonnen. Opnieuw draaien maakt niets
dubbel: een bedrijf dat al leads heeft, slaat het over.

    bench --site <site> execute openaec_bouw.demo_verkoop.maak
"""

import random

import frappe
from frappe.utils import add_days, add_months, getdate, today

from openaec_bouw import demo

MAANDEN = 24
# sleutel → (aanvragen per maand, bedrag van … tot, wat er verkocht wordt)
TRECHTER = {
	"bouw": (5, (60000, 2400000), ["Nieuwbouw {n} woningen", "Renovatie {n} woningen", "Verbouw kantoorpand", "Nieuwbouw bedrijfshal", "Uitbreiding school", "Aanbouw woonhuis", "Verduurzaming complex"]),
	"installatie": (8, (8000, 650000), ["Warmtepompen {n} woningen", "Klimaatinstallatie kantoor", "Onderhoudscontract installaties", "Zonnepanelen bedrijfshal", "Laadpalen parkeerterrein", "Ventilatie school"]),
	"advies": (6, (4000, 140000), ["Constructief ontwerp {n} woningen", "Bouwfysisch advies", "BIM-coördinatie", "Second opinion fundering", "Brandveiligheidsadvies"]),
	"sonderingen": (5, (1500, 38000), ["Sonderingen nieuwbouwlocatie", "Funderingsadvies", "Grondonderzoek bedrijventerrein", "Peilbuizen en monitoring"]),
	"hout": (10, (900, 65000), ["Levering vuren constructiehout", "Hardhout damwand FSC", "Eiken balken op maat", "Gevelbekleding lariks", "Plaatmateriaal project"]),
	"materieel": (6, (2500, 90000), ["Huur torenkraan {n} maanden", "Huur verreikers", "Steigerwerk project", "Huur bouwliften", "Keuring en onderhoud materieel"]),
}
BRONNEN = ("Existing Customer", "Reference", "Email", "Exhibition", "Advertisement", "Cold Calling", "Campaign", "Walk In")
BRON_GEWICHT = (18, 22, 20, 8, 10, 8, 8, 6)
VORMEN = ["{a} Vastgoed BV", "{a} Projectontwikkeling BV", "VvE {s} {p}", "Fam. {a}", "{a} Beheer BV", "Stichting {s}hof {p}", "{a} & Zn BV", "Bedrijvenpark {s} {p}"]
FASEN = ("Prospecting", "Qualification", "Needs Analysis", "Value Proposition", "Identifying Decision Makers", "Perception Analysis", "Proposal/Price Quote", "Negotiation/Review")
KANS_PER_FASE = (10, 15, 25, 35, 40, 50, 60, 75)
REDENEN = ("Prijs te hoog", "Gegund aan een concurrent", "Project uitgesteld door de klant", "Geen budget bij de klant", "Levertijd of planning past niet", "Klant kiest bouwteam met een ander")


def _redenen() -> None:
	for reden in REDENEN:
		if not frappe.db.exists("Opportunity Lost Reason", reden):
			frappe.get_doc({"doctype": "Opportunity Lost Reason", "lost_reason": reden}).insert(ignore_permissions=True)
		if not frappe.db.exists("Quotation Lost Reason", reden):
			frappe.get_doc({"doctype": "Quotation Lost Reason", "order_lost_reason": reden}).insert(ignore_permissions=True)


def _adviseur(bedrijf: str) -> str | None:
	"""Het hoofd van de verkoopafdeling (demo_afdelingen), anders de directeur."""
	if frappe.db.has_column("Department", "xyz_hoofd"):
		hoofd = frappe.db.get_value("Department", {"company": bedrijf, "xyz_soort": "Verkoop", "disabled": 0}, "xyz_hoofd")
		if hoofd:
			return hoofd
	return frappe.db.get_value("Employee", {"company": bedrijf, "status": "Active", "designation": "Directeur"}, "name")


def _zet_datum(doctype: str, naam: str, datum) -> None:
	frappe.db.set_value(doctype, naam, {"creation": f"{datum} 09:30:00", "modified": f"{datum} 16:00:00"}, update_modified=False)


def _bedrag(rng: random.Random, van: int, tot: int) -> float:
	# Veel kleine en weinig grote aanvragen.
	return round(van * (tot / van) ** (rng.random() ** 1.6), -2)


def _offerte(rng, b: dict, partij_soort: str, partij: str, kans, bedrag: float, datum, omschrijving: str, adviseur: str | None) -> frappe._dict:
	bedrijf = frappe._dict(name=b["naam"], sleutel=b["sleutel"])
	sjabloon, belasting = demo._sjabloon("Sales Taxes and Charges Template", bedrijf, "BTW 21%")
	doc = frappe.get_doc(
		{
			"doctype": "Quotation",
			"quotation_to": partij_soort,
			"party_name": partij,
			"company": b["naam"],
			"transaction_date": datum,
			"valid_till": add_days(datum, 60),
			"order_type": "Sales",
			"currency": "EUR",
			"conversion_rate": 1,
			"opportunity": kans,
			"xyz_adviseur": adviseur,
			"taxes_and_charges": sjabloon,
			"taxes": belasting,
			"items": [{"item_code": demo._artikel("Offertepost " + b["sleutel"]), "description": omschrijving, "qty": 1, "rate": bedrag}],
		}
	)
	doc.flags.ignore_mandatory = True
	doc.insert(ignore_permissions=True)
	doc.submit()
	return doc


def _bedrijf(rng: random.Random, b: dict, klanten: list, uit: dict) -> None:
	per_maand, (van, tot), soorten = TRECHTER[b["sleutel"]]
	adviseur = _adviseur(b["naam"])
	nu = getdate(today())
	begin = getdate(add_months(nu, -MAANDEN)).replace(day=1)
	for maand in range(MAANDEN + 1):
		eerste = add_months(begin, maand)
		# Wat seizoen: in de zomer en rond de jaarwisseling minder aanvragen, en groei door de jaren.
		seizoen = 0.7 if getdate(eerste).month in (7, 8, 12) else 1.0
		aantal = max(1, round(per_maand * seizoen * (0.85 + 0.3 * maand / MAANDEN) + rng.uniform(-1.5, 1.5)))
		for _i in range(aantal):
			datum = getdate(add_days(eerste, rng.randint(0, 27)))
			if datum > nu:
				continue
			leeftijd = (nu - datum).days
			bron = rng.choices(BRONNEN, weights=BRON_GEWICHT)[0]
			omschrijving = rng.choice(soorten).format(n=rng.choice((4, 6, 8, 12, 16, 24, 36)))
			plaats = rng.choice(demo.PLAATSEN)
			bedrag = _bedrag(rng, van, tot)
			frappe.db.savepoint("verkoop")
			try:
				# Een bestaande klant komt direct als verkoopkans binnen; de rest begint als lead.
				if bron == "Existing Customer" and klanten:
					partij_soort, partij = "Customer", rng.choice(klanten)
				else:
					vrouw = rng.random() < 0.35
					voornaam, achternaam = rng.choice(demo.VOORNAMEN_V if vrouw else demo.VOORNAMEN_M), rng.choice(demo.ACHTERNAMEN)
					organisatie = rng.choice(VORMEN).format(a=achternaam.split()[-1].capitalize(), s=rng.choice(demo.STRATEN), p=plaats)
					lead = frappe.get_doc(
						{
							"doctype": "Lead",
							"first_name": voornaam,
							"last_name": achternaam,
							"company_name": organisatie,
							"company": b["naam"],
							"city": plaats,
							"utm_source": bron if frappe.db.exists("UTM Source", bron) else None,
							"qualification_status": "Unqualified",
						}
					).insert(ignore_permissions=True)
					_zet_datum("Lead", lead.name, datum)
					uit["leads"] += 1
					partij_soort, partij = "Lead", lead.name
					# Niet elke lead wordt iets.
					if rng.random() > 0.5:
						status = "Open" if leeftijd < 30 else rng.choice(("Replied", "Interested", "Do Not Contact", "Do Not Contact"))
						frappe.db.set_value("Lead", lead.name, {"status": status, "qualification_status": "In Process" if status == "Interested" else "Unqualified"}, update_modified=False)
						continue
					frappe.db.set_value("Lead", lead.name, "qualification_status", "Qualified", update_modified=False)

				# De verkoopkans: hoe ouder, hoe verder in de trechter.
				fase = min(len(FASEN) - 1, leeftijd // 25 + rng.randint(0, 2))
				kans = frappe.get_doc(
					{
						"doctype": "Opportunity",
						"opportunity_from": partij_soort,
						"party_name": partij,
						"company": b["naam"],
						"transaction_date": add_days(datum, rng.randint(2, 14)) if partij_soort == "Lead" else datum,
						"opportunity_type": "Sales" if frappe.db.exists("Opportunity Type", "Sales") else None,
						"sales_stage": FASEN[fase],
						"probability": KANS_PER_FASE[fase],
						"opportunity_amount": bedrag,
						"currency": "EUR",
						"expected_closing": add_days(datum, rng.randint(45, 150)),
						"utm_source": bron if frappe.db.exists("UTM Source", bron) else None,
						"title": omschrijving,
					}
				)
				kans.flags.ignore_mandatory = True
				kans.insert(ignore_permissions=True)
				_zet_datum("Opportunity", kans.name, kans.transaction_date)
				uit["kansen"] += 1

				if leeftijd < 120 and fase < 5 and rng.random() > 0.45:
					continue  # nog in gesprek
				if leeftijd >= 120 and rng.random() < 0.25:
					# Verloren voor er een offerte kwam.
					kans.reload()
					kans.status = "Lost"
					kans.append("lost_reasons", {"lost_reason": rng.choice(REDENEN)})
					kans.save(ignore_permissions=True)
					continue

				offerte = _offerte(rng, b, partij_soort, partij, kans.name, round(bedrag * rng.uniform(0.92, 1.08), -2), min(getdate(add_days(kans.transaction_date, rng.randint(7, 35))), nu), omschrijving + f" {plaats}", adviseur)
				_zet_datum("Quotation", offerte.name, offerte.transaction_date)
				uit["offertes"] += 1
				if leeftijd < 90:
					frappe.db.set_value("Opportunity", kans.name, {"status": "Quotation", "sales_stage": "Proposal/Price Quote", "probability": 60}, update_modified=False)
					continue
				uitkomst = rng.choices(("gewonnen", "verloren", "verlopen"), weights=(34, 46, 20))[0]
				if uitkomst == "gewonnen":
					frappe.db.set_value("Quotation", offerte.name, "status", "Ordered", update_modified=False)
					frappe.db.set_value("Opportunity", kans.name, {"status": "Converted", "probability": 100, "sales_stage": "Negotiation/Review"}, update_modified=False)
					uit["gewonnen"] += 1
				elif uitkomst == "verloren":
					reden = rng.choice(REDENEN)
					offerte.reload()
					offerte.append("lost_reasons", {"lost_reason": reden})
					offerte.db_update_all()
					frappe.db.set_value("Quotation", offerte.name, {"status": "Lost", "order_lost_reason": reden}, update_modified=False)
					frappe.db.set_value("Opportunity", kans.name, {"status": "Lost", "probability": 0}, update_modified=False)
					uit["verloren"] += 1
				else:
					frappe.db.set_value("Quotation", offerte.name, "status", "Expired", update_modified=False)
					frappe.db.set_value("Opportunity", kans.name, {"status": "Closed", "probability": 0}, update_modified=False)
				if partij_soort == "Lead":
					frappe.db.set_value("Lead", partij, "status", {"gewonnen": "Converted", "verloren": "Lost Quotation"}.get(uitkomst, "Quotation"), update_modified=False)
			except Exception:
				frappe.db.rollback(save_point="verkoop")
				frappe.log_error(title=f"Demo verkoop {b['naam']}")
				uit["fouten"] += 1


def maak(zaad: int = 2026) -> dict:
	"""Twee jaar verkooptrechter bij de werkmaatschappijen van de groep."""
	frappe.only_for("System Manager")
	rng = random.Random(f"{zaad}-verkoop")
	_redenen()
	klanten = frappe.get_all("Customer", filters={"customer_name": ("in", [k[0] for k in demo.KLANTEN])}, pluck="name", order_by="name")
	uit = {k: 0 for k in ("leads", "kansen", "offertes", "gewonnen", "verloren", "fouten")}
	for b in demo.BEDRIJVEN:
		if b["sleutel"] not in TRECHTER or not frappe.db.exists("Company", b["naam"]):
			continue
		if frappe.db.exists("Lead", {"company": b["naam"]}):
			continue
		_bedrijf(rng, b, klanten, uit)
		frappe.db.commit()
	return uit
