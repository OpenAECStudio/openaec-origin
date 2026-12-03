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


def _model(naam: str, aantal: int) -> str:
	"""Een klein IFCX-model van het werk: palen, poeren, vloeren, wanden, kozijnen, een dak en een trap per woning."""
	ns = uuid.uuid5(uuid.NAMESPACE_URL, f"openaec-demo-{naam}")
	data, kinderen = [], {}

	def knoop(sleutel, klasse, label):
		pad = str(uuid.uuid5(ns, sleutel))
		data.append({"path": pad, "attributes": {"bsi::ifc::class": {"code": klasse, "uri": f"https://identifier.buildingsmart.org/uri/buildingsmart/ifc/4.3/class/{klasse}"},
			"bsi::ifc::prop::Name": label}})
		return pad

	gebouw = knoop("gebouw", "IfcBuilding", naam)
	for i in range(1, aantal + 1):
		for klasse, label, n in (("IfcPile", "Paal", 4), ("IfcFooting", "Poer", 2), ("IfcSlab", "Vloer", 2), ("IfcWall", "Wand", 4),
			("IfcWindow", "Kozijn", 3), ("IfcDoor", "Voordeur", 1), ("IfcRoof", "Dak", 1), ("IfcStair", "Trap", 1), ("IfcRailing", "Hekwerk", 1)):
			for j in range(1, n + 1):
				kinderen[f"w{i}-{label}-{j}"] = knoop(f"{i}-{klasse}-{j}", klasse, f"{label} {j} woning {i}")
	data.append({"path": gebouw, "children": kinderen})
	return json.dumps({"header": {"id": f"urn:uuid:{ns}", "ifcxVersion": "ifcx_alpha", "dataVersion": "1.0.0", "author": "OpenAEC demo", "timestamp": f"{today()}T08:00:00Z"},
		"imports": [{"uri": "https://ifcx.dev/@standards.buildingsmart.org/ifc/core/ifc@v5a.ifcx"}, {"uri": "https://ifcx.dev/@standards.buildingsmart.org/ifc/core/prop@v5a.ifcx"}],
		"schemas": {}, "data": data}, indent=1)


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
				"attached_to_name": plan.name, "is_private": 1, "content": _model(project.project_name, 4)}).insert()
			frappe.db.set_value("Borgingsplan", plan.name, "model", model.file_url)
			borging.uit_model(plan.name)
			borging.maak_borgingslaag(plan.name)
			borging.maak_dossiers(plan.name)
			borging.maak_borger_link(plan.name)
		borging.werk_stand_bij(plan.name)
		plannen.append(plan.name)
	frappe.db.commit()
	return {
		"plannen": len(plannen),
		"momenten": frappe.db.count("Borgingsmoment", {"plan": ("in", plannen)}) if plannen else 0,
		"afwijkingen": frappe.db.count("Borgingsafwijking", {"plan": ("in", plannen)}) if plannen else 0,
	}
