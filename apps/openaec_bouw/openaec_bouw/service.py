"""Service en onderhoud: onderhoudscontracten, storingen en werkbonnen, en de installaties bij een klant.

Voor het installatiebedrijf en de onderhoudsdienst. De installaties zelf zijn de gebouwelementen van Vastgoed, op hun
plek; een plek heeft een klant (`xyz_klant` op `Location`) en een installatie weet daardoor van wie zij is.

- **Onderhoudscontract**: met een klant, voor een adres of gebouw. Per regel wat er terugkomt (een installatie, om de
  hoeveel maanden, en of de beurt een keuring is), de prijs per jaar, hoe er gefactureerd wordt en wat het contract
  dekt.
- **Werkbon**: één bezoek. Onderhoud, een storing, een inspectie of een installatie; met de monteur, de uren, het
  materiaal, de bevindingen en de handtekening van de klant. De monteur doet dat op zijn telefoon (`/werkbon`).
- **Terugkerend onderhoud** (`plan_onderhoud`, elke dag): een regel van een lopend contract die binnen dertig dagen
  aan de beurt is, krijgt een werkbon. Is de werkbon uitgevoerd, dan schuift de regel een termijn op.
- **Storing** (`meld_storing`): een werkbon met spoed; valt de plek onder een lopend contract, dan hangt hij daaraan
  en staat erbij wanneer er uiterlijk iemand moet zijn.
- **Afronden** (`rond_af`): de werkbon is uitgevoerd. Een keuring wordt een `Keuring` van de installatie; materiaal
  uit de bus wordt afgeboekt als het magazijn is gekozen en de module Voorraad en magazijn aan staat.
- **Factureren**: `factuur` zet een werkbon op een conceptfactuur (arbeid, voorrijkosten, materiaal; wat het contract
  dekt blijft eraf), en `factureer_contracten` zet elke periode de contractprijs klaar.
"""

import json

import frappe
from frappe import _
from frappe.utils import add_days, add_months, add_to_date, cint, flt, get_datetime, getdate, now_datetime, time_diff_in_hours, today

PAD = "klanten/service"
VOORUIT = 30  # zoveel dagen voor de beurt staat de werkbon klaar
OPEN = ("Open", "Gepland", "Onderweg")
TERMIJN = {"Jaarlijks": 12, "Per kwartaal": 3, "Per maand": 1}
# Wie werkbonnen uitvoert, en wie ze beheert.
MONTEUR = {"Maintenance User", "Maintenance Manager", "Employee", "Projects User", "System Manager"}
BEHEER = {"Maintenance Manager", "Sales Manager", "Projects Manager", "System Manager"}


def _eigen_medewerker() -> str | None:
	return frappe.db.get_value("Employee", {"user_id": frappe.session.user, "status": "Active"}, "name")


def _vereis(rollen: set[str]) -> None:
	if frappe.session.user == "Guest" or not rollen & set(frappe.get_roles()):
		frappe.throw(_("Je mag dit niet met werkbonnen."), frappe.PermissionError)


# --- de klant van een plek --------------------------------------------------------------------------------------


def klant_van(locatie: str | None) -> str | None:
	"""De klant van een plek: van de plek zelf, of van wat erboven ligt (de ruimte hoort bij het gebouw van de klant)."""
	if not frappe.db.has_column("Location", "xyz_klant"):
		return None
	gezien = set()
	while locatie and locatie not in gezien:
		gezien.add(locatie)
		rij = frappe.db.get_value("Location", locatie, ["xyz_klant", "parent_location"], as_dict=True)
		if not rij:
			return None
		if rij.xyz_klant:
			return rij.xyz_klant
		locatie = rij.parent_location
	return None


def vul_element(doc) -> None:
	"""Op een gebouwelement: de klant van de plek, en merk en artikelnummer uit het product van de groothandel."""
	doc.klant = klant_van(doc.locatie)
	if doc.get("product"):
		p = frappe.db.get_value("Voorraadproduct", doc.product, ["artikel", "merk", "artikelnummer_leverancier", "leverancier", "productnaam"], as_dict=True) or frappe._dict()
		doc.artikel = doc.artikel or p.artikel
		doc.merk = doc.merk or p.merk
		doc.artikelnummer = doc.artikelnummer or p.artikelnummer_leverancier
		doc.leverancier = doc.leverancier or p.leverancier
		doc.type_aanduiding = doc.type_aanduiding or p.productnaam


def plek_gewijzigd(doc, method=None) -> None:
	"""De klant van een plek is veranderd: de installaties eronder volgen."""
	if not frappe.db.has_column("Location", "xyz_klant") or not doc.has_value_changed("xyz_klant"):
		return
	onder = frappe.get_all("Location", filters={"lft": (">=", doc.lft), "rgt": ("<=", doc.rgt)}, pluck="name") if doc.get("lft") else [doc.name]
	for naam in frappe.get_all("Gebouwelement", filters={"locatie": ("in", onder or [doc.name])}, pluck="name"):
		frappe.db.set_value("Gebouwelement", naam, "klant", klant_van(frappe.db.get_value("Gebouwelement", naam, "locatie")), update_modified=False)


@frappe.whitelist()
def bij_klant(klant: str) -> dict:
	"""Wat er bij een klant hangt en loopt: de plekken, de installaties met hun keuring, de contracten en de open werkbonnen."""
	frappe.has_permission("Customer", "read", doc=klant, throw=True)
	plekken = frappe.get_all("Location", filters={"xyz_klant": klant}, fields=["name", "location_name", "xyz_straat_huisnummer as straat", "xyz_plaats as plaats"], order_by="location_name") if frappe.db.has_column("Location", "xyz_klant") else []
	return {
		"plekken": plekken,
		"installaties": frappe.get_all("Gebouwelement", filters={"klant": klant, "status": ("!=", "Vervangen")}, fields=["name", "naam", "soort", "locatie", "merk", "keuring_status", "keuring_tot"], order_by="locatie, naam", limit_page_length=200),
		"contracten": frappe.get_all("Onderhoudscontract", filters={"klant": klant, "status": ("!=", "Beëindigd")}, fields=["name", "titel", "status", "tot", "dekking"], order_by="van desc"),
		"werkbonnen": frappe.get_all("Werkbon", filters={"klant": klant, "status": ("in", OPEN)}, fields=["name", "soort", "status", "melding", "gepland_op", "monteur_naam", "spoed"], order_by="spoed desc, gepland_op"),
	}


# --- het contract -----------------------------------------------------------------------------------------------


def reken_contract(doc) -> None:
	if doc.tot and getdate(doc.tot) < getdate(doc.van):
		frappe.throw(_("Tot en met ligt voor van."))
	if doc.status == "Lopend" and doc.tot and getdate(doc.tot) < getdate(today()):
		doc.status = "Beëindigd"
	for r in doc.get("regels") or []:
		if cint(r.interval_maanden) <= 0:
			frappe.throw(_("Regel {0}: om de hoeveel maanden komt dit terug?").format(r.idx))
		# De eerste keer is bij het begin van het contract; daarna een termijn na de laatste keer.
		r.volgende = add_months(r.laatst, cint(r.interval_maanden)) if r.laatst else doc.van
	if doc.facturering != "Niet" and flt(doc.prijs_per_jaar) and not doc.volgende_factuur:
		doc.volgende_factuur = doc.van


def contract_voor(klant: str, locatie: str | None = None, element: str | None = None, op=None) -> str | None:
	"""Het lopende contract waar een werkbon onder valt: dat van de installatie, anders dat van de plek (of van wat
	erboven ligt), anders het enige contract van de klant zonder plek."""
	dag = getdate(op or today())
	lopend = [
		c for c in frappe.get_all("Onderhoudscontract", filters={"klant": klant, "status": "Lopend", "van": ("<=", dag)}, fields=["name", "locatie", "tot"], order_by="van desc")
		if not c.tot or getdate(c.tot) >= dag
	]
	if not lopend:
		return None
	if element:
		met = set(frappe.get_all("Onderhoudscontract Regel", filters={"element": element, "parent": ("in", [c.name for c in lopend])}, pluck="parent"))
		if met:
			return next(c.name for c in lopend if c.name in met)
		locatie = locatie or frappe.db.get_value("Gebouwelement", element, "locatie")
	plekken, gezien = [], set()
	while locatie and locatie not in gezien:
		gezien.add(locatie)
		plekken.append(locatie)
		locatie = frappe.db.get_value("Location", locatie, "parent_location")
	for plek in plekken:
		for c in lopend:
			if c.locatie == plek:
				return c.name
	zonder = [c.name for c in lopend if not c.locatie]
	return zonder[0] if len(zonder) == 1 else None


# --- de werkbon -------------------------------------------------------------------------------------------------


def reken_werkbon(doc) -> None:
	"""Bij het opslaan: de klant en het contract, wat het contract dekt, en de bedragen."""
	if doc.element and not doc.locatie:
		doc.locatie = frappe.db.get_value("Gebouwelement", doc.element, "locatie")
	if not doc.klant and doc.locatie:
		doc.klant = klant_van(doc.locatie)
	if doc.is_new() and not doc.contract and doc.klant:
		doc.contract = contract_voor(doc.klant, doc.locatie, doc.element)
	contract = frappe.db.get_value("Onderhoudscontract", doc.contract, ["klant", "bedrijf", "dekking", "responstijd_uren", "project"], as_dict=True) if doc.contract else None
	if contract:
		if contract.klant != doc.klant:
			frappe.throw(_("Het contract is van een andere klant."))
		doc.bedrijf = doc.bedrijf or contract.bedrijf
		doc.project = doc.project or contract.project
	doc.gemeld_op = doc.gemeld_op or now_datetime()
	if doc.soort == "Storing" and contract and cint(contract.responstijd_uren) and not doc.uiterlijk:
		doc.uiterlijk = add_to_date(get_datetime(doc.gemeld_op), hours=cint(contract.responstijd_uren))
	if doc.status == "Open" and doc.gepland_op and doc.monteur:
		doc.status = "Gepland"
	if doc.status == "Gepland" and not (doc.gepland_op and doc.monteur):
		doc.status = "Open"
	if doc.uitslag and not doc.keuringsoort:
		frappe.throw(_("Kies bij de uitslag welke keuring het is."))
	# Onderhoud valt altijd onder het contract; een storing als het contract storingen dekt.
	dekking = contract.dekking if contract else None
	doc.onder_contract = int(bool(contract) and (doc.soort in ("Onderhoud", "Inspectie") or (doc.soort == "Storing" and dekking != "Alleen onderhoud")))
	if not doc.onder_contract:
		inst = frappe.db.get_value("Bedrijfsinstellingen", doc.bedrijf, ["verkoop_uurtarief", "voorrijkosten"], as_dict=True) if doc.is_new() or doc.has_value_changed("bedrijf") else None
		if inst:
			doc.uurtarief = flt(doc.uurtarief) or flt(inst.verkoop_uurtarief)
			doc.voorrijkosten = flt(doc.voorrijkosten) or flt(inst.voorrijkosten)
	for m in doc.get("materiaal") or []:
		if m.artikel and not m.omschrijving:
			m.omschrijving = frappe.db.get_value("Item", m.artikel, "item_name")
		m.bedrag = flt(m.aantal) * flt(m.prijs)
	doc.arbeid_bedrag = 0 if doc.onder_contract else flt(doc.uren) * flt(doc.uurtarief)
	doc.materiaal_bedrag = 0 if (doc.onder_contract and dekking == "Alles inclusief") else sum(flt(m.bedrag) for m in doc.get("materiaal") or [])
	doc.totaal = doc.arbeid_bedrag + doc.materiaal_bedrag + (0 if doc.onder_contract else flt(doc.voorrijkosten))


def werkbon_weg(doc) -> None:
	if doc.status in ("Uitgevoerd", "Gefactureerd"):
		frappe.throw(_("Een uitgevoerde werkbon is niet te verwijderen."))
	if doc.contractregel:
		frappe.db.set_value("Onderhoudscontract Regel", {"name": doc.contractregel, "werkbon": doc.name}, "werkbon", None)


@frappe.whitelist(methods=["POST"])
def meld_storing(klant: str, melding: str, locatie: str | None = None, element: str | None = None, spoed: int | str = 1) -> dict:
	"""Leg een storing vast als werkbon. Valt de plek onder een lopend contract, dan staat erbij wanneer er uiterlijk
	iemand moet zijn."""
	frappe.has_permission("Werkbon", "create", throw=True)
	if not (melding or "").strip():
		frappe.throw(_("Zeg wat er aan de hand is."))
	bedrijf = None
	if element or locatie:
		from openaec_bouw import vastgoed

		bedrijf = vastgoed.bedrijf_van(locatie or frappe.db.get_value("Gebouwelement", element, "locatie"))
	doc = frappe.get_doc(
		{"doctype": "Werkbon", "soort": "Storing", "klant": klant, "melding": melding.strip(), "locatie": locatie, "element": element, "spoed": cint(spoed), "bedrijf": bedrijf or frappe.defaults.get_user_default("Company")}
	)
	doc.insert()
	return {"werkbon": doc.name, "contract": doc.contract, "uiterlijk": doc.uiterlijk, "onder_contract": bool(doc.onder_contract)}


def plan_onderhoud(op=None, vooruit: int = VOORUIT) -> int:
	"""Voor elke regel van een lopend contract die binnenkort aan de beurt is en nog geen werkbon heeft: een werkbon."""
	dag, gemaakt = getdate(op or today()), 0
	grens = add_days(dag, vooruit)
	for c in frappe.get_all("Onderhoudscontract", filters={"status": "Lopend", "van": ("<=", grens)}, pluck="name"):
		contract = frappe.get_doc("Onderhoudscontract", c)
		if contract.tot and getdate(contract.tot) < dag:
			frappe.db.set_value("Onderhoudscontract", c, "status", "Beëindigd")
			continue
		for r in contract.regels:
			if not r.volgende or getdate(r.volgende) > getdate(grens):
				continue
			if r.werkbon and frappe.db.get_value("Werkbon", r.werkbon, "status") in OPEN:
				continue
			bon = frappe.get_doc(
				{
					"doctype": "Werkbon",
					"soort": "Inspectie" if r.keuringsoort else "Onderhoud",
					"klant": contract.klant,
					"bedrijf": contract.bedrijf,
					"contract": contract.name,
					"contractregel": r.name,
					"locatie": contract.locatie,
					"element": r.element,
					"keuringsoort": r.keuringsoort,
					"melding": _("{0} (uiterlijk {1})").format(r.omschrijving, frappe.utils.formatdate(r.volgende)),
				}
			)
			bon.insert(ignore_permissions=True)
			frappe.db.set_value("Onderhoudscontract Regel", r.name, "werkbon", bon.name)
			gemaakt += 1
	return gemaakt


@frappe.whitelist(methods=["POST"])
def plan_nu() -> int:
	"""Met de hand: de werkbonnen van het terugkerende onderhoud klaarzetten."""
	_vereis(BEHEER)
	return plan_onderhoud()


# --- de monteur -------------------------------------------------------------------------------------------------


def _mijn_bon(naam: str):
	"""De werkbon, als de gebruiker hem mag uitvoeren: zijn eigen bon, een bon zonder monteur, of hij beheert ze."""
	_vereis(MONTEUR)
	doc = frappe.get_doc("Werkbon", naam)
	if not BEHEER & set(frappe.get_roles()) and doc.monteur and doc.monteur != _eigen_medewerker():
		frappe.throw(_("Deze werkbon is van een andere monteur."), frappe.PermissionError)
	return doc


def _kaart(b) -> dict:
	adres = frappe.db.get_value("Location", b.locatie, ["location_name", "xyz_straat_huisnummer", "xyz_postcode", "xyz_plaats"], as_dict=True) if b.locatie and frappe.db.has_column("Location", "xyz_plaats") else None
	return {
		**{k: b.get(k) for k in ("name", "soort", "status", "spoed", "klant", "melding", "gepland_op", "uiterlijk", "element", "locatie", "monteur", "monteur_naam", "onder_contract", "keuringsoort")},
		"klant_naam": frappe.db.get_value("Customer", b.klant, "customer_name"),
		"element_naam": frappe.db.get_value("Gebouwelement", b.element, "naam") if b.element else None,
		"plek": adres.location_name if adres else None,
		"adres": ", ".join(x for x in ((adres.xyz_straat_huisnummer, " ".join(x for x in (adres.xyz_postcode, adres.xyz_plaats) if x)) if adres else ()) if x),
	}


@frappe.whitelist()
def mijn() -> list[dict]:
	"""De werkbonnen van de monteur die nog open staan, en wat nog niemand heeft; spoed en wat het eerst gepland is bovenaan."""
	_vereis(MONTEUR)
	eigen = _eigen_medewerker()
	bonnen = frappe.get_all("Werkbon", filters={"status": ("in", OPEN)}, or_filters=[["monteur", "=", eigen or "-"], ["monteur", "is", "not set"]], fields=["*"], order_by="spoed desc, gepland_op asc, creation asc", limit_page_length=100)
	return [_kaart(b) for b in bonnen]


@frappe.whitelist(methods=["POST"])
def begin(naam: str) -> dict:
	"""De monteur is onderweg of begonnen. Een bon zonder monteur is daarmee van hem."""
	doc = _mijn_bon(naam)
	if doc.status not in OPEN:
		frappe.throw(_("Deze werkbon is al afgerond."))
	doc.monteur = doc.monteur or _eigen_medewerker()
	doc.begonnen_op = doc.begonnen_op or now_datetime()
	doc.status = "Onderweg"
	doc.save(ignore_permissions=True)
	return _kaart(doc)


def _boek_materiaal(doc) -> str | None:
	"""Boek het materiaal af uit de bus. Lukt dat niet, dan blijft de werkbon gewoon afgerond: kantoor ziet het."""
	from openaec_bouw import voorraad

	regels = [m for m in doc.materiaal if m.artikel and flt(m.aantal) > 0 and frappe.db.get_value("Item", m.artikel, "is_stock_item")]
	if not doc.magazijn or not regels or not voorraad.aan():
		return None
	try:
		se = frappe.get_doc(
			{
				"doctype": "Stock Entry", "stock_entry_type": "Material Issue", "purpose": "Material Issue", "company": doc.bedrijf, "project": doc.project, "xyz_uit_scanner": 1,
				"remarks": _("Materiaal van werkbon {0}").format(doc.name),
				"items": [{"item_code": m.artikel, "qty": flt(m.aantal), "s_warehouse": doc.magazijn, "project": doc.project} for m in regels],
			}
		)
		se.flags.ignore_permissions = True
		se.insert()
		voorraad._boek(se)
		return se.name
	except Exception:
		frappe.clear_messages()
		frappe.log_error(title="Werkbon: materiaal niet afgeboekt")
		return None


def _leg_keuring_vast(doc) -> str | None:
	if not (doc.keuringsoort and doc.uitslag and doc.element) or doc.keuring:
		return doc.keuring
	keuring = frappe.get_doc(
		{
			"doctype": "Keuring", "element": doc.element, "soort": doc.keuringsoort, "datum": getdate(doc.klaar_op or today()), "uitslag": doc.uitslag,
			"keurder": doc.monteur_naam or frappe.utils.get_fullname(frappe.session.user), "bevindingen": doc.bevindingen, "herstel": doc.vervolg or (doc.bevindingen if doc.uitslag == "Afgekeurd" else None),
		}
	)
	keuring.insert(ignore_permissions=True)
	return keuring.name


@frappe.whitelist(methods=["POST"])
def rond_af(naam: str, bevindingen: str | None = None, uren: float | str | None = None, opgelost: int | str = 1, materiaal: str | list | None = None, uitslag: str | None = None, vervolg: str | None = None, ondertekenaar: str | None = None, handtekening: str | None = None) -> dict:
	"""De werkbon is uitgevoerd: bevindingen, uren, materiaal, eventueel de uitslag van een keuring en de handtekening
	van de klant. De regel van het contract schuift een termijn op."""
	doc = _mijn_bon(naam)
	if doc.status not in OPEN:
		frappe.throw(_("Deze werkbon is al afgerond."))
	if not (bevindingen or doc.bevindingen or "").strip():
		frappe.throw(_("Schrijf op wat je hebt gedaan of gevonden."))
	nu = now_datetime()
	doc.monteur = doc.monteur or _eigen_medewerker()
	doc.begonnen_op = doc.begonnen_op or nu
	doc.klaar_op = nu
	# Zonder opgave: de tijd tussen beginnen en nu, op een kwartier, met een kwartier als minste.
	doc.uren = flt(uren) if uren not in (None, "") else max(round(time_diff_in_hours(nu, doc.begonnen_op) * 4) / 4, 0.25)
	doc.bevindingen = (bevindingen or doc.bevindingen).strip()
	doc.opgelost = cint(opgelost)
	doc.vervolg = (vervolg or "").strip() or doc.vervolg
	doc.uitslag = uitslag or doc.uitslag
	for m in (json.loads(materiaal) if isinstance(materiaal, str) else materiaal) or []:
		if (m.get("omschrijving") or m.get("artikel")) and flt(m.get("aantal")) > 0:
			doc.append("materiaal", {"artikel": m.get("artikel"), "omschrijving": m.get("omschrijving"), "aantal": flt(m.get("aantal")), "prijs": flt(m.get("prijs"))})
	if handtekening and str(handtekening).startswith("data:image/"):
		doc.handtekening, doc.ondertekenaar, doc.akkoord_op = handtekening, (ondertekenaar or "").strip() or None, nu
	doc.status = "Uitgevoerd"
	doc.save(ignore_permissions=True)
	keuring = _leg_keuring_vast(doc)
	if keuring and keuring != doc.keuring:
		doc.db_set("keuring", keuring)
	uitgifte = _boek_materiaal(doc)
	if doc.contractregel and frappe.db.exists("Onderhoudscontract Regel", doc.contractregel):
		regel = frappe.db.get_value("Onderhoudscontract Regel", doc.contractregel, ["interval_maanden"], as_dict=True)
		dag = getdate(nu)
		frappe.db.set_value("Onderhoudscontract Regel", doc.contractregel, {"laatst": dag, "volgende": add_months(dag, cint(regel.interval_maanden)), "werkbon": None})
	return {"werkbon": doc.name, "status": doc.status, "uren": doc.uren, "keuring": keuring, "uitgifte": uitgifte, "totaal": doc.totaal}


# --- factureren -------------------------------------------------------------------------------------------------


def _opbrengst(bedrijf: str) -> str:
	rekening = frappe.get_cached_value("Company", bedrijf, "default_income_account")
	if not rekening:
		frappe.throw(_("Het bedrijf heeft geen standaard opbrengstrekening."))
	return rekening


@frappe.whitelist(methods=["POST"])
def factuur(naam: str) -> str:
	"""Zet een uitgevoerde werkbon op een conceptfactuur: arbeid, voorrijkosten en materiaal, zonder wat het contract dekt."""
	frappe.has_permission("Sales Invoice", "create", throw=True)
	doc = frappe.get_doc("Werkbon", naam)
	if doc.status != "Uitgevoerd":
		frappe.throw(_("Alleen een uitgevoerde werkbon is te factureren."))
	if not flt(doc.totaal):
		frappe.throw(_("Op deze werkbon valt niets te factureren."))
	opbrengst, regels = _opbrengst(doc.bedrijf), []
	if flt(doc.arbeid_bedrag):
		regels.append({"item_name": _("Arbeid"), "description": _("Arbeid werkbon {0}: {1}").format(doc.name, doc.melding[:120]), "qty": doc.uren, "rate": doc.uurtarief, "income_account": opbrengst, "project": doc.project})
	if not doc.onder_contract and flt(doc.voorrijkosten):
		regels.append({"item_name": _("Voorrijkosten"), "description": _("Voorrijkosten"), "qty": 1, "rate": doc.voorrijkosten, "income_account": opbrengst, "project": doc.project})
	if flt(doc.materiaal_bedrag):
		for m in doc.materiaal:
			if not flt(m.bedrag):
				continue
			regel = {"description": m.omschrijving, "qty": m.aantal, "rate": m.prijs, "project": doc.project}
			regel.update({"item_code": m.artikel} if m.artikel else {"item_name": m.omschrijving[:140], "income_account": opbrengst})
			regels.append(regel)
	si = frappe.get_doc({"doctype": "Sales Invoice", "company": doc.bedrijf, "customer": doc.klant, "project": doc.project, "items": regels})
	si.run_method("set_missing_values")
	si.insert()
	doc.db_set({"status": "Gefactureerd", "verkoopfactuur": si.name})
	return si.name


def factureer_contracten(op=None) -> int:
	"""Voor elk lopend contract waarvan de factuurdatum is bereikt: een conceptfactuur voor de volgende periode."""
	dag, gemaakt = getdate(op or today()), 0
	for c in frappe.get_all("Onderhoudscontract", filters={"status": "Lopend", "facturering": ("in", list(TERMIJN)), "volgende_factuur": ("<=", dag), "prijs_per_jaar": (">", 0)}, pluck="name"):
		contract = frappe.get_doc("Onderhoudscontract", c)
		if contract.tot and getdate(contract.tot) < getdate(contract.volgende_factuur):
			continue
		maanden = TERMIJN[contract.facturering]
		tot = add_days(add_months(contract.volgende_factuur, maanden), -1)
		si = frappe.get_doc(
			{
				"doctype": "Sales Invoice", "company": contract.bedrijf, "customer": contract.klant, "project": contract.project,
				"items": [
					{
						"item_name": _("Onderhoudscontract"),
						"description": _("{0}, {1} tot en met {2}").format(contract.titel, frappe.utils.formatdate(contract.volgende_factuur), frappe.utils.formatdate(tot)),
						"qty": 1, "rate": flt(contract.prijs_per_jaar) * maanden / 12, "income_account": _opbrengst(contract.bedrijf), "project": contract.project,
					}
				],
			}
		)
		si.run_method("set_missing_values")
		si.insert(ignore_permissions=True)
		frappe.db.set_value("Onderhoudscontract", c, "volgende_factuur", add_months(contract.volgende_factuur, maanden))
		gemaakt += 1
	return gemaakt


def dagelijks() -> None:
	if frappe.db.table_exists("Werkbon"):
		plan_onderhoud()
		factureer_contracten()
