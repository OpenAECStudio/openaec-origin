"""Het demonstratiebedrijf, deel magazijn: de aannemer heeft een werf en op zijn grootste werken een container.

Wat dit laat zien (module Voorraad en magazijn, `docs/voorraad-en-magazijn.md`):

- **wie voorraad bijhoudt en wie niet**: de aannemer en de houthandel wel, de holding, het ingenieursbureau en de
  andere bedrijven van de groep niet. Dat staat per bedrijf in de Bedrijfsinstellingen;
- **artikel en product**: bij een artikel (spaanplaatschroef 4x40) horen de verpakkingen die ervan gekocht zijn, elk
  met een eigen code. De merken en codes zijn verzonnen; de codes beginnen met 29, een reeks die buiten de winkel
  niet voorkomt;
- **de werf** met de voorraad van de aannemer, en op de vier grootste lopende werken een **container**, gevuld uit
  een standaardvoorraad;
- **verbruik**: de afgelopen weken is er per werkdag uit de containers gepakt, op het project. Wat veel gebruikt
  wordt, raakt op: daar gaat het besteladvies van de volgende stap over.

Alles is concept, net als de rest van het demonstratiebedrijf: de mutaties staan klaar, maar er ligt nog niets. Met
`boek=1` worden ze in volgorde van datum geboekt, en ligt de voorraad er echt.

    bench --site <site> execute openaec_bouw.demo_magazijn.maak
    bench --site <site> execute openaec_bouw.demo_magazijn.maak --kwargs "{'boek': 1}"
"""

import datetime
import random

import frappe
from frappe.utils import flt, getdate, today

from openaec_bouw import bedrijfsinstellingen, demo, profiel, voorraad

HOUDT_VOORRAAD = ("bouw", "hout")
WERF = "Werf Zwolle"
GROEPEN = ("Bevestigingsmiddelen", "Lijm en kit", "Plaat en hout", "Afdichting en folie", "Bescherming en hulpmiddelen")
SJABLOON = "Container woningbouw"
SJABLOON_KLEIN = "Container renovatie"
CONTAINERS = 4
WERKDAGEN = 30  # zoveel werkdagen verbruik uit de containers

# (code, artikel, groep, eenheid, in de container, hoe hard het loopt, [(merk, product, verpakking, aantal erin, prijs)])
# "In de container" telt in verpakkingen van het eerste product; vanaf 0,8 loopt een artikel hard.
ARTIKELEN = [
	("BM-SP440", "Spaanplaatschroef 4x40 RVS", 0, "stuk", 10, 0.9, [("Hanzefix", "Hanzefix spaanplaatschroef 4x40 A2 doos 200", "doos", 200, 11.80), ("Bouwbasis", "Bouwbasis spaanplaatschroef 4x40 RVS emmer 1000", "emmer", 1000, 49.50)]),
	("BM-SP550", "Spaanplaatschroef 5x50 RVS", 0, "stuk", 10, 0.8, [("Hanzefix", "Hanzefix spaanplaatschroef 5x50 A2 doos 200", "doos", 200, 15.40)]),
	("BM-SP680", "Spaanplaatschroef 6x80 verzinkt", 0, "stuk", 8, 0.5, [("Hanzefix", "Hanzefix spaanplaatschroef 6x80 verzinkt doos 100", "doos", 100, 13.90)]),
	("BM-TS8160", "Tellerkopschroef 8x160", 0, "stuk", 6, 0.4, [("Hanzefix", "Hanzefix tellerkopschroef 8x160 doos 50", "doos", 50, 24.60)]),
	("BM-GK3525", "Gipsplaatschroef 3,5x25", 0, "stuk", 8, 0.7, [("Bouwbasis", "Bouwbasis gipsplaatschroef 3,5x25 doos 1000", "doos", 1000, 9.80)]),
	("BM-DN2865", "Draadnagel 2,8x65", 0, "kg", 6, 0.3, [("Bouwbasis", "Bouwbasis draadnagel 2,8x65 doos 5 kg", "doos", 5, 17.20)]),
	("BM-ST3490", "Stripnagel 3,1x90 34 graden", 0, "stuk", 8, 0.6, [("Noordnail", "Noordnail stripnagel 3,1x90 doos 2200", "doos", 2200, 46.00)]),
	("BM-KA1090", "Keilanker M10x90", 0, "stuk", 4, 0.2, [("Hanzefix", "Hanzefix keilanker M10x90 doos 50", "doos", 50, 21.30)]),
	("BM-PL850", "Nylon plug 8x40", 0, "stuk", 4, 0.3, [("Hanzefix", "Hanzefix nylon plug 8x40 doos 100", "doos", 100, 6.40)]),
	("BM-HV90", "Hoekanker 90x90x65", 0, "stuk", 3, 0.2, [("Bouwbasis", "Bouwbasis hoekanker 90x90x65 doos 50", "doos", 50, 28.50)]),
	("LK-PUR750", "PUR-schuim pistool 750 ml", 1, "stuk", 24, 2.2, [("Veluwekit", "Veluwekit PUR-schuim pistool 750 ml", "bus", 1, 6.95), ("Veluwekit", "Veluwekit PUR-schuim pistool 750 ml doos 12", "doos", 12, 78.00)]),
	("LK-SILTR", "Siliconenkit transparant 310 ml", 1, "stuk", 24, 1.4, [("Veluwekit", "Veluwekit siliconenkit transparant 310 ml", "koker", 1, 4.85)]),
	("LK-ACRWIT", "Acrylaatkit wit 310 ml", 1, "stuk", 24, 1.8, [("Veluwekit", "Veluwekit acrylaatkit wit 310 ml", "koker", 1, 2.35)]),
	("LK-MONT", "Montagekit 290 ml", 1, "stuk", 24, 1.6, [("Noordlijm", "Noordlijm montagekit 290 ml", "koker", 1, 7.40)]),
	("LK-HLD3", "Houtlijm D3 750 g", 1, "stuk", 6, 0.3, [("Noordlijm", "Noordlijm houtlijm D3 fles 750 g", "fles", 1, 8.90)]),
	("LK-PURR", "PUR-reiniger 500 ml", 1, "stuk", 6, 0.3, [("Veluwekit", "Veluwekit PUR-reiniger 500 ml", "bus", 1, 5.60)]),
	("PH-OSB18", "OSB3 18 mm 2440x1220", 2, "stuk", 20, 0.9, [("IJsselplaat", "IJsselplaat OSB3 18 mm 2440x1220", "plaat", 1, 19.50)]),
	("PH-UND9", "Underlayment 9 mm 2440x1220", 2, "stuk", 12, 0.5, [("IJsselplaat", "IJsselplaat underlayment vuren 9 mm 2440x1220", "plaat", 1, 21.80)]),
	("PH-VUR4470", "Vuren regel 44x70 lengte 3,0 m", 2, "stuk", 30, 2.0, [("IJsselplaat", "Vuren geschaafd 44x70 3,0 m", "stuk", 1, 6.10)]),
	("PH-PAN2248", "Panlat 22x48 lengte 3,0 m bundel", 2, "stuk", 40, 1.2, [("IJsselplaat", "Panlat geïmpregneerd 22x48 3,0 m bundel 10", "bundel", 10, 21.00)]),
	("AF-DPC30", "DPC-folie 300 mm rol 30 m", 3, "stuk", 4, 0.2, [("Kampertape", "Kampertape DPC-folie 300 mm rol 30 m", "rol", 1, 14.20)]),
	("AF-DAMP", "Dampremmende folie 4x25 m", 3, "stuk", 3, 0.15, [("Kampertape", "Kampertape dampremmende folie 4x25 m", "rol", 1, 62.00)]),
	("AF-TAPE60", "Luchtdichtingstape 60 mm rol 25 m", 3, "stuk", 12, 0.6, [("Kampertape", "Kampertape luchtdichtingstape 60 mm rol 25 m", "rol", 1, 18.90)]),
	("AF-COMP15", "Compriband 15 mm rol 8 m", 3, "stuk", 10, 0.5, [("Kampertape", "Kampertape compriband 15/5-12 rol 8 m", "rol", 1, 9.30)]),
	("BH-HNDL", "Werkhandschoen maat 10", 4, "paar", 24, 0.8, [("Zwolsafe", "Zwolsafe werkhandschoen nitril maat 10 bundel 12", "bundel", 12, 19.80)]),
	("BH-STOF", "Stofmasker FFP2", 4, "stuk", 20, 0.5, [("Zwolsafe", "Zwolsafe stofmasker FFP2 doos 20", "doos", 20, 23.50)]),
	("BH-ZAAG", "Zaagblad reciprozaag hout 225 mm", 4, "stuk", 10, 0.3, [("Zwolsafe", "Zwolsafe reciprozaagblad hout 225 mm set 5", "set", 5, 16.40)]),
	("BH-BIT", "Bit PZ2 50 mm", 4, "stuk", 20, 0.4, [("Hanzefix", "Hanzefix bit PZ2 50 mm set 10", "set", 10, 12.70)]),
	("BH-AFVAL", "Puinzak 60 l", 4, "stuk", 50, 1.0, [("Bouwbasis", "Bouwbasis puinzak 60 l rol 25", "rol", 25, 11.90)]),
]
KLEIN = {"BM-SP440", "BM-SP550", "BM-GK3525", "BM-PL850", "LK-PUR750", "LK-SILTR", "LK-ACRWIT", "LK-MONT", "PH-OSB18", "AF-TAPE60", "BH-HNDL", "BH-STOF", "BH-AFVAL"}


def _ean(volgnummer: int) -> str:
	"""Een geldige EAN-13 uit de reeks 29, die buiten de winkel niet voorkomt."""
	kern = f"2990000{volgnummer:05d}"
	som = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(kern)))
	return kern + str((10 - som % 10) % 10)


def _stamgegevens() -> int:
	wortel = frappe.db.get_value("Item Group", {"is_group": 1, "parent_item_group": ("in", ["", None])}, "name")
	if not frappe.db.exists("Item Group", "Grijpvoorraad bouwplaats"):
		frappe.get_doc({"doctype": "Item Group", "item_group_name": "Grijpvoorraad bouwplaats", "parent_item_group": wortel, "is_group": 1}).insert()
	for groep in GROEPEN:
		if not frappe.db.exists("Item Group", groep):
			frappe.get_doc({"doctype": "Item Group", "item_group_name": groep, "parent_item_group": "Grijpvoorraad bouwplaats"}).insert()
	for eenheid in {a[3] for a in ARTIKELEN}:
		if not frappe.db.exists("UOM", eenheid):
			frappe.get_doc({"doctype": "UOM", "uom_name": eenheid}).insert()
	producten, volgnummer = 0, 0
	for code, naam, groep, eenheid, _in, _dag, verpakkingen in ARTIKELEN:
		eerste = verpakkingen[0]
		if not frappe.db.exists("Item", code):
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": code,
					"item_name": naam,
					"description": naam,
					"item_group": GROEPEN[groep],
					"stock_uom": eenheid,
					"is_stock_item": 1,
					"include_item_in_manufacturing": 0,
					"valuation_rate": round(eerste[4] / eerste[3], 4),
					"valuation_method": "Moving Average",
				}
			).insert()
		for merk, productnaam, verpakking, aantal, prijs in verpakkingen:
			volgnummer += 1
			if frappe.db.exists("Voorraadproduct", {"ean": _ean(volgnummer)}):
				continue
			frappe.get_doc(
				{
					"doctype": "Voorraadproduct",
					"productnaam": productnaam,
					"artikel": code,
					"ean": _ean(volgnummer),
					"merk": merk,
					"verpakking": verpakking,
					"aantal_per_verpakking": aantal,
					"laatste_prijs": prijs,
					"opmerking": demo.MERK,
				}
			).insert()
			producten += 1
	for titel, codes in ((SJABLOON, None), (SJABLOON_KLEIN, KLEIN)):
		if not frappe.db.exists("Standaardvoorraad", titel):
			regels = [{"artikel": a[0], "aantal": (a[4] if codes is None else max(1, a[4] // 2)) * a[6][0][3]} for a in ARTIKELEN if codes is None or a[0] in codes]
			frappe.get_doc({"doctype": "Standaardvoorraad", "titel": titel, "omschrijving": demo.MERK, "regels": regels}).insert()
	frappe.clear_messages()
	return producten


def _richt_in(bedrijf: str) -> None:
	"""Voorraad in het grootboek, tegen de gemiddelde inkoopprijs, op de rekeningen van het schema."""
	waarden = {"enable_perpetual_inventory": 1, "valuation_method": "Moving Average"}
	for veld, nummer in (("default_inventory_account", "3010"), ("stock_adjustment_account", "7900"), ("stock_received_but_not_billed", "1800")):
		if not frappe.db.get_value("Company", bedrijf, veld):
			waarden[veld] = demo._rek(bedrijf, nummer)
	frappe.db.set_value("Company", bedrijf, waarden)


def _magazijn(bedrijf: str, naam: str, project: str | None = None, sjabloon: str | None = None) -> str:
	bestaand = frappe.db.get_value("Warehouse", {"company": bedrijf, "warehouse_name": naam}, "name")
	if bestaand:
		return bestaand
	return frappe.get_doc(
		{
			"doctype": "Warehouse",
			"warehouse_name": naam,
			"company": bedrijf,
			"parent_warehouse": voorraad._wortelmagazijn(bedrijf),
			"bouw_project": project,
			"bouw_standaardvoorraad": sjabloon,
		}
	).insert().name


def _mutatie(bedrijf: str, soort: str, datum: datetime.date, tijd: str, regels: list[dict], tekst: str, project: str | None = None, scanner: bool = False):
	return frappe.get_doc(
		{
			"doctype": "Stock Entry",
			"stock_entry_type": soort,
			"purpose": soort,
			"company": bedrijf,
			"project": project,
			"posting_date": datum.isoformat(),
			"posting_time": tijd,
			"set_posting_time": 1,
			"bouw_uit_scanner": 1 if scanner else 0,
			"remarks": f"{tekst}. {demo.MERK}",
			"items": regels,
		}
	).insert()


def _werkdagen(tot: datetime.date, aantal: int) -> list[datetime.date]:
	dagen, dag = [], tot
	while len(dagen) < aantal:
		dag -= datetime.timedelta(days=1)
		if dag.weekday() < 5:
			dagen.append(dag)
	return list(reversed(dagen))


def maak(zaad: int = 2026, boek: int | str = 0) -> dict:
	"""Zet de module aan, laat de aannemer en de houthandel voorraad bijhouden, en geeft de aannemer een werf en
	containers met verbruik. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	boek = frappe.utils.cint(boek) == 1
	voorraad.na_migratie()
	if not voorraad.aan():
		profiel.zet_module(voorraad.MODULE, 1)
	bedrijven = {b["sleutel"]: b["naam"] for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])}
	if "bouw" not in bedrijven:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	for sleutel, naam in bedrijven.items():
		bedrijfsinstellingen.voor(naam)
		frappe.db.set_value("Bedrijfsinstellingen", naam, "voorraadbeheer", 1 if sleutel in HOUDT_VOORRAAD else 0)
	bouw = bedrijven["bouw"]
	uit = {"houdt_voorraad": [bedrijven[s] for s in HOUDT_VOORRAAD if s in bedrijven], "producten": _stamgegevens()}
	if frappe.db.exists("Stock Entry", {"company": bouw, "remarks": ("like", f"%{demo.MERK}%"), "docstatus": ("<", 2)}):
		uit["mutaties"] = "bestond al"
		profiel._vastleggen()
		return uit
	_richt_in(bouw)
	rng = random.Random(f"{zaad}-magazijn")
	vandaag = getdate(today())
	dagen = _werkdagen(vandaag, WERKDAGEN)
	werf = _magazijn(bouw, WERF)
	projecten = frappe.get_all("Project", filters={"company": bouw, "status": "Open"}, fields=["name", "project_name"], order_by="estimated_costing desc, name", limit_page_length=CONTAINERS)
	per = {a[0]: a[6][0][3] for a in ARTIKELEN}
	prijs = {a[0]: a[6][0][4] / a[6][0][3] for a in ARTIKELEN}
	mutaties = []

	# De werf: ruim genoeg voor de containers, de eigen grijpvoorraad en de aanvulling van halverwege.
	begin = dagen[0] - datetime.timedelta(days=21)
	ruim = len(projecten) + 3
	mutaties.append(
		_mutatie(bouw, "Material Receipt", begin, "07:30:00", [{"item_code": a[0], "qty": a[4] * ruim * per[a[0]], "t_warehouse": werf, "basic_rate": round(prijs[a[0]], 4)} for a in ARTIKELEN], "Beginvoorraad van de werf")
	)
	containers = []
	for n, p in enumerate(projecten):
		klein = n == len(projecten) - 1 and len(projecten) > 1  # het kleinste werk krijgt de kleine container
		sjabloon = SJABLOON_KLEIN if klein else SJABLOON
		naam = f"Bouwplaats {p.project_name or p.name}"[:120]
		container = _magazijn(bouw, naam, p.name, sjabloon)
		inhoud = {a[0]: (max(1, a[4] // 2) if klein else a[4]) * per[a[0]] for a in ARTIKELEN if not klein or a[0] in KLEIN}
		mutaties.append(
			_mutatie(
				bouw, "Material Transfer", dagen[0] - datetime.timedelta(days=3 + n), "08:15:00",
				[{"item_code": code, "qty": aantal, "s_warehouse": werf, "t_warehouse": container, "project": p.name} for code, aantal in inhoud.items()],
				f"Standaardvoorraad {sjabloon} voor {naam}", p.name,
			)
		)
		containers.append(frappe._dict(naam=container, project=p.name, ligt=dict(inhoud), druk=rng.uniform(0.7, 1.3)))

	# Elke werkdag wordt er gepakt. Wat op is, is op: dan pakt niemand het meer tot de aanvulling.
	gepakt = 0
	for nummer, dag in enumerate(dagen):
		for c in containers:
			regels = []
			for code, _naam, _groep, _eenheid, inhoud_, per_dag, _v in ARTIKELEN:
				if code not in c.ligt:
					continue
				# In dertig werkdagen gaat van wat hard loopt ongeveer de hele container op, van de rest een derde tot
				# twee derde. Een druk werk pakt meer: daar raakt het een en ander op vóór de aanvulling.
				per_keer = max(1, round(inhoud_ / 12))
				deel = (rng.uniform(0.65, 0.95) if per_dag >= 0.8 else rng.uniform(0.3, 0.6)) * c.druk
				if rng.random() > min(0.9, inhoud_ * deel / (WERKDAGEN * per_keer)):
					continue
				aantal = min(c.ligt[code], per_keer * per[code])
				if aantal <= 0:
					continue
				c.ligt[code] -= aantal
				regels.append({"item_code": code, "qty": aantal, "s_warehouse": c.naam, "project": c.project})
			if regels:
				mutaties.append(_mutatie(bouw, "Material Issue", dag, f"{rng.randint(7, 15):02d}:{rng.randint(0, 59):02d}:00", regels, "Gepakt met de scanner", c.project, scanner=True))
				gepakt += len(regels)
		if nummer == WERKDAGEN // 2 and containers:
			# Halverwege vult de werf de drukste container aan met wat daar het snelst gaat.
			c = max(containers, key=lambda x: x.druk)
			aanvulling = {a[0]: (a[4] // 2 or 1) * per[a[0]] for a in ARTIKELEN if a[5] >= 0.8 and a[0] in c.ligt}
			mutaties.append(
				_mutatie(bouw, "Material Transfer", dag, "16:30:00", [{"item_code": k, "qty": v, "s_warehouse": werf, "t_warehouse": c.naam, "project": c.project} for k, v in aanvulling.items()], "Aanvulling vanaf de werf", c.project)
			)
			for k, v in aanvulling.items():
				c.ligt[k] += v
	uit.update({"magazijnen": 1 + len(containers), "mutaties": len(mutaties), "gepakt": gepakt, "geboekt": 0})
	if boek:
		# In volgorde van datum en tijd, zodat de voorraad nooit negatief wordt.
		for se in sorted(mutaties, key=lambda m: (str(m.posting_date), str(m.posting_time))):
			se.submit()
			uit["geboekt"] += 1
		uit["waarde"] = round(sum(flt(b.stock_value) for b in frappe.get_all("Bin", filters={"warehouse": ("in", [werf] + [c.naam for c in containers])}, fields=["stock_value"])), 2)
		uit["op"] = sorted(code for c in containers for code, rest in c.ligt.items() if rest <= 0)
	frappe.clear_messages()
	profiel._vastleggen()
	return uit
