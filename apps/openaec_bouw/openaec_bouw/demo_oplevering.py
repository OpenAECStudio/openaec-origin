"""Het demonstratiebedrijf, deel oplevering: inkoop goedkeuren, opleveren en nazorg.

Bij de aannemer van de groep (`demo.BEDRIJVEN`, sleutel "bouw"):

- **inkoop goedkeuren**: de grenzen in de Bedrijfsinstellingen (akkoord van de projectleider vanaf € 2.500, van de
  budgethouder vanaf € 50.000), een budgethouder en drie projectleiders met een account, en een twintigtal
  conceptfacturen van onderaannemers in elke stand: akkoord nodig, wacht op akkoord, goedgekeurd en afgekeurd. Alleen
  de velden van de goedkeuring worden gezet; de facturen zelf blijven concepten zoals ze waren;
- **opleveringen** in de woonwijk van `demo_kopers` (Woonwijk Noorderveld): drie woningen zijn opgeleverd (voorschouw
  en oplevering getekend, met punten, meterstanden en sleutels; van één is de onderhoudstermijn voorbij), één woning
  heeft de vooroplevering gehad en de oplevering staat gepland, en bij twee loopt de voorschouw. De wijk krijgt een
  begindatum die daarbij past;
- **garantietermijnen** van het project (dak, schilderwerk, installaties, hang- en sluitwerk, keukenapparatuur,
  constructie) en een meldlink bij de opgeleverde woningen;
- **meldingen na de oplevering**: negen meldingen van bewoners bij de opgeleverde woningen, nieuw, doorgezet naar een
  onderaannemer (één te laat) en opgelost.

Alles is verzonnen: de namen, de adressen op `noorderkade.example`, de meterstanden en de gebreken. Opnieuw draaien
maakt niets dubbel: elk deel slaat zichzelf over als het er al staat.

    bench --site <site> execute openaec_bouw.demo_oplevering.maak
"""

import base64
import random
import struct
import zlib

import frappe
from frappe.utils import add_days, getdate, today

from openaec_bouw import bedrijfsinstellingen, demo, demo_kopers, inkoopgoedkeuring, kopers, nazorg

DOMEIN = "noorderkade.example"
BUDGETHOUDER = (f"budgethouder@{DOMEIN}", "Budgethouder", "Noorderkade")
GRENS_PROJECTLEIDER, GRENS_BUDGETHOUDER = 2500, 50000
BEGIN_WIJK = 420  # dagen geleden: de eerste woningen zijn al opgeleverd

# (bouwnummer, stap, dagen geleden (negatief: nog te komen), status, uitkomst, punten). Een punt: (omschrijving, plek,
# soort, met onderaannemer, hersteld).
G, N, O = "Gebrek", "Nog uit te voeren", "Opmerking"
OPNAMES = [
	("101", "Voorschouw", 221, "Getekend", None, [("Kras in het glas van de schuifpui", "Woonkamer", G, True, True), ("Kitvoeg bij het aanrecht ontbreekt", "Keuken", N, False, True), ("Plint los achter de deur", "Slaapkamer 1", G, False, True)]),
	("101", "Oplevering", 200, "Getekend", "Aanvaard met punten", [("Deur van de berging klemt", "Berging", G, False, True), ("Afzuigkap maakt een bromgeluid", "Keuken", G, True, True), ("Tuinpad nog niet aangevuld", "Tuin", N, False, True)]),
	("102", "Voorschouw", 138, "Getekend", None, [("Stucwerk beschadigd bij de trap", "Hal", G, True, True), ("Wandcontactdoos zit scheef", "Woonkamer", G, True, False), ("Thermostaat nog niet ingesteld", "Woonkamer", N, True, True)]),
	("102", "Oplevering", 120, "Getekend", "Aanvaard met punten", [("Wandcontactdoos zit scheef", "Woonkamer", G, True, True), ("Schilderwerk kozijn achtergevel bijwerken", "Achtergevel", G, True, False), ("De koper krijgt de sleutel van de berging na het herstel", "", O, False, False)]),
	("103", "Voorschouw", 52, "Getekend", None, [("Tegel gebarsten naast de douchegoot", "Badkamer", G, True, True), ("Dorpel van de voordeur beschadigd", "Hal", G, False, False)]),
	("103", "Oplevering", 35, "Getekend", "Aanvaard met punten", [("Dorpel van de voordeur beschadigd", "Hal", G, False, False), ("Ventilatierooster ontbreekt", "Slaapkamer 2", N, True, False), ("Voeg in het metselwerk naast de voordeur", "Voorgevel", G, True, True)]),
	("104", "Voorschouw", 24, "Getekend", None, [("Deurkruk van de badkamer zit los", "Badkamer", G, False, True), ("Lichtschakelaar op de overloop werkt niet", "Overloop", G, True, False), ("Vensterbank beschadigd", "Slaapkamer 1", G, False, False)]),
	("104", "Vooroplevering", 6, "Getekend", None, [("Lichtschakelaar op de overloop werkt niet", "Overloop", G, True, True), ("Vensterbank beschadigd", "Slaapkamer 1", G, False, False)]),
	("104", "Oplevering", -9, "Gepland", None, [("Vensterbank beschadigd", "Slaapkamer 1", G, False, False)]),
	("105", "Voorschouw", 2, "Opgenomen", None, [("Kozijn van de achterdeur sluit niet aan", "Keuken", G, True, False), ("Tegelwerk in het toilet niet gevoegd", "Toilet", N, True, False), ("Buitenkraan ontbreekt", "Achtergevel", N, True, False), ("De koper vraagt naar de kleur van de plinten", "", O, False, False)]),
	("106", "Voorschouw", -6, "Gepland", None, []),
]
# (onderdeel, maanden, garantie van, voorwaarden)
TERMIJNEN = [
	("Afstellen van hang- en sluitwerk", 3, "Eigen bedrijf", "Eenmalig nastellen van deuren en ramen."),
	("Schilderwerk buiten", 24, "Onderaannemer", "Bij onderhoud volgens het onderhoudsadvies."),
	("Installaties: verwarming en ventilatie", 24, "Onderaannemer", "Jaarlijks onderhoud door een erkend installateur."),
	("Keukenapparatuur", 24, "Fabrikant", "Volgens de voorwaarden van de fabrikant; melden met het serienummer."),
	("Dakbedekking", 120, "Onderaannemer", "Waterdichtheid van het dak."),
	("Constructie en fundering", 72, "Waarborgregeling", "Ernstige gebreken volgens de garantieregeling van de woning."),
]
# (bouwnummer, dagen geleden, onderwerp, plek, via, stand, dagen tot herstel vanaf vandaag, oplossing)
MELDINGEN = [
	("101", 170, "De voordeur klemt bij warm weer", "Hal", "Portaal", "Opgelost", None, "Deur nagesteld en de sluitkom verzet."),
	("101", 96, "Scheurtje in het stucwerk boven de trap", "Overloop", "Meldlink", "Opgelost", None, "Krimpscheur gevuld en bijgewerkt; valt onder de onderhoudstermijn."),
	("101", 9, "De mechanische ventilatie maakt een fluitend geluid", "Badkamer", "Meldlink", "Doorgezet", 12, None),
	("101", 3, "Kitvoeg van de douche laat los", "Badkamer", "Portaal", "Nieuw", None, None),
	("102", 88, "Radiator op zolder wordt niet warm", "Zolder", "Bedrijf", "Opgelost", None, "Ontlucht en de afsluiter vervangen door de installateur."),
	("102", 31, "Lekkage bij de dakgoot aan de achterzijde", "Achtergevel", "Meldlink", "Doorgezet", -6, None),
	("102", 14, "Schuifpui loopt zwaar", "Woonkamer", "Portaal", "Doorgezet", 9, None),
	("103", 12, "Vloerverwarming in de keuken blijft koud", "Keuken", "Meldlink", "Doorgezet", 4, None),
	("103", 1, "Stopcontact in de berging werkt niet", "Berging", "Meldlink", "Nieuw", None, None),
]
BEWONERS = ("De bewoner", "Een huisgenoot van de bewoner")


def krabbel(zaad: str) -> str:
	"""Een verzonnen handtekening: een grillige lijn als klein PNG-plaatje (`data:`-adres), zonder andere pakketten."""
	rng, b, h = random.Random(zaad), 220, 70
	beeld = [bytearray(b"\xff" * b) for _ in range(h)]
	y = h / 2
	for x in range(8, b - 8):
		y = min(max(y + rng.uniform(-3.2, 3.2) + (h / 2 - y) * 0.04, 6), h - 7)
		for dy in (0, 1):
			beeld[int(y) + dy][x] = 0x1A

	def blok(soort: bytes, inhoud: bytes) -> bytes:
		return struct.pack(">I", len(inhoud)) + soort + inhoud + struct.pack(">I", zlib.crc32(soort + inhoud) & 0xFFFFFFFF)

	png = b"\x89PNG\r\n\x1a\n" + blok(b"IHDR", struct.pack(">IIBBBBB", b, h, 8, 0, 0, 0, 0)) + blok(b"IDAT", zlib.compress(b"".join(b"\x00" + bytes(rij) for rij in beeld))) + blok(b"IEND", b"")
	return "data:image/png;base64," + base64.b64encode(png).decode()


def _gebruiker(adres: str, voornaam: str, achternaam: str, rollen: list[str]) -> str:
	if not frappe.db.exists("User", adres):
		frappe.get_doc({"doctype": "User", "email": adres, "first_name": voornaam, "last_name": achternaam, "send_welcome_email": 0, "roles": [{"role": r} for r in rollen if frappe.db.exists("Role", r)]}).insert(ignore_permissions=True)
	return adres


def _onderaannemers(bedrijf: str) -> list[str]:
	"""De onderaannemers van de aannemer: de leveranciers met facturen op een rekening die met 71 begint (zoals in
	`demo_contractgeld`), anders de leveranciers met de meeste facturen."""
	rijen = frappe.db.sql(
		"""select p.supplier from `tabPurchase Invoice` p join `tabPurchase Invoice Item` i on i.parent = p.name join `tabAccount` a on a.name = i.expense_account
		where p.company = %s and p.docstatus < 2 and a.account_number like '71%%' group by p.supplier order by count(*) desc, p.supplier limit 6""",
		bedrijf,
	) or frappe.db.sql("select supplier from `tabPurchase Invoice` where company = %s and docstatus < 2 group by supplier order by count(*) desc, supplier limit 6", bedrijf)
	return [r[0] for r in rijen]


def _inkoop(bedrijf: str) -> dict:
	"""De grenzen, wie tekent, en een twintigtal conceptfacturen in elke stand."""
	uit = {"projectleiders": 0, "facturen": 0}
	if not frappe.db.has_column("Purchase Invoice", "xyz_akkoord_status") or frappe.db.exists("Purchase Invoice", {"company": bedrijf, "xyz_akkoord_status": ("in", (inkoopgoedkeuring.WACHT, inkoopgoedkeuring.GOED, inkoopgoedkeuring.AF))}):
		return uit
	budgethouder = _gebruiker(*BUDGETHOUDER, ["Accounts Manager", "Purchase Manager"])
	bedrijfsinstellingen.voor(bedrijf)
	frappe.db.set_value("Bedrijfsinstellingen", bedrijf, {"inkoop_akkoord_order": 1, "inkoop_akkoord_factuur": 1, "inkoop_factuur_op_order_vrij": 1, "inkoop_grens_projectleider": GRENS_PROJECTLEIDER,
		"inkoop_grens_budgethouder": GRENS_BUDGETHOUDER, "inkoop_budgethouder": budgethouder})
	# De projectleiders van de drie projecten met de meeste conceptfacturen krijgen een account.
	projecten = frappe.db.sql(
		"""select p.name, p.xyz_projectleider from `tabProject` p join `tabPurchase Invoice` f on f.project = p.name
		where p.company = %s and f.docstatus = 0 and p.xyz_projectleider is not null group by p.name, p.xyz_projectleider order by count(*) desc, p.name limit 3""",
		bedrijf, as_dict=True,
	)
	for p in projecten:
		m = frappe.db.get_value("Employee", p.xyz_projectleider, ["name", "first_name", "last_name", "user_id"], as_dict=True)
		if m and not m.user_id:
			# Het adres uit het personeelsnummer: altijd geldig, ook bij een naam met een accent.
			adres = f"projectleider.{frappe.scrub(m.name).replace('_', '-')}@{DOMEIN}"
			frappe.db.set_value("Employee", m.name, "user_id", _gebruiker(adres, m.first_name, m.last_name, ["Projects Manager", "Employee"]), update_modified=False)
			uit["projectleiders"] += 1
	facturen = frappe.get_all("Purchase Invoice", filters={"company": bedrijf, "docstatus": 0, "is_return": 0, "project": ("in", [p.name for p in projecten] or [""]), "base_net_total": (">=", GRENS_PROJECTLEIDER)},
		pluck="name", order_by="posting_date desc, name desc", limit=20)
	redenen = ("De eenheidsprijs wijkt af van de opdracht; graag een creditnota voor het verschil.", "Het meerwerk op deze factuur is niet opgedragen.")
	for n, naam in enumerate(facturen):
		doc = frappe.get_doc("Purchase Invoice", naam)
		r = inkoopgoedkeuring.regel(doc)
		if not r.nodig or not r.van:
			continue
		doc.db_set({"xyz_akkoord_status": inkoopgoedkeuring.NODIG, "xyz_akkoord_van": r.van}, update_modified=False)
		uit["facturen"] += 1
		if n % 5 == 4:
			continue  # blijft op Akkoord nodig: nog niet gevraagd
		inkoopgoedkeuring.vraag("Purchase Invoice", naam)
		if n % 5 in (0, 1) or (n % 5 == 3 and n < 10):
			frappe.set_user(r.van)
			try:
				if n % 5 == 3:
					inkoopgoedkeuring.keur("Purchase Invoice", naam, 0, redenen[(n // 5) % len(redenen)])
				else:
					inkoopgoedkeuring.keur("Purchase Invoice", naam)
			finally:
				frappe.set_user("Administrator")
	return uit


def _opleveringen(project: str, bedrijf: str) -> dict:
	uit = {"opnames": 0, "opgeleverd": 0}
	if frappe.db.exists("Oplevering", {"project": project}):
		return uit
	vandaag = getdate(today())
	begin = add_days(vandaag, -BEGIN_WIJK)
	if getdate(frappe.db.get_value("Project", project, "expected_start_date") or vandaag) > begin:
		frappe.db.set_value("Project", project, "expected_start_date", begin, update_modified=False)
	woningen = {b.nummer: b for b in frappe.get_all("Bouwnummer", filters={"project": project}, fields=["name", "nummer", "koper"])}
	onder = _onderaannemers(bedrijf)
	uitvoerder = "De uitvoerder van Noorderkade Bouw"
	for i, (nummer, stap, geleden, status, uitkomst, punten) in enumerate(OPNAMES):
		bn = woningen.get(nummer)
		if not bn or not bn.koper:
			continue
		rng = random.Random(f"oplevering-{nummer}-{stap}")
		koper = frappe.db.get_value("Customer", bn.koper, "customer_name")
		doc = frappe.new_doc("Oplevering")
		doc.update({"project": project, "bouwnummer": bn.name, "stap": stap, "status": status, "datum": add_days(vandaag, -geleden), "aanwezig": f"{koper}; {uitvoerder}" if stap != "Vooroplevering" else uitvoerder,
			"opmerking": demo.MERK})
		for j, (omschrijving, plek, soort, met_onder, hersteld) in enumerate(punten):
			doc.append("punten", {"omschrijving": omschrijving, "ruimte": plek or None, "soort": soort, "onderaannemer": onder[(i + j) % len(onder)] if met_onder and onder else None,
				"status": "Hersteld" if hersteld and status == "Getekend" else "Open", "hersteld_op": add_days(vandaag, -max(geleden - 10 - j, 0)) if hersteld and status == "Getekend" else None})
		if stap == "Oplevering" and status == "Getekend":
			doc.uitkomst, doc.herstel_voor = uitkomst, add_days(vandaag, -geleden + 21)
			for meter, laag, hoog in (("Elektra normaal", 40, 160), ("Elektra teruglevering", 0, 25), ("Water", 2, 9), ("Warmte", 0, 3)):
				doc.append("meterstanden", {"meter": meter, "meternummer": f"{meter[0]}{rng.randint(10000000, 99999999)}", "stand": rng.randint(laag, hoog)})
			for omschrijving, aantal in (("Voordeur", 3), ("Achterdeur en schuifpui", 2), ("Berging", 2), ("Brievenbus", 2)):
				doc.append("sleutels", {"omschrijving": omschrijving, "aantal": aantal, "nummer": f"NK-{rng.randint(1000, 9999)}"})
		if status == "Getekend":
			doc.update({"ondertekenaar_bedrijf": uitvoerder, "handtekening_bedrijf": krabbel(f"bedrijf-{nummer}-{stap}")})
			if stap != "Vooroplevering":
				doc.update({"ondertekenaar_klant": koper, "handtekening_klant": krabbel(f"koper-{nummer}-{stap}")})
		doc.insert(ignore_permissions=True)
		uit["opnames"] += 1
		uit["opgeleverd"] += int(stap == "Oplevering" and status == "Getekend")
	return uit


def _termijnen(project: str, bedrijf: str) -> int:
	onder, gemaakt = _onderaannemers(bedrijf), 0
	for n, (onderdeel, maanden, van, voorwaarden) in enumerate(TERMIJNEN):
		if frappe.db.exists("Garantietermijn", {"project": project, "onderdeel": onderdeel}):
			continue
		frappe.get_doc({"doctype": "Garantietermijn", "project": project, "onderdeel": onderdeel, "maanden": maanden, "garantiegever": van,
			"onderaannemer": onder[n % len(onder)] if van == "Onderaannemer" and onder else None, "voorwaarden": f"{voorwaarden} ({demo.MERK})"}).insert(ignore_permissions=True)
		gemaakt += 1
	return gemaakt


def _meldingen(project: str, bedrijf: str) -> dict:
	uit = {"meldlinks": 0, "meldingen": 0}
	if not frappe.db.has_column("Issue", "xyz_bouwnummer"):
		return uit
	vandaag, onder = getdate(today()), _onderaannemers(bedrijf)
	woningen = {b.nummer: b for b in frappe.get_all("Bouwnummer", filters={"project": project, "opgeleverd_op": ("is", "set")}, fields=["name", "nummer", "nazorg_link_op"])}
	for bn in woningen.values():
		if not bn.nazorg_link_op:
			nazorg.maak_meldlink(bn.name)  # de sleutel zelf wordt hier niet bewaard: maak op het bouwnummer een nieuwe om hem te gebruiken
			uit["meldlinks"] += 1
	for n, (nummer, geleden, onderwerp, plek, via, stand, herstel, oplossing) in enumerate(MELDINGEN):
		bn = woningen.get(nummer)
		if not bn or frappe.db.exists("Issue", {"xyz_bouwnummer": bn.name, "subject": onderwerp}):
			continue
		gemeld = add_days(vandaag, -geleden)
		doc = frappe.get_doc({"doctype": "Issue", "subject": onderwerp, "description": f"<p>{onderwerp}.</p><p>{demo.MERK}</p>", "opening_date": gemeld, "xyz_bouwnummer": bn.name, "xyz_ruimte": plek, "xyz_bron": via,
			"xyz_melder": BEWONERS[n % len(BEWONERS)], "xyz_melder_telefoon": None if via == "Portaal" else "06 00000000", "raised_by": f"bewoner{nummer}@{DOMEIN}"})
		if stand != "Nieuw" and onder:
			doc.update({"xyz_onderaannemer": onder[n % len(onder)], "xyz_doorgezet_op": add_days(gemeld, 2), "xyz_herstel_voor": add_days(vandaag, herstel) if herstel is not None else add_days(gemeld, 16)})
		if stand == "Opgelost":
			doc.update({"status": "Resolved", "resolution_details": f"<p>{oplossing}</p>"})
		doc.insert(ignore_permissions=True)
		uit["meldingen"] += 1
	return uit


def maak() -> dict:
	"""Inkoop goedkeuren, opleveringen, garantietermijnen en meldingen bij de aannemer van het demonstratiebedrijf.
	Herhaalbaar."""
	frappe.only_for("System Manager")
	# De teksten in het spoor en de reacties worden bewaard zoals ze geschreven zijn: schrijf ze in de brontaal.
	frappe.local.lang = "nl"
	bedrijf = next((b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "bouw" and frappe.db.exists("Company", b["naam"])), None)
	if not bedrijf:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	project = frappe.db.get_value("Project", {"project_name": demo_kopers.PROJECT, "company": bedrijf}, "name")
	if not project:
		frappe.throw("De woonwijk staat er nog niet: draai eerst openaec_bouw.demo_kopers.maak")
	kopers.na_migratie()
	inkoopgoedkeuring.na_migratie()
	nazorg.na_migratie()
	uit = {"inkoop": _inkoop(bedrijf), "opleveringen": _opleveringen(project, bedrijf), "garantietermijnen": _termijnen(project, bedrijf)}
	uit.update(_meldingen(project, bedrijf))
	frappe.db.commit()
	frappe.clear_messages()
	return uit
