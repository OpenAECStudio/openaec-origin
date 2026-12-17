"""Het demonstratiebedrijf, deel werken: meer projecten, elk met een plek, een team, een planning en tekeningen.

De administratie van de groep (`demo.maak`) geeft elk bedrijf vijftien tot twintig projecten met hun facturen. Dit
deel maakt er werken van waar je doorheen kunt lopen:

- **de orderportefeuille**: per werkmaatschappij een reeks nieuwe projecten die net lopen of de komende maanden
  beginnen, zonder facturen (die komen met het werk);
- **een plek per project**: een adres in de plaats uit de projectnaam, en een `Location` van de soort Werk met een
  ligging, onder de portefeuille "Noorderkade werken". De lopende werken staan daarmee op de kaart van Vastgoed;
- **een team**: werkvoorbereider en uitvoerder uit de medewerkers van het bedrijf, waar die nog leeg waren;
- **een planning**: de fasen van het vak als taken met onderliggende taken, met data over de looptijd van het project
  en een stand die past bij vandaag;
- **tekeningen** (`demo_tekeningen`): per project een set als SVG en DXF, en alle bladen samen als pdf, als bijlagen
  bij de plek van het werk (ERPNext staat op een project maar vier bijlagen toe). De aannemer krijgt situatie, plattegrond, gevels en doorsnede; het adviesbureau daarbij een
  funderingsplan; de installateur een installatietekening; het sondeerbedrijf een sondeerplan.
- **de tekeningen in Storage** (`naar_storage`): dezelfde set in de projectmap, in het projectdossier onder de fase
  van het werk en de discipline van het blad (situatie en plattegrond bij Architectuur, fundering en sondering bij
  Constructie, installaties bij Installaties, de pdf-set bij Algemeen). Is de projectmap geen projectdossier, dan in
  een map Tekeningen. Daarbij een IFC-model van het gebouw (`model`) in de map van het 3D-model. Alleen op een
  omgeving met OpenAEC Storage en projectmappen.

Alles is verzonnen: de adressen bestaan niet, de ligging is een punt ergens in de plaats, en de tekeningen zijn geen
ontwerp. Het script is herhaalbaar: wat een project al heeft, wordt overgeslagen.

    bench --site <site> execute openaec_bouw.demo_werken.maak
    bench --site <site> execute openaec_bouw.demo_werken.maak --kwargs "{'tekeningen': 0}"
    bench --site <site> execute openaec_bouw.demo_werken.naar_storage
"""

import datetime
import random
import re

import frappe
from frappe.utils import getdate, today

from openaec_bouw import demo, demo_tekeningen, ifc, vastgoed

PORTEFEUILLE = f"{demo.GROEP} werken"
MERK = f"{demo.MERK} (werken)"
# Nieuwe projecten per werkmaatschappij.
EXTRA = {"bouw": 16, "installatie": 14, "advies": 14, "sonderingen": 10, "hout": 5, "materieel": 5}
TEKENT = ("bouw", "advies", "installatie", "sonderingen")
# Het midden van elke plaats (breedte, lengte) en de eerste twee cijfers van de postcode.
PLAATS = {
	"Zwolle": (52.5168, 6.0830, 80), "Deventer": (52.2550, 6.1639, 74), "Kampen": (52.5550, 5.9111, 82), "Apeldoorn": (52.2112, 5.9699, 73),
	"Hattem": (52.4750, 6.0639, 80), "Raalte": (52.3858, 6.2750, 81), "Dalfsen": (52.5117, 6.2569, 77), "Ommen": (52.5208, 6.4208, 77),
	"Hardenberg": (52.5758, 6.6194, 77), "Meppel": (52.6958, 6.1944, 79), "Steenwijk": (52.7875, 6.1208, 83), "Zutphen": (52.1383, 6.2014, 72),
	"Epe": (52.3472, 5.9833, 81), "Heerde": (52.3875, 6.0403, 81), "Olst": (52.3375, 6.1097, 81), "Wijhe": (52.3861, 6.1361, 81),
	"Nunspeet": (52.3792, 5.7861, 80), "Elburg": (52.4475, 5.8333, 80), "Genemuiden": (52.6236, 6.0403, 82), "Staphorst": (52.6444, 6.2111, 79),
}
# De fasen per vak: (fase, aandeel van de looptijd, onderliggende taken).
FASEN = {
	"bouw": [
		("Werkvoorbereiding", 0.15, ["Uitvoeringstekeningen controleren", "Inkoop onderaannemers", "Bouwplaatsinrichting", "Planning en keuringsplan"]),
		("Ruwbouw", 0.35, ["Grondwerk en fundering", "Begane grondvloer", "Dragende wanden en vloeren", "Dak wind- en waterdicht"]),
		("Afbouw", 0.35, ["Kozijnen en beglazing", "Installaties", "Binnenwanden en stucwerk", "Tegelwerk en keukens", "Schilderwerk"]),
		("Oplevering", 0.10, ["Vooroplevering met de opdrachtgever", "Opleverpunten herstellen", "Opleverdossier"]),
		("Nazorg", 0.05, ["Onderhoudstermijn bewaken"]),
	],
	"installatie": [
		("Engineering", 0.20, ["Berekeningen en schema's", "Materiaal bestellen"]),
		("Montage", 0.50, ["Leidingwerk", "Toestellen plaatsen", "Elektra en regeltechniek"]),
		("Inbedrijfstellen", 0.20, ["Afpersen en testen", "Inregelen", "Instructie aan de gebruiker"]),
		("Oplevering", 0.10, ["Revisietekeningen", "Onderhoudsadvies"]),
	],
	"advies": [
		("Schetsontwerp", 0.15, ["Uitgangspunten vastleggen", "Constructieve opzet"]),
		("Voorlopig ontwerp", 0.20, ["Hoofdberekening", "Afstemming met de architect"]),
		("Definitief ontwerp", 0.25, ["Berekening fundering", "Berekening bovenbouw", "Tekeningen definitief ontwerp"]),
		("Technisch ontwerp", 0.25, ["Wapeningstekeningen", "Controle leveranciers"]),
		("Uitvoering", 0.15, ["Wapeningskeuringen", "Vragen van de bouw beantwoorden"]),
	],
	"sonderingen": [
		("Voorbereiding", 0.30, ["Klic-melding", "Uitzetten sondeerpunten"]),
		("Veldwerk", 0.30, ["Sonderingen uitvoeren", "Peilbuizen plaatsen"]),
		("Rapportage", 0.40, ["Grondonderzoek uitwerken", "Funderingsadvies"]),
	],
	"hout": [("Levering", 1.0, ["Order klaarzetten", "Zaagwerk", "Bezorgen op de bouw"])],
	"materieel": [("Verhuur", 1.0, ["Materieel leveren en opbouwen", "Keuring op locatie", "Ophalen en afrekenen"])],
}
CODE = re.compile(r"\(([A-Z]{3})-(\d{2})(\d{2,3})\)\s*$")


def _bedrijven() -> dict:
	return {b["sleutel"]: frappe._dict(b, name=b["naam"]) for b in demo.BEDRIJVEN if b["sleutel"] in EXTRA and frappe.db.exists("Company", b["naam"])}


def _nieuwe_projecten(rng: random.Random, bedrijf, vandaag: datetime.date) -> int:
	"""De orderportefeuille: projecten die net lopen of binnenkort beginnen."""
	if frappe.db.exists("Project", {"company": bedrijf.name, "notes": MERK}):
		return 0
	werk = demo.WERK[bedrijf.sleutel]
	bestaand = frappe.get_all("Project", filters={"company": bedrijf.name}, fields=["project_name", "customer", "xyz_aanneemsom", "xyz_projectleider"])
	if not bestaand:
		return 0
	sommen = sorted(p.xyz_aanneemsom for p in bestaand if p.xyz_aanneemsom) or [50_000]
	midden = sommen[len(sommen) // 2]
	klanten = sorted({p.customer for p in bestaand if p.customer})
	leiders = sorted({p.xyz_projectleider for p in bestaand if p.xyz_projectleider})
	volgnr: dict[int, int] = {}
	for p in bestaand:
		if m := CODE.search(p.project_name or ""):
			volgnr[int(m.group(2))] = max(volgnr.get(int(m.group(2)), 0), int(m.group(3)))
	aantal = 0
	for _i in range(EXTRA[bedrijf.sleutel]):
		start = vandaag + datetime.timedelta(days=rng.randint(-75, 200))
		duur = rng.randint(*werk["duur"])
		jaar = start.year % 100
		volgnr[jaar] = volgnr.get(jaar, 0) + 1
		naam = rng.choice(werk["namen"]).format(n=rng.choice([6, 8, 12, 16, 24, 32, 48]), p=rng.choice(demo.PLAATSEN), s=rng.choice(demo.STRATEN), k="")
		naam = f"{naam} ({bedrijf['afkorting']}-{jaar}{volgnr[jaar]:02d})"
		if frappe.db.exists("Project", {"project_name": naam}):
			continue
		som = round(midden * rng.uniform(0.5, 1.9), -2)
		frappe.get_doc(
			{
				"doctype": "Project",
				"project_name": naam,
				"company": bedrijf.name,
				"customer": rng.choice(klanten) if klanten else None,
				"project_type": next((t for t in werk["type"] if frappe.db.exists("Project Type", t)), None),
				"expected_start_date": str(start),
				"expected_end_date": str(start + datetime.timedelta(days=duur)),
				"estimated_costing": round(som * 0.75, 2),
				"xyz_aanneemsom": som,
				"xyz_projectleider": rng.choice(leiders) if leiders else None,
				"status": "Open",
				"notes": MERK,
			}
		).insert()
		aantal += 1
	return aantal


def _adres_uit(naam: str, rng: random.Random) -> tuple[str, str, str]:
	plaats = next((p for p in PLAATS if re.search(rf"\b{p}\b", naam)), None) or rng.choice(list(PLAATS))
	straat = next((s for s in demo.STRATEN if re.search(rf"\b{s}\b", naam)), None) or rng.choice(demo.STRATEN)
	postcode = f"{PLAATS[plaats][2]}{rng.randint(11, 99)} {rng.choice('ABCDEGHJKLNPRSTVXZ')}{rng.choice('ABCDEGHJKLNPRSTVXZ')}"
	return f"{straat} {rng.randint(1, 180)}", postcode, plaats


def _groep(naam: str, ouder: str | None, bedrijf: str | None, soort: str) -> str:
	if not frappe.db.exists("Location", naam):
		frappe.get_doc({"doctype": "Location", "location_name": naam, "is_group": 1, "parent_location": ouder, **vastgoed._p({"soort_locatie": soort, "korte_naam": naam, "bedrijf": bedrijf})}).insert()
	return naam


def _plek(project, bedrijf, rng: random.Random) -> tuple[str, str, str]:
	"""Het adres en de plek van een project. Geeft `(plek, straat, plaats)`."""
	m = CODE.search(project.project_name)
	code = f"{m.group(1)}-{m.group(2)}{m.group(3)}" if m else project.name
	straat, postcode, plaats = _adres_uit(project.project_name, rng)
	if project.xyz_locatie:
		return project.xyz_locatie, straat, plaats
	breedte, lengte, _pc = PLAATS[plaats]
	breedte, lengte = round(breedte + rng.uniform(-0.012, 0.012), 6), round(lengte + rng.uniform(-0.018, 0.018), 6)
	x, y = ifc.wgs_naar_rd(breedte, lengte)
	ouder = _groep(f"Werken {bedrijf['afkorting']}", PORTEFEUILLE, bedrijf.name, "Portefeuille")
	titel = CODE.sub("", project.project_name).strip()
	naam = vastgoed._vrije_naam(f"{code} {titel}")
	frappe.get_doc(
		{
			"doctype": "Location",
			"location_name": naam,
			"parent_location": ouder,
			"latitude": breedte,
			"longitude": lengte,
			**vastgoed._p({"soort_locatie": "Werk", "korte_naam": titel[:140], "locatiecode": code, "bedrijf": bedrijf.name, "straat_huisnummer": straat, "postcode": postcode, "plaats": plaats, "rd_x": round(x, 2), "rd_y": round(y, 2)}),
		}
	).insert()
	# ERPNext neemt de ligging over van de plek erboven (die heeft er geen); daarom erna gezet.
	frappe.db.set_value("Location", naam, {"latitude": breedte, "longitude": lengte}, update_modified=False)
	velden = {"xyz_locatie": naam}
	if frappe.db.has_column("Project", "xyz_adres") and not project.get("xyz_adres"):
		adres = frappe.get_doc(
			{"doctype": "Address", "address_title": code, "address_type": "Other", "address_line1": straat, "pincode": postcode, "city": plaats, "country": "Netherlands", "links": [{"link_doctype": "Project", "link_name": project.name}]}
		).insert()
		velden["xyz_adres"] = adres.name
	frappe.db.set_value("Project", project.name, velden, update_modified=False)
	return naam, straat, plaats


def _team(project, mensen: list[str], rng: random.Random) -> None:
	if not mensen:
		return
	velden = {v: rng.choice(mensen) for v in ("xyz_werkvoorbereider", "xyz_uitvoerder") if frappe.db.has_column("Project", v) and not project.get(v)}
	if velden:
		frappe.db.set_value("Project", project.name, velden, update_modified=False)


def _planning(project, sleutel: str, vandaag: datetime.date, rng: random.Random) -> int:
	"""De fasen van het vak als taken, met een stand die past bij vandaag. Geeft het aantal nieuwe taken."""
	if frappe.db.exists("Task", {"project": project.name}):
		return 0
	start, eind = getdate(project.expected_start_date), getdate(project.expected_end_date)
	if not start or not eind or eind <= start:
		return 0
	dagen, moment, aantal, klaar, totaal = (eind - start).days, start, 0, 0.0, 0.0

	def stand(van, tot):
		if tot < vandaag:
			return "Completed", 100
		if van > vandaag:
			return "Open", 0
		deel = round(100 * (vandaag - van).days / max(1, (tot - van).days) * rng.uniform(0.7, 1.05))
		return ("Overdue" if rng.random() < 0.12 else "Working"), max(5, min(95, deel))

	for fase, aandeel, taken in FASEN[sleutel]:
		tot = min(eind, moment + datetime.timedelta(days=max(1, round(dagen * aandeel))))
		status, voortgang = stand(moment, tot)
		ouder = frappe.get_doc({"doctype": "Task", "subject": fase, "project": project.name, "is_group": 1, "exp_start_date": str(moment), "exp_end_date": str(tot), "status": status if status != "Overdue" else "Working", "progress": voortgang}).insert()
		stap = (tot - moment).days / len(taken)
		for n, taak in enumerate(taken):
			van = moment + datetime.timedelta(days=round(n * stap))
			tm = max(van, moment + datetime.timedelta(days=round((n + 1) * stap)))
			s, v = stand(van, tm)
			frappe.get_doc({"doctype": "Task", "subject": taak, "project": project.name, "parent_task": ouder.name, "exp_start_date": str(van), "exp_end_date": str(tm), "status": s, "progress": v, "priority": "High" if s == "Overdue" else "Medium"}).insert()
			aantal += 1
		klaar += aandeel * voortgang
		totaal += aandeel
		aantal += 1
		moment = tot
	if project.status == "Open":
		frappe.db.set_value("Project", project.name, "percent_complete", round(klaar / totaal) if totaal else 0, update_modified=False)
	return aantal


def _bestand(plek: str, naam: str, inhoud: bytes) -> None:
	# Bij de plek en niet bij het project: ERPNext staat op een project maar vier bijlagen toe.
	frappe.get_doc({"doctype": "File", "file_name": naam, "attached_to_doctype": "Location", "attached_to_name": plek, "is_private": 1, "content": inhoud}).insert(ignore_permissions=True)


def _tekeningen(project, plek: str, bedrijf, straat: str, plaats: str, vandaag: datetime.date, pdf: bool) -> int:
	"""De tekeningenset als bijlagen bij de plek van het werk. Geeft het aantal bladen."""
	if frappe.db.exists("File", {"attached_to_doctype": "Location", "attached_to_name": plek, "file_name": ("like", "%.dxf")}):
		return 0
	m = CODE.search(project.project_name)
	code = f"{m.group(1)}-{m.group(2)}{m.group(3)}" if m else project.name
	titel = CODE.sub("", project.project_name).strip()
	start = getdate(project.expected_start_date)
	gereed = project.status == "Completed"
	kop = {
		"project": titel,
		"code": code,
		"bedrijf": bedrijf.name,
		"opdrachtgever": project.customer,
		"datum": frappe.utils.formatdate(min(vandaag, start) if start else vandaag, "dd-MM-yyyy"),
		"fase": "Revisie" if gereed else ("Uitvoering" if start and start <= vandaag else "Definitief ontwerp"),
		"status": "Definitief" if gereed or (start and start <= vandaag) else "Ter goedkeuring",
	}
	bladen = demo_tekeningen.set_voor(titel, bedrijf.sleutel, straat.rsplit(" ", 1)[0], plaats)
	svgs = []
	for blad in bladen:
		svg = demo_tekeningen.als_svg(blad, kop)
		svgs.append(svg)
		stam = f"{code}-{blad.nummer}-{frappe.scrub(blad.titel).replace('_', '-')}"
		_bestand(plek, f"{stam}.svg", svg.encode())
		_bestand(plek, f"{stam}.dxf", demo_tekeningen.als_dxf(blad).encode())
	if pdf:
		_bestand(plek, f"{code}-tekeningenset.pdf", demo_tekeningen.als_pdf(svgs))
	return len(bladen)


# Een ruimte van een kantoorblok (de namen van de plattegrond) met de functie die vastgoed kent.
FUNCTIE = {"Entree": "Entree", "Overleg": "Vergaderruimte", "Spreekkamer": "Vergaderruimte", "Pantry": "Pantry", "Toiletten": "Toiletruimte", "Techniek": "Technische ruimte"}


def model(project) -> tuple[str, bytes] | None:
	"""Een eenvoudig IFC-model van het gebouw van een werk: dezelfde maten als de tekeningen (`demo_tekeningen.gebouw`),
	met de bouwlagen, de schil, de ruimtes en hun inrichting zoals vastgoed die schrijft. Geeft `(naam, inhoud)`."""
	from openaec_bouw import demo_vastgoed

	plek = frappe.db.get_value("Location", project.xyz_locatie, vastgoed.plekvelden("latitude", "longitude", "straat_huisnummer", "postcode", "plaats", "locatiecode"), as_dict=True)
	if not plek or not plek.latitude:
		return None
	titel = CODE.sub("", project.project_name).strip()
	g = demo_tekeningen.gebouw(titel, "school" if "school" in titel.lower() else "")
	b = float(g["b"])
	if g["soort"] == "rij":
		rij, functie = [demo_vastgoed.R(f"Woning {i + 1}", "Woning", 5.4) for i in range(g["woningen"])], "Wonen"
	elif g["soort"] == "hal":
		rij, functie = [demo_vastgoed.R("Hal", "Werkplaats", b - 6.0), demo_vastgoed.R("Kantoor", "Kantoor", 6.0)], "Industrie"
	else:
		namen = demo_tekeningen.RUIMTEN_BLOK
		rij = [demo_vastgoed.R(f"{namen[i % len(namen)]} {i + 1}", FUNCTIE.get(namen[i % len(namen)], "Kantoor"), 6.0) for i in range(round(b / 6.0))]
		b, functie = 6.0 * len(rij), "Kantoor"
	code = plek.locatiecode or project.name
	gebouw = {
		"sleutel": "gebouw", "naam": titel, "b": b, "d": float(g["d"]), "functie": functie,
		"bouwjaar": getdate(project.expected_end_date or today()).year,
		"lagen": [{"naam": f"{i:02d} {'Begane grond' if i == 0 else f'Verdieping {i}'}", "hoogte": float(g["laaghoogte"]), "voor": rij} for i in range(g["lagen"])],
	}
	locatie = {"sleutel": code, "naam": project.xyz_locatie, "breedte": float(plek.latitude), "lengte": float(plek.longitude), "adres": (plek.straat_huisnummer or "", plek.postcode or "", plek.plaats or "")}
	return f"{code}-model.ifc", demo_vastgoed.schrijf_model(locatie, gebouw).encode()


# De letter van het bladnummer (B-02, C-01) bepaalt de discipline in het projectdossier van Storage.
DISCIPLINE = {"B": "AR", "C": "CO", "S": "CO", "I": "IN"}


def _fase(project) -> str:
	"""De fase van het projectdossier waar de tekeningen van dit werk staan: oplevering, uitvoering of nog ontwerp."""
	if project.status == "Completed":
		return "OPL"
	start = getdate(project.expected_start_date) if project.expected_start_date else None
	return "UO" if start and start <= getdate(today()) else "DO"


def naar_storage(project: str | None = None) -> dict:
	"""De tekeningen van de werken ook in de projectmap van Storage. Wat er op die plek al staat, blijft staan; zo is
	dit herhaalbaar. Geeft het aantal bestanden en projecten terug, of waarom het niet kan."""
	frappe.only_for("System Manager")
	try:
		from openaec_storage import api, dossier
	except ImportError:
		return {"overgeslagen": "OpenAEC Storage staat niet op deze omgeving"}
	if not frappe.db.table_exists("Ruimtetoewijzing"):
		return {"overgeslagen": "deze omgeving heeft geen projectmappen"}
	instellingen = dossier.instellingen()
	fasen_map = dossier.mapnaam(instellingen["mappen"]["fases"])
	fasen = {f["code"]: dossier.mapnaam(f["naam"]) for f in instellingen["fasen"]}
	disciplines = {d["code"]: dossier.mapnaam(d["naam"]) for d in instellingen["disciplines"]}
	tel = {"bestanden": 0, "projecten": 0, "zonder_map": 0}
	# Alle projecten van de groep met een plek: de tekeningen staan ook bij de projecten van `demo.maak`.
	bedrijven = [b["naam"] for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])]
	filters = {"name": project} if project else {"company": ("in", bedrijven or [""]), "xyz_locatie": ("is", "set")}
	modelmap = dossier.mapnaam(instellingen["mappen"]["model"])
	for p in frappe.get_all("Project", filters=filters, fields=["name", "project_name", "status", "expected_start_date", "expected_end_date", "xyz_locatie"], order_by="name"):
		bestanden = frappe.get_all(
			"File", filters={"attached_to_doctype": "Location", "attached_to_name": p.xyz_locatie, "file_name": ("like", "%.%")},
			fields=["name", "file_name"], order_by="file_name",
		)
		bestanden = [b for b in bestanden if b.file_name.rsplit(".", 1)[-1].lower() in ("svg", "dxf", "pdf")]
		if not bestanden:
			continue
		ruimte = frappe.db.get_value("Ruimtetoewijzing", {"soort": "Project", "project": p.name}, "ruimte")
		if not ruimte:
			tel["zonder_map"] += 1
			continue
		# Een projectdossier heeft de map Fases; anders gaat alles in een eigen map Tekeningen.
		is_dossier = bool(dossier.map_op_pad(ruimte, [fasen_map], maak=False))
		nieuw = 0
		for b in bestanden:
			blad = re.search(r"-([A-Z])-\d{2}-", b.file_name)
			if is_dossier:
				code = "AL" if b.file_name.endswith(".pdf") else DISCIPLINE.get(blad.group(1) if blad else "", "AL")
				pad = [fasen_map, fasen.get(_fase(p)) or next(iter(fasen.values())), disciplines.get(code) or next(iter(disciplines.values()))]
			else:
				pad = ["Tekeningen"]
			plek = dossier.map_op_pad(ruimte, pad)
			if api._actief_bestand(ruimte, plek, b.file_name):
				continue
			inhoud = frappe.get_doc("File", b.name).get_content()
			dossier.bewaar_bytes(ruimte, plek, b.file_name, inhoud if isinstance(inhoud, bytes) else inhoud.encode(), controleer_rechten=False, herkomst=MERK)
			nieuw += 1
		# Het model in de map van het 3D-model (of bij de tekeningen als de projectmap geen dossier is).
		plek = dossier.map_op_pad(ruimte, [modelmap] if is_dossier else ["Tekeningen"])
		uit = model(p)
		if uit and not api._actief_bestand(ruimte, plek, uit[0]):
			dossier.bewaar_bytes(ruimte, plek, uit[0], uit[1], controleer_rechten=False, herkomst=MERK)
			nieuw += 1
		tel["bestanden"] += nieuw
		tel["projecten"] += bool(nieuw)
		# Na elk project vastleggen: de bytes staan al in de opslag, die gaan niet mee terug bij een fout later.
		frappe.db.commit()
	return tel


def maak(zaad: int = 2026, tekeningen: int | str = 1, alleen: str | None = None) -> dict:
	"""Breidt het demonstratiebedrijf uit. `tekeningen=0` slaat de tekeningen over; `alleen` beperkt tot één bedrijf
	(de sleutel, zoals `bouw`). Opnieuw draaien vult aan wat ontbreekt."""
	frappe.only_for("System Manager")
	vastgoed.na_migratie()
	bedrijven = _bedrijven()
	if not bedrijven:
		frappe.throw(f"Het demonstratiebedrijf {demo.GROEP} staat niet in deze omgeving; maak dat eerst (openaec_bouw.demo.maak).")
	vandaag = getdate(today())
	holding = next((b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "holding" and frappe.db.exists("Company", b["naam"])), None)
	_groep(PORTEFEUILLE, None, holding, "Portefeuille")
	tel = {"projecten": 0, "plekken": 0, "taken": 0, "bladen": 0}
	# Plekken van een eerdere keer die hun ligging kwijt zijn: terug uit de RD-coördinaten.
	for p in frappe.get_all("Location", filters=vastgoed._p({"soort_locatie": "Werk", "latitude": ("in", (0, None)), "rd_x": (">", 0)}), fields=vastgoed.plekvelden("name", "rd_x", "rd_y")):
		breedte, lengte = ifc.rd_naar_wgs(p.rd_x, p.rd_y)
		frappe.db.set_value("Location", p.name, {"latitude": round(breedte, 6), "longitude": round(lengte, 6)}, update_modified=False)
	for sleutel, bedrijf in bedrijven.items():
		if alleen and sleutel != alleen:
			continue
		rng = random.Random(f"{zaad}-werken-{sleutel}")
		tel["projecten"] += _nieuwe_projecten(rng, bedrijf, vandaag)
		mensen = frappe.get_all("Employee", filters={"company": bedrijf.name, "status": "Active"}, pluck="name", order_by="name")
		velden = ["name", "project_name", "customer", "status", "expected_start_date", "expected_end_date", "xyz_locatie", *(v for v in ("xyz_adres", "xyz_werkvoorbereider", "xyz_uitvoerder") if frappe.db.has_column("Project", v))]
		for project in frappe.get_all("Project", filters={"company": bedrijf.name}, fields=velden, order_by="name"):
			eigen = random.Random(f"{zaad}-{project.project_name}")
			had = bool(project.xyz_locatie)
			plek, straat, plaats = _plek(project, bedrijf, eigen)
			tel["plekken"] += not had
			_team(project, mensen, eigen)
			tel["taken"] += _planning(project, sleutel, vandaag, eigen)
			if int(tekeningen) and sleutel in TEKENT:
				# De pdf alleen bij lopend werk: dat is waar iemand de set opent.
				tel["bladen"] += _tekeningen(project, plek, bedrijf, straat, plaats, vandaag, pdf=project.status == "Open")
		frappe.db.commit()
	if int(tekeningen):
		tel["storage"] = naar_storage()
	return tel
