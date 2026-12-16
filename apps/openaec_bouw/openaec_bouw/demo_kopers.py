"""Het demonstratiebedrijf, deel kopersbegeleiding: een woonwijk met woningtypen, opties en wensen van kopers.

Wat dit laat zien:

- het project **Woonwijk Noorderveld** van de aannemer, met twee **woningtypen** (A en C), elk met een eigen model en
  een optielijst met keuzegroepen en sluitingsdata;
- twaalf **bouwnummers**, waarvan acht verkocht; de kopers kozen opties, waarvan een deel definitief is en een deel
  nog op hun akkoord wacht;
- bij bouwnummer 102 **eigen wensen** in het model: een wandcontactdoos die is verplaatst (geprijsd en definitief),
  een schakelaar die op een prijs wacht en een wens die bij de koper ligt;
- **goedkeuringsregels**: een optie vraagt het akkoord van de koper, een eigen wens eerst een prijs en dan de koper
  en de projectleider;
- het **model van een leverancier** dat op het akkoord van de constructeur en de architect wacht;
- een koper met toegang tot het **klantenportaal**.

Alles is verzonnen, net als de bedrijven.

    bench --site <site> execute openaec_bouw.demo_kopers.maak
"""

import random

import frappe
from frappe.utils import add_days, today

from openaec_bouw import demo, demo_vastgoed, kopers
from openaec_bouw.ifc import Keuze

PROJECT = "Woonwijk Noorderveld, fase 1"
KOPER_EMAIL = "koper-demo@voorbeeld.test"
# (code, titel, categorie, prijs, keuzegroep, dagen tot de sluitingsdatum, omschrijving)
OPTIES = (
	("U1", "Uitbouw achtergevel 1,20 m", "Uitbouw", 16900, "Uitbouw", 30, "De woonkamer 1,20 m dieper, over de volle breedte."),
	("U2", "Uitbouw achtergevel 2,40 m", "Uitbouw", 28500, "Uitbouw", 30, "De woonkamer 2,40 m dieper, over de volle breedte."),
	("D1", "Dakkapel voorzijde", "Dak", 11800, None, 30, "Dakkapel van 2,40 m breed op de zolder."),
	("D2", "Dakraam extra", "Dak", 1450, None, 60, "Een extra dakraam van 78 x 118 cm."),
	("I1", "Tweede toilet op de verdieping", "Indeling", 3900, None, 45, "Toilet met fontein naast de badkamer."),
	("K1", "Keuken basis", "Keuken", 0, "Keuken", 90, "De keuken uit de koopsom."),
	("K2", "Keuken comfort", "Keuken", 5400, "Keuken", 90, "Inductie, combi-oven en composiet blad."),
	("K3", "Keuken luxe met kookeiland", "Keuken", 12800, "Keuken", 90, "Kookeiland, quooker en keramisch blad."),
	("B1", "Badkamer met inloopdouche en bad", "Badkamer", 4750, None, 90, "Bad erbij en een douchegoot in plaats van een putje."),
	("E1", "Pakket extra wandcontactdozen", "Elektra", 890, None, 60, "Zes dubbele wandcontactdozen, plaats in overleg."),
	("E2", "Laadpaal voorbereiding", "Elektra", 1250, None, 60, "Mantelbuis en groep voor een laadpaal op eigen terrein."),
	("A1", "Vloerverwarming op de verdieping", "Afwerking", 3600, None, 45, "Ook boven vloerverwarming als hoofdverwarming."),
	("X1", "Buitenkraan achtergevel", "Buiten", 420, None, -5, "Vorstvrije buitenkraan."),
)


def _model(type_: str, b: float, d: float) -> tuple[str, dict]:
	"""Een eenvoudig model van een woning: schil, een binnenwand, kozijnen en de elektra en het sanitair waar een koper
	iets van vindt. Geeft de tekst en per naam de GlobalId."""
	m = demo_vastgoed.Model(f"woningtype/{type_}", f"Woningtype {type_}", (203500.0, 502300.0))
	site = m.r("IfcSite", m.gid("site"), None, "Noorderveld", None, None, m.plaatsing, None, None, Keuze("ELEMENT"), None, None, 0.0, None, None)
	pand = m.r("IfcBuilding", m.gid("gebouw"), None, f"Woningtype {type_}", None, None, m.plaatsing, None, f"Type {type_}", Keuze("ELEMENT"), 0.0, 0.0, None)
	m.rel("IfcRelAggregates", "project", m.project, (site,))
	m.rel("IfcRelAggregates", "site", site, (pand,))
	ids, lagen, w, h = {}, [], 0.3, 2.7
	steen, binnen, glas, wit, grijs = (0.72, 0.42, 0.30), (0.93, 0.92, 0.88), (0.55, 0.75, 0.90), (0.97, 0.97, 0.97), (0.45, 0.47, 0.50)

	def ding(klasse, sleutel, naam, vorm, soort, *extra):
		ids[naam] = m.gid(sleutel)
		return m.r(klasse, ids[naam], None, naam, None, None, m.plaatsing, vorm, sleutel[:20], *extra, Keuze(soort))

	for nr, laagnaam in enumerate(("Begane grond", "Verdieping")):
		peil = nr * h
		laag = m.r("IfcBuildingStorey", m.gid("laag", nr), None, laagnaam, None, None, m.plaatsing, None, laagnaam, Keuze("ELEMENT"), peil)
		lagen.append(laag)
		dingen = [ding("IfcSlab", f"vloer/{nr}", f"Vloer {laagnaam.lower()}", m.blok(0, 0, peil - 0.25, b, d, 0.25, grijs), "FLOOR")]
		for i, (x, y, dx, dy) in enumerate(((0, -w, b, w), (0, d, b, w), (-w, -w, w, d + 2 * w), (b, -w, w, d + 2 * w))):
			dingen.append(ding("IfcWall", f"gevel/{nr}/{i}", f"{('Voorgevel', 'Achtergevel', 'Zijgevel links', 'Zijgevel rechts')[i]} {laagnaam.lower()}", m.blok(x, y, peil, dx, dy, h, steen, 0.6), "SOLIDWALL"))
		# Eén binnenwand per laag, en de kozijnen in de voor- en achtergevel.
		dingen.append(ding("IfcWall", f"binnenwand/{nr}", f"Binnenwand {laagnaam.lower()}", m.blok(0, d * 0.42, peil, b * 0.62, 0.1, h, binnen), "PARTITIONING"))
		dingen.append(ding("IfcWindow", f"raam/voor/{nr}", f"Raam voorgevel {laagnaam.lower()}", m.blok(b * 0.45, -w - 0.01, peil + 0.9, b * 0.42, w + 0.02, 1.4, glas, 0.5), "WINDOW", 1.4, round(b * 0.42, 2), None, Keuze("SINGLE_PANEL")))
		dingen.append(ding("IfcWindow", f"raam/achter/{nr}", f"Raam achtergevel {laagnaam.lower()}", m.blok(b * 0.12, d - 0.01, peil + (0.1 if nr == 0 else 0.9), b * 0.6, w + 0.02, 2.2 if nr == 0 else 1.4, glas, 0.5), "WINDOW", 2.2, round(b * 0.6, 2), None, Keuze("SINGLE_PANEL")))
		if nr == 0:
			dingen.append(ding("IfcDoor", "voordeur", "Voordeur", m.blok(b * 0.1, -w - 0.01, 0, 1.0, w + 0.02, 2.3, (0.20, 0.28, 0.24)), "DOOR", 2.3, 1.0, None, Keuze("SINGLE_SWING_LEFT")))
			dingen.append(ding("IfcFurniture", "keuken", "Keukenopstelling", m.blok(b - 0.65, 0.3, 0, 0.6, 3.0, 0.9, wit), "USERDEFINED"))
			dingen.append(ding("IfcSanitaryTerminal", "toilet", "Toilet begane grond", m.blok(0.3, d * 0.42 + 0.3, 0, 0.4, 0.55, 0.42, wit), "TOILETPAN"))
			plekken = [("woonkamer", 0.6, d - 0.06), ("woonkamer", b * 0.5, d - 0.06), ("woonkamer", 0.02, d * 0.7), ("woonkamer", b - 0.08, d * 0.75), ("keuken", b - 0.08, 0.6), ("keuken", b - 0.08, 2.2), ("hal", 0.02, 1.2)]
		else:
			dingen.append(ding("IfcSanitaryTerminal", "wastafel", "Wastafel badkamer", m.blok(0.3, d * 0.42 + 0.3, peil + 0.75, 0.8, 0.45, 0.15, wit), "WASHHANDBASIN"))
			plekken = [("slaapkamer voor", 0.02, 1.0), ("slaapkamer voor", b - 0.08, 1.0), ("slaapkamer achter", 0.6, d - 0.06), ("slaapkamer achter", b - 0.08, d * 0.8), ("badkamer", 0.02, d * 0.42 + 1.4)]
		teller = {}
		for ruimte, x, y in plekken:
			teller[ruimte] = teller.get(ruimte, 0) + 1
			naam = f"Wandcontactdoos {ruimte} {teller[ruimte]}"
			dingen.append(ding("IfcOutlet", f"wcd/{nr}/{ruimte}/{teller[ruimte]}", naam, m.blok(x, y, peil + 0.3, 0.12 if y > d - 0.1 else 0.06, 0.06 if y > d - 0.1 else 0.12, 0.12, (0.95, 0.75, 0.10)), "POWEROUTLET"))
		dingen.append(ding("IfcSwitchingDevice", f"schakelaar/{nr}", f"Lichtschakelaar {'hal' if nr == 0 else 'overloop'}", m.blok(0.02, 2.0, peil + 1.05, 0.06, 0.1, 0.1, (0.10, 0.45, 0.85)), "TOGGLESWITCH"))
		if nr == 1:
			dingen.append(ding("IfcSlab", "dak", "Dak", m.blok(-w, -w, peil + h, b + 2 * w, d + 2 * w, 0.3, (0.30, 0.31, 0.33), 0.75), "ROOF"))
		m.rel("IfcRelContainedInSpatialStructure", f"laag/{nr}", dingen, laag)
	m.rel("IfcRelAggregates", "gebouw", pand, lagen)
	return m.tekst(f"Woningtype {type_}.ifc"), ids


def _regels() -> None:
	for titel, soort, prijs_nodig, partijen in (
		("Optie uit de lijst: akkoord van de koper", "Kopersoptie", 0, (("Koper", 1),)),
		("Eigen wens: eerst een prijs, dan koper en projectleider", "Koperswens", 1, (("Koper", 1), ("Projectleider", 1), ("Constructeur", 0))),
		("Model van een andere partij: constructeur en architect", "Modelwijziging", 0, (("Constructeur", 1), ("Architect", 1))),
	):
		if not frappe.db.exists("Goedkeuringsregel", {"soort": soort, "project": ("is", "not set")}):
			frappe.get_doc({"doctype": "Goedkeuringsregel", "titel": titel, "soort": soort, "prijs_nodig": prijs_nodig, "partijen": [{"partij": p, "verplicht": v} for p, v in partijen]}).insert(ignore_permissions=True)


def maak(zaad: int = 2026) -> dict:
	"""Een woonwijk met typen, opties, bouwnummers, wensen en goedkeuringen. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	bedrijf = next((b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "bouw" and frappe.db.exists("Company", b["naam"])), None)
	if not bedrijf:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	kopers.na_migratie()
	if frappe.db.exists("Project", {"project_name": PROJECT}):
		return {"bestond_al": True}
	rng = random.Random(f"{zaad}-kopers")
	_regels()
	project = frappe.get_doc({"doctype": "Project", "project_name": PROJECT, "company": bedrijf, "status": "Open", "expected_start_date": add_days(today(), -60), "expected_end_date": add_days(today(), 300)}).insert(ignore_permissions=True).name
	types, ids = {}, {}
	for naam, b, d, prijs, tekst in (("A", 5.4, 9.6, 389000, "Tussenwoning, 122 m², drie slaapkamers."), ("C", 6.0, 10.2, 449000, "Hoekwoning, 138 m², drie slaapkamers en een zolder.")):
		model, ids[naam] = _model(naam, b, d)
		types[naam] = frappe.get_doc({"doctype": "Woningtype", "typenaam": naam, "project": project, "basisprijs": prijs, "omschrijving": tekst, "model": demo_vastgoed._bestand(f"Noorderveld woningtype {naam}.ifc", model, None)}).insert(ignore_permissions=True).name
		for code, titel, categorie, optieprijs, groep, dagen, omschrijving in OPTIES:
			frappe.get_doc(
				{"doctype": "Kopersoptie", "code": f"{naam}-{code}", "titel": titel, "woningtype": types[naam], "categorie": categorie, "prijs": optieprijs if naam == "A" else round(optieprijs * 1.08, -1), "keuzegroep": groep, "sluitingsdatum": add_days(today(), dagen), "omschrijving": omschrijving}
			).insert(ignore_permissions=True)
	klanten = frappe.get_all("Customer", filters={"disabled": 0}, pluck="name", order_by="name", limit=8)
	bouwnummers = {}
	for n in range(12):
		type_ = "C" if n in (1, 6, 7, 11) else "A"
		koper = klanten[n] if n < len(klanten) else None
		doc = frappe.get_doc({"doctype": "Bouwnummer", "nummer": str(101 + n), "project": project, "woningtype": types[type_], "adres": f"Noorderveldlaan {2 * n + 1}", "koper": koper, "status": "Verkocht" if koper else ("In optie" if n == 8 else "Te koop")})
		doc.insert(ignore_permissions=True)
		bouwnummers[101 + n] = (doc.name, type_, koper)

	# Wat de kopers kozen. De meeste keuzes zijn door de koper bevestigd; een paar wachten nog op hem.
	uit = {"project": project, "bouwnummers": len(bouwnummers), "opties_gekozen": 0, "wensen": 0}
	for nummer, (naam, type_, koper) in bouwnummers.items():
		if not koper:
			continue
		lijst = {o.code.split("-", 1)[1]: o.name for o in frappe.get_all("Kopersoptie", filters={"woningtype": types[type_]}, fields=["name", "code"])}
		keuzes = [rng.choice(("K1", "K2", "K2", "K3"))] + rng.sample(["U1", "U2", "D1", "D2", "I1", "B1", "E1", "E2", "A1"], rng.randint(1, 4))
		if "U1" in keuzes and "U2" in keuzes:
			keuzes.remove("U1")
		for i, code in enumerate(keuzes):
			gekozen = kopers.kies_optie(naam, lijst[code])
			uit["opties_gekozen"] += 1
			if not (nummer in (102, 105) and i == len(keuzes) - 1):
				kopers.keur(gekozen["wijziging"], partij="Koper")

	# De eigen wensen bij bouwnummer 102, aangewezen in het model van type C.
	bn102 = bouwnummers[102][0]
	klaar = kopers.wens(bn102, "Wandcontactdoos woonkamer 60 cm naar links", omschrijving="De kast komt tegen deze wand.", element_globalid=ids["C"]["Wandcontactdoos woonkamer 2"], element_naam="Wandcontactdoos woonkamer 2", dx=-600)["wijziging"]
	kopers.zet_prijs(klaar, 185)
	kopers.keur(klaar, partij="Koper")
	kopers.keur(klaar, partij="Projectleider")
	kopers.wens(bn102, "Lichtschakelaar hal hoger en verder van de deur", element_globalid=ids["C"]["Lichtschakelaar hal"], element_naam="Lichtschakelaar hal", dy=400, dz=150)
	bij_koper = kopers.wens(bn102, "Wandcontactdoos keuken naar het kookeiland", omschrijving="In de vloer, onder het eiland.", element_globalid=ids["C"]["Wandcontactdoos keuken 2"], element_naam="Wandcontactdoos keuken 2", dx=-1800, dz=-300)["wijziging"]
	kopers.zet_prijs(bij_koper, 640)
	kopers.keur(bij_koper, partij="Projectleider")
	kopers.wens(bn102, "Dubbele deur naar de tuin in plaats van een schuifpui", dien=0)
	uit["wensen"] = 4

	# Het model van een leverancier: er komt pas iets in het model van de wijk als constructeur en architect akkoord zijn.
	leverancier = frappe.get_doc({"doctype": "Wijziging", "soort": "Modelwijziging", "titel": "Prefab betonwanden blok 1, versie 2 van de leverancier", "project": project, "omschrijving": f"Sparingen aangepast na de eerste controle. {demo.MERK}.", "linked_doctype": "Project", "linked_name": project})
	leverancier.insert(ignore_permissions=True)
	kopers.dien_in(leverancier.name)
	kopers.keur(leverancier.name, partij="Constructeur")

	# De koper van bouwnummer 102 kan in het portaal kijken en akkoord geven.
	if not frappe.db.exists("Portaaltoegang", {"project": project, "email": KOPER_EMAIL}):
		frappe.get_doc({"doctype": "Portaaltoegang", "project": project, "klant": bouwnummers[102][2], "rol": "Koper", "email": KOPER_EMAIL, "actief": 1}).insert(ignore_permissions=True)
	frappe.db.commit()
	frappe.clear_messages()
	uit["bn102"] = bn102
	uit["per_status"] = dict(frappe.db.sql("select status, count(*) from `tabWijziging` group by status"))
	return uit
