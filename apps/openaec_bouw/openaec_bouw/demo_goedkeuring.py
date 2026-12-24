"""Het demonstratiebedrijf, deel goedkeuringsstromen: wie tekent wat bij Noorderkade Bouw BV.

`demo_oplevering` zet de twee grenzen in de Bedrijfsinstellingen (één goedkeurder). Dit deel laat zien wat een bedrijf
daarna zelf instelt:

- **Inkoopfacturen**: de projectleider van het project, vanaf € 25.000 ook de budgethouder en vanaf € 100.000 ook de
  directie. Met vier ogen, een herinnering na drie dagen, en de budgethouder als terugval voor een project zonder
  projectleider met een account.
- **Offertes** vanaf € 50.000: het hoofd verkoop (de rol Sales Manager), en vanaf € 250.000 ook de directie.
- **Declaraties**: de leidinggevende van de medewerker, en vanaf € 500 ook de budgethouder. Met vier ogen.
- een **vervanging**: de budgethouder is deze week afwezig en de directie tekent voor hem;
- een twaalftal **conceptfacturen** in elk stadium: nog niet gevraagd, bij de projectleider, bij de budgethouder (of
  zijn vervanger), bij de directie, helemaal goedgekeurd en afgewezen.

De inkooporder heeft geen stroom en houdt dus de grenzen uit de Bedrijfsinstellingen. Alles is verzonnen; de adressen
bestaan niet (`noorderkade.example`).

    bench --site <site> execute openaec_bouw.demo_goedkeuring.maak
"""

import frappe
from frappe.utils import add_days, today

from openaec_bouw import bedrijfsinstellingen, demo, demo_oplevering, goedkeuring

DOMEIN = demo_oplevering.DOMEIN
DIRECTIE = (f"directie@{DOMEIN}", "Directie", "Noorderkade")
GRENS_BUDGETHOUDER, GRENS_DIRECTIE = 25000, 100000
FACTUREN, OFFERTES, DECLARATIES = "Inkoopfacturen: projectleider, budgethouder, directie", "Offertes vanaf € 50.000", "Declaraties: leidinggevende en budgethouder"
REDENEN = ("De hoeveelheden kloppen niet met de afgetekende weekstaten; graag een nieuwe factuur.", "Het meerwerk op deze factuur is niet opgedragen.")


def _stromen(bedrijf: str, budgethouder: str, directie: str) -> dict:
	"""De drie stromen; een stroom die er al staat (op titel), blijft zoals hij is."""
	G = goedkeuring
	wat = {
		FACTUREN: {"soort": "Purchase Invoice", "vier_ogen": 1, "herinnering_dagen": 3, "terugval": budgethouder, "stappen": [
			{"omschrijving": "Projectleider", "wie": G.PROJECTLEIDER},
			{"omschrijving": "Budgethouder", "wie": G.BUDGETHOUDER, "vanaf_bedrag": GRENS_BUDGETHOUDER},
			{"omschrijving": "Directie", "wie": G.VAST, "gebruiker": directie, "vanaf_bedrag": GRENS_DIRECTIE}]},
		OFFERTES: {"soort": "Quotation", "bedrag_vanaf": 50000, "herinnering_dagen": 2, "stappen": [
			{"omschrijving": "Hoofd verkoop", "wie": G.ROL, "rol": "Sales Manager"},
			{"omschrijving": "Directie", "wie": G.VAST, "gebruiker": directie, "vanaf_bedrag": 250000}]},
		DECLARATIES: {"soort": "Expense Claim", "vier_ogen": 1, "herinnering_dagen": 5, "terugval": budgethouder, "stappen": [
			{"omschrijving": "Leidinggevende", "wie": G.LEIDINGGEVENDE},
			{"omschrijving": "Budgethouder", "wie": G.BUDGETHOUDER, "vanaf_bedrag": 500}]},
	}
	uit = {}
	for titel, velden in wat.items():
		naam = frappe.db.get_value("Goedkeuringsstroom", {"bedrijf": bedrijf, "titel": titel}, "name")
		if not naam and frappe.db.exists("DocType", velden["soort"]):
			naam = frappe.get_doc({"doctype": "Goedkeuringsstroom", "titel": titel, "bedrijf": bedrijf, "actief": 1, **velden}).insert(ignore_permissions=True).name
		uit[titel] = naam
	return uit


def _facturen(bedrijf: str, stroom: str) -> dict:
	"""Zet de conceptfacturen van het bedrijf onder de stroom en breng er twaalf in een ander stadium."""
	uit = {"herbeoordeeld": 0, "facturen": 0}
	if frappe.db.exists("Goedkeuringsbesluit", {"stroom": stroom, "besluit": goedkeuring.GEVRAAGD}):
		return uit | {"bestond_al": True}
	# Wat onder de grenzen van de Bedrijfsinstellingen al gevraagd of beoordeeld was, begint onder de stroom opnieuw.
	for naam in frappe.get_all("Purchase Invoice", filters={"company": bedrijf, "docstatus": 0, "xyz_akkoord_status": ("in", (goedkeuring.NODIG, goedkeuring.WACHT, goedkeuring.GOED, goedkeuring.AF)), "xyz_akkoord_stroom": ("is", "not set")}, pluck="name"):
		doc = frappe.get_doc("Purchase Invoice", naam)
		goedkeuring.beoordeel(doc)
		goedkeuring._bewaar(doc)
		uit["herbeoordeeld"] += 1
	met_leider = frappe.db.sql_list(
		"""select p.name from `tabProject` p join `tabEmployee` e on e.name = p.xyz_projectleider join `tabUser` u on u.name = e.user_id where p.company = %s and u.enabled = 1""", bedrijf)
	basis = {"company": bedrijf, "docstatus": 0, "is_return": 0, "project": ("in", met_leider or [""]), "xyz_akkoord_stroom": stroom}
	groot = frappe.get_all("Purchase Invoice", filters={**basis, "base_net_total": (">=", GRENS_BUDGETHOUDER)}, pluck="name", order_by="base_net_total desc, name", limit=6)
	klein = frappe.get_all("Purchase Invoice", filters={**basis, "base_net_total": ("<", GRENS_BUDGETHOUDER)}, pluck="name", order_by="posting_date desc, name desc", limit=6)
	# Per factuur: hoeveel stappen er getekend worden, en of de laatste een afwijzing is. Een grote factuur heeft twee
	# of drie stappen, een kleine één.
	plan = [(n, k) for n, k in zip(groot, ((0, False), (1, False), (1, False), (2, False), (9, False), (2, True)))] + [(n, k) for n, k in zip(klein, ((None, False), (0, False), (0, False), (9, False), (9, False), (1, True)))]
	for naam, (stappen, afwijzen) in plan:
		if stappen is None:
			continue  # blijft op Akkoord nodig: nog niet gevraagd
		goedkeuring.vraag("Purchase Invoice", naam)
		uit["facturen"] += 1
		for nr in range(stappen):
			doc = frappe.get_doc("Purchase Invoice", naam)
			if doc.xyz_akkoord_status != goedkeuring.WACHT:
				break
			r = goedkeuring.regel(doc)
			wie = goedkeuring.tekenaars(doc, r.stroom, goedkeuring._huidige(doc, r))
			if not wie:
				break
			laatste = nr == stappen - 1
			# Wie voor een ander tekent (de vervanger), komt eerst: zo staat ook dat in het spoor.
			frappe.set_user(next((u for u, namens in wie.items() if namens), next(iter(wie))))
			try:
				if afwijzen and laatste:
					goedkeuring.keur("Purchase Invoice", naam, 0, REDENEN[uit["facturen"] % len(REDENEN)])
				else:
					goedkeuring.keur("Purchase Invoice", naam)
			finally:
				frappe.set_user("Administrator")
	return uit


def maak() -> dict:
	"""De goedkeuringsstromen van de aannemer van het demonstratiebedrijf, een vervanging en facturen in elk stadium.
	Herhaalbaar."""
	frappe.only_for("System Manager")
	# De teksten in het spoor en de reacties worden bewaard zoals ze geschreven zijn: schrijf ze in de brontaal.
	frappe.local.lang = "nl"
	bedrijf = next((b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "bouw" and frappe.db.exists("Company", b["naam"])), None)
	if not bedrijf:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	goedkeuring.na_migratie()
	bedrijfsinstellingen.voor(bedrijf)
	budgethouder = frappe.db.get_value("Bedrijfsinstellingen", bedrijf, "inkoop_budgethouder")
	if not budgethouder:
		budgethouder = demo_oplevering._gebruiker(*demo_oplevering.BUDGETHOUDER, ["Accounts Manager", "Purchase Manager"])
		frappe.db.set_value("Bedrijfsinstellingen", bedrijf, "inkoop_budgethouder", budgethouder)
	directie = demo_oplevering._gebruiker(*DIRECTIE, ["Accounts Manager", "Sales Manager", "Projects Manager"])
	stromen = _stromen(bedrijf, budgethouder, directie)
	uit = {"stromen": sum(bool(n) for n in stromen.values())}
	if not frappe.db.exists("Vervanging", {"gebruiker": budgethouder, "vervanger": directie}):
		frappe.get_doc({"doctype": "Vervanging", "gebruiker": budgethouder, "vervanger": directie, "afwezig_van": add_days(today(), -2), "afwezig_tot": add_days(today(), 5), "reden": "Vakantie"}).insert(ignore_permissions=True)
		uit["vervanging"] = 1
	uit.update(_facturen(bedrijf, stromen[FACTUREN]))
	frappe.db.commit()
	frappe.clear_messages()
	return uit
