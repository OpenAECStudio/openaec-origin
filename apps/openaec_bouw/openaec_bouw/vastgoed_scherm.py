"""Het werkscherm Vastgoed (`/desk/vastgoed`): wat de kaart, de locatie in 3D en het gebouw van binnen nodig hebben.

- `kaart`: de locaties en gebouwen met hun ligging, voor de kaart van Nederland;
- `gebouw`: de vormen uit het IFC-model van een gebouw (`ifc_vorm`), met de plekken en elementen uit ERPNext erbij;
- `omgeving`: de panden rond een locatie uit 3D BAG, als grijze blokken;
- `waar`: bij een plek of element de locatie en het gebouw, om er vanuit een formulier heen te springen.

Elk ding in het model en zijn record in ERPNext vinden elkaar op `GlobalId`.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt

from openaec_bouw import ifc, ifc_vorm, vastgoed

BAG = "https://api.3dbag.nl/collections/pand/items"
STRAAL = 150  # meter rond de locatie
MAX_PANDEN = 300
WEEK = 7 * 24 * 3600


@frappe.whitelist()
def kaart() -> dict:
	"""De locaties met hun gebouwen. Een gebouw dat niet onder een locatie hangt, is zijn eigen punt op de kaart."""
	velden = vastgoed.plekvelden(
		"name", "korte_naam", "soort_locatie", "parent_location", "bedrijf", "vestiging", "latitude", "longitude", "rd_x", "rd_y",
		"straat_huisnummer", "postcode", "plaats", "eigendom", "bouwjaar", "gebruiksfunctie", "energielabel", "bvo", "conditie", "model", "aantal_bouwlagen",
	)
	plekken = frappe.get_list("Location", filters=vastgoed._p({"soort_locatie": ("in", ["Locatie", "Gebouw"])}), fields=velden, order_by="name", limit_page_length=0)
	aantal: dict[str, int] = {}
	if frappe.has_permission("Gebouwelement", "read"):
		for g in frappe.get_all("Gebouwelement", filters={"status": ("!=", "Niet meer in het model")}, pluck="gebouw"):
			aantal[g] = aantal.get(g, 0) + 1
	locaties = {p.name: dict(p, gebouwen=[]) for p in plekken if p.soort_locatie == "Locatie"}
	for p in plekken:
		if p.soort_locatie != "Gebouw":
			continue
		p = dict(p, elementen=aantal.get(p.name, 0))
		if p["parent_location"] in locaties:
			locaties[p["parent_location"]]["gebouwen"].append(p)
		else:
			locaties[p["name"]] = dict(p, gebouwen=[p])
	uit = []
	for loc in locaties.values():
		# Zonder eigen ligging: die van het eerste gebouw dat er een heeft.
		if not (loc.get("latitude") and loc.get("longitude")):
			bron = next((g for g in loc["gebouwen"] if g.get("latitude") and g.get("longitude")), None)
			if bron:
				loc.update(latitude=bron["latitude"], longitude=bron["longitude"], rd_x=bron.get("rd_x"), rd_y=bron.get("rd_y"))
		if loc.get("latitude") and loc.get("longitude") and not loc.get("rd_x"):
			loc["rd_x"], loc["rd_y"] = ifc.wgs_naar_rd(flt(loc["latitude"]), flt(loc["longitude"]))
		uit.append(loc)
	return {"locaties": uit, "zonder_ligging": sum(1 for loc in uit if not loc.get("latitude")), "werken": werken()}


def werken() -> list[dict]:
	"""De lopende projecten met een plek die een ligging heeft; voor de laag Werken op de kaart."""
	if not frappe.db.has_column("Project", "xyz_locatie") or not frappe.has_permission("Project", "read"):
		return []
	projecten = frappe.get_list("Project", filters={"status": "Open", "xyz_locatie": ("is", "set")}, fields=["name", "project_name", "company", "xyz_locatie", "percent_complete", "expected_end_date"], limit_page_length=0)
	plekken = {
		p.name: p
		for p in frappe.get_all("Location", filters={"name": ("in", [p.xyz_locatie for p in projecten] or [""]), "latitude": ("is", "set")}, fields=vastgoed.plekvelden("name", "latitude", "longitude", "straat_huisnummer", "plaats"))
	}
	return [
		{"project": p.name, "titel": p.project_name, "bedrijf": p.company, "voortgang": flt(p.percent_complete), "gereed": p.expected_end_date, **{k: plekken[p.xyz_locatie][k] for k in ("latitude", "longitude", "straat_huisnummer", "plaats")}}
		for p in projecten
		if p.xyz_locatie in plekken
	]


@frappe.whitelist()
def gebouw(gebouw: str) -> dict:
	"""Een gebouw voor de 3D-weergave: de vormen uit het model, en de bouwlagen, ruimten en elementen uit ERPNext."""
	frappe.has_permission("Location", "read", gebouw, throw=True)
	doc = frappe.db.get_value("Location", gebouw, vastgoed.plekvelden("name", "korte_naam", "soort_locatie", "model", "rd_x", "rd_y", "latitude", "longitude", "lft", "rgt"), as_dict=True)
	if not doc or doc.soort_locatie != "Gebouw":
		frappe.throw(_("{0} is geen gebouw.").format(gebouw))
	plekken = frappe.get_all(
		"Location",
		filters={"lft": (">", doc.lft), "rgt": ("<", doc.rgt)},
		fields=vastgoed.plekvelden("name", "korte_naam", "soort_locatie", "parent_location", "ifc_globalid", "locatiecode", "ruimtefunctie", "zone", "nvo", "hoogte", "bezetting", "gewenste_temperatuur", "peil", "conditie", "niet_in_model"),
		order_by="lft",
	)
	elementen = []
	if frappe.has_permission("Gebouwelement", "read"):
		elementen = frappe.get_all(
			"Gebouwelement",
			filters={"gebouw": gebouw},
			fields=["name", "naam", "soort", "status", "locatie", "nlsfb", "merk", "type_aanduiding", "conditie", "vervangen_in", "garantie_tot", "ifc_globalid"],
			order_by="soort, naam",
		)
	uit = {"gebouw": doc.name, "plekken": plekken, "elementen": elementen, "vorm": None, "rd": None}
	if doc.model:
		try:
			uit["vorm"] = _vorm(doc.model)
		except ValueError as fout:
			uit["fout"] = str(fout)
	kaart = (uit["vorm"] or {}).get("kaart")
	if kaart and "28992" in (kaart.get("crs") or "") and kaart.get("x") and kaart.get("y"):
		uit["rd"] = {"x": flt(kaart["x"]), "y": flt(kaart["y"]), "as_x": flt(kaart["as_x"]), "as_y": flt(kaart["as_y"])}
	else:
		x, y = (doc.rd_x, doc.rd_y) if doc.rd_x and doc.rd_y else (ifc.wgs_naar_rd(flt(doc.latitude), flt(doc.longitude)) if doc.latitude and doc.longitude else (None, None))
		uit["rd"] = {"x": x, "y": y, "as_x": 1.0, "as_y": 0.0} if x else None
	return uit


def _vorm(bestand: str) -> dict:
	"""De vormen van een modelbestand; bewaard tot het bestand verandert."""
	wijziging = frappe.db.get_value("File", {"file_url": bestand}, ["name", "modified"])
	sleutel = f"openaec_bouw:vorm:{wijziging[0]}:{wijziging[1]}" if wijziging else None
	uit = frappe.cache.get_value(sleutel) if sleutel else None
	if uit is None:
		uit = ifc_vorm.vormen(vastgoed._inhoud(bestand))
		if sleutel:
			frappe.cache.set_value(sleutel, uit, expires_in_sec=WEEK)
	return uit


@frappe.whitelist()
def omgeving(locatie: str, straal: int = STRAAL) -> dict:
	"""De panden rond een locatie uit 3D BAG (blokken, LoD 1.2), in meters ten opzichte van de locatie. Lukt het
	ophalen niet, dan een lege lijst met de reden: het scherm werkt ook zonder omgeving."""
	frappe.has_permission("Location", "read", locatie, throw=True)
	doc = frappe.db.get_value("Location", locatie, vastgoed.plekvelden("rd_x", "rd_y", "latitude", "longitude"), as_dict=True)
	x, y = (doc.rd_x, doc.rd_y) if doc and doc.rd_x and doc.rd_y else (ifc.wgs_naar_rd(flt(doc.latitude), flt(doc.longitude)) if doc and doc.latitude and doc.longitude else (None, None))
	if not x:
		return {"panden": [], "fout": _("Deze locatie heeft geen coördinaten.")}
	straal = min(max(cint(straal) or STRAAL, 50), 400)
	sleutel = f"openaec_bouw:3dbag:{round(x)}:{round(y)}:{straal}"
	uit = frappe.cache.get_value(sleutel)
	if uit is None:
		try:
			uit = {"panden": _haal_panden(x, y, straal), "x": x, "y": y, "straal": straal}
		except Exception as fout:
			frappe.log_error(title="3D BAG ophalen mislukt")
			return {"panden": [], "fout": _("De omgeving (3D BAG) kon niet worden opgehaald: {0}").format(str(fout)[:120])}
		frappe.cache.set_value(sleutel, uit, expires_in_sec=WEEK)
	return uit


def _haal_panden(x: float, y: float, straal: int) -> list[dict]:
	import requests

	url, vragen, panden = BAG, {"bbox": f"{x - straal:.0f},{y - straal:.0f},{x + straal:.0f},{y + straal:.0f}", "limit": 100}, []
	for _pagina in range(4):
		antwoord = requests.get(url, params=vragen, timeout=20, headers={"Accept": "application/city+json"})
		antwoord.raise_for_status()
		gegevens = antwoord.json()
		panden.extend(bag_panden(gegevens, x, y))
		url, vragen = next((link["href"] for link in gegevens.get("links", []) if link.get("rel") == "next"), None), None
		if not url or len(panden) >= MAX_PANDEN:
			break
	return panden[:MAX_PANDEN]


def bag_panden(gegevens: dict, x0: float, y0: float) -> list[dict]:
	"""Van een antwoord van 3D BAG (CityJSON) per pand een net van driehoeken: de blokvorm (LoD 1.2), met het maaiveld
	op nul en x en y ten opzichte van (x0, y0)."""
	transform = (gegevens.get("metadata") or {}).get("transform") or {}
	schaal, schuif = transform.get("scale") or [1, 1, 1], transform.get("translate") or [0, 0, 0]
	uit = []
	for pand in gegevens.get("features") or []:
		dingen = pand.get("CityObjects") or {}
		hoofd = next((d for d in dingen.values() if d.get("type") == "Building"), {})
		kenmerken = hoofd.get("attributes") or {}
		maaiveld = flt(kenmerken.get("b3_h_maaiveld"))
		hoekpunten = [(v[0] * schaal[0] + schuif[0] - x0, v[1] * schaal[1] + schuif[1] - y0, v[2] * schaal[2] + schuif[2] - maaiveld) for v in pand.get("vertices") or []]
		punten, hoeken = [], []
		for deel in dingen.values():
			vorm = next((g for g in deel.get("geometry") or [] if g.get("type") == "Solid" and str(g.get("lod")) == "1.2"), None)
			for schil in (vorm or {}).get("boundaries") or []:
				for vlak in schil:
					rand = [hoekpunten[i] for i in (vlak[0] if vlak else []) if 0 <= i < len(hoekpunten)]
					basis = len(punten)
					punten.extend(rand)
					hoeken.extend((basis + a, basis + b, basis + c) for a, b, c in ifc_vorm.vlak(rand))
		if hoeken:
			uit.append({
				"id": pand.get("id") or "",
				"bouwjaar": kenmerken.get("oorspronkelijkbouwjaar"),
				"p": [round(c, 2) for p in punten for c in p],
				"i": [i for h in hoeken for i in h],
			})
	return uit


@frappe.whitelist()
def waar(doctype: str, naam: str) -> dict:
	"""Bij een plek of een element: de locatie, het gebouw en het ding zelf, zoals het werkscherm ze nodig heeft."""
	if doctype not in ("Location", "Gebouwelement"):
		frappe.throw(_("Alleen een plek of een gebouwelement staat in het werkscherm."))
	frappe.has_permission(doctype, "read", naam, throw=True)
	plek = naam if doctype == "Location" else frappe.db.get_value("Gebouwelement", naam, "locatie")
	keten = list(vastgoed._omhoog(plek))
	pand = next((r.name for r in keten if r.soort_locatie == "Gebouw"), None)
	locatie = next((r.name for r in keten if r.soort_locatie == "Locatie"), None) or pand
	binnen = next((r.name for r in keten if r.soort_locatie in ("Bouwlaag", "Ruimte")), None)
	return {"locatie": locatie, "gebouw": pand, "plek": binnen, "element": naam if doctype == "Gebouwelement" else None}
