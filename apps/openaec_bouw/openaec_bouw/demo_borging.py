"""Het demonstratiebedrijf, deel kwaliteitsborging: een borgingsplan per lopend werk van de aannemer.

    bench --site <site> execute openaec_bouw.demo_borging.maak

Per werk: het plan bij de bouwmelding (uit `demo_vergunningen`), de kwaliteitsborger en een toegelaten instrument, een
steekproef van referentiewoningen, de risico's en momenten uit de bibliotheek. Wat voor vandaag gepland stond, is
uitgevoerd met bewijs (foto's als beschrijving, metingen met een waarde); één moment is afgekeurd en werd een
afwijking, een andere afwijking is hersteld. Het eerste werk heeft een klein IFCX-model (door dit script gemaakt) met
de borgingslaag erover, de dossiers en een leeslink voor de borger.

Alles is verzonnen. Opnieuw draaien maakt niets dubbel.
"""

import json
import random
import uuid

import frappe
from frappe.utils import add_days, getdate, today

from openaec_bouw import borging, demo, demo_vergunningen, profiel

INSTRUMENTEN = ["WKI 4.4", "KiK 2.3.1", "SWK VKB 2022-1.3"]
TYPES = ["A", "B", "C"]
METINGEN = {"Dekking": ("mm", 30, 35), "Dikte isolatie": ("mm", 160, 200), "Hoogte hekwerk": ("m", 1.0, 1.1),
	"Optrede": ("mm", 185, 188), "qv10": ("dm³/s·m²", 0.25, 0.4), "Doorgang": ("mm", 850, 930)}


def _blok(x0, y0, z0, x1, y1, z1) -> dict:
	"""Een blok als IFCX-mesh: acht hoeken, twaalf driehoeken."""
	p = [[x, y, z] for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
	vlakken = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
	return {"points": p, "faceVertexIndices": [n for a, b, c, d in vlakken for n in (a, b, c, a, c, d)]}


def _model(naam: str, aantal: int) -> str:
	"""Een klein IFCX-model van het werk: per woning (6 bij 9 meter, twee lagen) palen, poeren, vloeren, wanden,
	kozijnen, een voordeur, een dak, een trap en een hekwerk, als eenvoudige blokken."""
	ns = uuid.uuid5(uuid.NAMESPACE_URL, f"openaec-demo-{naam}")
	data, kinderen = [], {}

	def knoop(sleutel, klasse, label, vorm):
		pad = str(uuid.uuid5(ns, sleutel))
		data.append({"path": pad, "attributes": {"bsi::ifc::class": {"code": klasse, "uri": f"https://identifier.buildingsmart.org/uri/buildingsmart/ifc/4.3/class/{klasse}"},
			"bsi::ifc::prop::Name": label, "usd::usdgeom::mesh": vorm}})
		kinderen[sleutel] = pad

	for i in range(aantal):
		x = i * 6.4  # de woningen naast elkaar, met de dikte van een wand ertussen
		w = f"woning {i + 1}"
		for j, (px, py) in enumerate(((0.3, 0.3), (5.7, 0.3), (0.3, 8.7), (5.7, 8.7)), start=1):
			knoop(f"{i}-paal-{j}", "IfcPile", f"Paal {j} {w}", _blok(x + px - 0.15, py - 0.15, -12, x + px + 0.15, py + 0.15, -0.6))
		knoop(f"{i}-poer-1", "IfcFooting", f"Funderingsbalk voor {w}", _blok(x, 0, -0.6, x + 6, 0.6, 0))
		knoop(f"{i}-poer-2", "IfcFooting", f"Funderingsbalk achter {w}", _blok(x, 8.4, -0.6, x + 6, 9, 0))
		knoop(f"{i}-vloer-1", "IfcSlab", f"Begane-grondvloer {w}", _blok(x, 0, 0, x + 6, 9, 0.3))
		knoop(f"{i}-vloer-2", "IfcSlab", f"Verdiepingsvloer {w}", _blok(x + 0.3, 0.3, 2.8, x + 5.7, 8.7, 3.1))
		for j, b in enumerate(((x, 0, 0.3, x + 6, 0.3, 5.6), (x, 8.7, 0.3, x + 6, 9, 5.6), (x, 0.3, 0.3, x + 0.3, 8.7, 5.6), (x + 5.7, 0.3, 0.3, x + 6, 8.7, 5.6)), start=1):
			knoop(f"{i}-wand-{j}", "IfcWall", f"Wand {j} {w}", _blok(*b))
		for j, (wx, wz) in enumerate(((1.0, 0.9), (3.6, 0.9), (1.5, 3.6)), start=1):
			knoop(f"{i}-kozijn-{j}", "IfcWindow", f"Kozijn {j} {w}", _blok(x + wx, -0.05, wz, x + wx + 1.4, 0.35, wz + 1.4))
		knoop(f"{i}-deur", "IfcDoor", f"Voordeur {w}", _blok(x + 4.6, -0.05, 0.3, x + 5.5, 0.35, 2.6))
		knoop(f"{i}-dak", "IfcRoof", f"Dak {w}", _blok(x - 0.1, -0.1, 5.6, x + 6.1, 9.1, 5.9))
		knoop(f"{i}-trap", "IfcStair", f"Trap {w}", _blok(x + 4.2, 5.0, 0.3, x + 5.2, 8.0, 2.8))
		knoop(f"{i}-hekwerk", "IfcRailing", f"Hekwerk trapgat {w}", _blok(x + 4.1, 4.9, 3.1, x + 5.3, 5.0, 4.1))
	gebouw = str(uuid.uuid5(ns, "gebouw"))
	data.append({"path": gebouw, "attributes": {"bsi::ifc::class": {"code": "IfcBuilding", "uri": "https://identifier.buildingsmart.org/uri/buildingsmart/ifc/4.3/class/IfcBuilding"},
		"bsi::ifc::prop::Name": naam}, "children": kinderen})
	return json.dumps({"header": {"id": f"urn:uuid:{ns}", "ifcxVersion": "ifcx_alpha", "dataVersion": "1.0.0", "author": "OpenAEC demo", "timestamp": f"{today()}T08:00:00Z"},
		"imports": [{"uri": "https://ifcx.dev/@standards.buildingsmart.org/ifc/core/ifc@v5a.ifcx"}, {"uri": "https://ifcx.dev/@standards.buildingsmart.org/ifc/core/prop@v5a.ifcx"},
			{"uri": "https://ifcx.dev/@openusd.org/usd@v1.ifcx"}], "schemas": {}, "data": data})


def _bewijs(rng, m) -> list[dict]:
	uit = []
	for i in range(max(1, m.aantal_bewijs or 1)):
		if "meting" in (m.bewijs or "").lower() and i == 0:
			wat = next((k for k in METINGEN if k.lower().split()[0] in m.omschrijving.lower()), rng.choice(list(METINGEN)))
			eenheid, laag, hoog = METINGEN[wat]
			uit.append({"soort": "Meting", "omschrijving": wat, "meetwaarde": round(rng.uniform(laag, hoog), 2), "eenheid": eenheid, "eis": m.eis, "voldoet": "Ja"})
		elif m.bewijs == "Document":
			uit.append({"soort": "Document", "omschrijving": f"{m.omschrijving} (rapport)", "voldoet": "Ja"})
		else:
			uit.append({"soort": "Foto", "omschrijving": f"Foto {i + 1}: {m.omschrijving.lower()}", "voldoet": "Ja"})
	for w in uit:
		w.update(breedte=round(52.5 + rng.random() * 0.1, 6), lengte=round(6.0 + rng.random() * 0.2, 6))
	return uit


def _voortgang(rng, plan, medewerkers) -> None:
	vandaag = getdate(today())
	afgekeurd = False
	for naam in frappe.get_all("Borgingsmoment", filters={"plan": plan.name}, pluck="name", order_by="gepland asc"):
		m = frappe.get_doc("Borgingsmoment", naam)
		m.medewerker = rng.choice(medewerkers) if medewerkers else None
		if not m.gepland or getdate(m.gepland) > vandaag:
			m.save()
			continue
		if getdate(m.gepland) > add_days(vandaag, -7) and rng.random() < 0.5:
			m.save()  # net gepland, nog niet gedaan: te laat in de stand
			continue
		m.update({"status": "Uitgevoerd", "uitgevoerd": m.gepland})
		for w in _bewijs(rng, m):
			m.append("waarnemingen", w)
		if not afgekeurd and m.bouwdeel == "Vloeren" and m.bewijs != "Document":
			m.waarnemingen[0].voldoet = "Nee"
			m.status, afgekeurd = "Afgekeurd", True
		elif m.stoppunt or rng.random() < 0.6:
			m.update({"akkoord_borger": 1, "akkoord_op": add_days(m.gepland, 1)})
		m.save()
	# Een eerdere afwijking van de borger, inmiddels hersteld.
	if not frappe.db.exists("Borgingsafwijking", {"plan": plan.name, "gemeld_door": "Kwaliteitsborger"}):
		svg = '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="200"><rect width="320" height="200" fill="#e8eef3"/><text x="16" y="104" font-family="sans-serif" font-size="16">Kimfolie doorgezet (demo)</text></svg>'
		bewijs = frappe.get_doc({"doctype": "File", "file_name": f"herstel-kimfolie-{plan.name}.svg", "attached_to_doctype": "Borgingsplan",
			"attached_to_name": plan.name, "is_private": 1, "content": svg}).insert()
		frappe.get_doc({"doctype": "Borgingsafwijking", "plan": plan.name, "omschrijving": "Kimfolie bij de gevelaansluiting niet doorgezet",
			"bouwdeel": "Gevel en kozijnen", "ernst": "Midden", "gemeld_door": "Kwaliteitsborger", "gemeld_op": add_days(vandaag, -20),
			"status": "Gesloten", "herstel": "Folie doorgezet en afgeplakt, opnieuw gecontroleerd", "herstel_bewijs": bewijs.file_url, "akkoord_borger": 1,
			"toelichting": demo.MERK}).insert()


def _nieuwbouwproject(rng, bedrijf: str) -> frappe._dict:
	"""Het nieuwbouwwerk van twaalf woningen, met een bouwmelding die vier weken voor de start is gedaan."""
	naam = "Nieuwbouw 12 grondgebonden woningen Hattem (NKB-2620)"
	if not frappe.db.exists("Project", {"project_name": naam}):
		klant = frappe.db.get_value("Customer", {"customer_name": ("like", "%Woning%")}, "name") or frappe.db.get_value("Customer", {}, "name")
		frappe.get_doc({"doctype": "Project", "project_name": naam, "company": bedrijf, "customer": klant, "status": "Open",
			"expected_start_date": add_days(today(), -150), "expected_end_date": add_days(today(), 220), "notes": demo.MERK}).insert()
	project = frappe.get_all("Project", filters={"project_name": naam}, fields=["name", "project_name", "customer"])[0]
	if not frappe.db.exists("Vergunning", {"project": project.name, "soort": "Bouwmelding Wkb"}):
		frappe.get_doc({"doctype": "Vergunning", "titel": f"Bouwmelding — {naam}", "soort": "Bouwmelding Wkb", "status": "Ingediend", "project": project.name,
			"opdrachtgever": project.customer, "bevoegd_gezag": "Gemeente Hattem", "adres": "Molenpad 2-24, Hattem", "kwaliteitsborger": demo_vergunningen._borger(),
			"ingediend": add_days(today(), -180), "start_bouw": add_days(today(), -150), "ingebruikname": add_days(today(), 230), "notities": demo.MERK}).insert()
	return project


def maak(zaad: int = 2026) -> dict:
	"""Zet de module aan en maakt een borgingsplan per lopend werk van de aannemer."""
	frappe.only_for("System Manager")
	bedrijf = next((b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "bouw" and frappe.db.exists("Company", b["naam"])), None)
	if not bedrijf:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	if not borging.aan():
		profiel.zet_module(borging.MODULE, 1)
	rng, borger, plannen = random.Random(zaad), demo_vergunningen._borger(), []
	medewerkers = frappe.get_all("Employee", filters={"company": bedrijf, "status": "Active"}, pluck="name", limit=6)
	# Een nieuwbouwwerk in gevolgklasse 1 (het volledige plan, met model en dossiers), en een renovatie die buiten de
	# Wkb valt maar vrijwillig wordt geborgd.
	nieuw = _nieuwbouwproject(rng, bedrijf)
	renovatie = frappe.get_all("Project", filters={"company": bedrijf, "status": "Open", "project_name": ("like", "Renovatie%")}, fields=["name", "project_name"], limit=1)
	werken = [(nieuw, "Nieuwbouw", 12, True)] + [(r, "Verbouw", 24, False) for r in renovatie]
	for w, (project, soort, aantal, volledig) in enumerate(werken):
		titel = f"Borgingsplan {project.project_name}"
		if frappe.db.exists("Borgingsplan", {"titel": titel}):
			continue
		melding = frappe.db.get_value("Vergunning", {"project": project.name, "soort": "Bouwmelding Wkb"}, "name")
		plan = frappe.get_doc({
			"doctype": "Borgingsplan", "titel": titel, "project": project.name, "vergunning": melding, "status": "In uitvoering" if volledig else "Concept",
			"gevolgklasse": "1", "bouwwerk": "Woning", "soort_bouw": soort, "gebruiksfunctie": "Woonfunctie", "omschrijving": project.project_name,
			"kwaliteitsborger": borger, "instrument": INSTRUMENTEN[w % len(INSTRUMENTEN)], "eindverantwoordelijke": medewerkers[0] if medewerkers else None,
			"bouwnummers": "\n".join(f"{i} {TYPES[(i - 1) * len(TYPES) // aantal]}" for i in range(1, aantal + 1)), "steekproef": 10,
			"kwaliteitsverklaringen": "Kozijnen met KOMO-certificaat, isolatie met KOMO-attest, hang- en sluitwerk SKG**",
			"notities": demo.MERK,
		}).insert()
		borging.vul_uit_bibliotheek(plan.name)
		if not volledig:
			# Het vrijwillige plan begint nu: de momenten schuiven naar vandaag.
			verschuif = frappe.utils.date_diff(today(), borging._start(plan))
			for m in frappe.get_all("Borgingsmoment", filters={"plan": plan.name}, fields=["name", "gepland"]):
				frappe.db.set_value("Borgingsmoment", m.name, "gepland", add_days(m.gepland, verschuif))
		if volledig:
			_voortgang(rng, plan, medewerkers)
			borging.maak_taken(plan.name)
			model = frappe.get_doc({"doctype": "File", "file_name": f"model-{project.name}.ifcx", "attached_to_doctype": "Borgingsplan",
				"attached_to_name": plan.name, "is_private": 1, "content": _model(project.project_name, aantal)}).insert()
			frappe.db.set_value("Borgingsplan", plan.name, "model", model.file_url)
			borging.uit_model(plan.name)
			borging.maak_borgingslaag(plan.name)
			borging.maak_dossiers(plan.name)
			borging.maak_borger_link(plan.name)
			# De open afwijking gaat naar een onderaannemer, met een herstellink.
			onder = frappe.db.get_value("Supplier", {"supplier_name": ("like", "%Install%")}, "name") or frappe.db.get_value("Supplier", {}, "name")
			for a in frappe.get_all("Borgingsafwijking", filters={"plan": plan.name, "status": ("in", borging.OPEN_AFWIJKING)}, pluck="name"):
				frappe.db.set_value("Borgingsafwijking", a, "onderaannemer", onder)
				borging.maak_herstellink(a)
		borging.werk_stand_bij(plan.name)
		plannen.append(plan.name)
	frappe.db.commit()
	return {
		"plannen": len(plannen),
		"momenten": frappe.db.count("Borgingsmoment", {"plan": ("in", plannen)}) if plannen else 0,
		"afwijkingen": frappe.db.count("Borgingsafwijking", {"plan": ("in", plannen)}) if plannen else 0,
	}
