"""Het demonstratiebedrijf, deel KAM: eerst het kwaliteitssysteem van elk bedrijf (`demo_kwaliteit`: handboek,
bedrijfscertificaten met audits en afwijkingen, persoonscertificaten), dan een RI&E met plan van aanpak per bedrijf,
toolboxen op de lopende projecten en in de werkplaats, afvoer van afval, en KAM-doelstellingen met een beoordeling.
Daarna de rest van het systeem (`demo_kam_systeem`): CO2, V&G-plannen, audits, leveranciers, klanten en de registers.

Alles is verzonnen, net als de bedrijven. Draai eerst `demo_veiligheid.maak` (certificaten, inspecties, incidenten):
de doelstellingen meten ook die.

    bench --site <site> execute openaec_bouw.demo_kam.maak
"""

import random

import frappe
from frappe.utils import add_days, add_months, getdate, today

from openaec_bouw import demo, demo_kwaliteit, kam, mogelijkheden, profiel, veiligheid

MEE = ("holding", "bouw", "installatie", "advies", "sonderingen", "hout", "materieel")
TOOLBOX = ("bouw", "installatie", "sonderingen", "hout", "materieel")
# Onderwerp, gevaar, W, B, E, maatregel. Per bedrijf de risico's die daar spelen.
KANTOOR = [
	("Beeldschermwerk", "Klachten aan arm, nek en schouder (KANS)", "3", "10", "3", "Werkplekonderzoek; instelbaar meubilair; pauzes"),
	("Werkdruk", "Psychische belasting door deadlines", "3", "6", "7", "Vertrouwenspersoon; planning bespreken in het werkoverleg"),
	("Bedrijfshulpverlening", "Geen hulp bij brand of ongeval", "0.5", "6", "40", "Voldoende BHV'ers per verdieping; jaarlijkse ontruimingsoefening"),
	("Bezoek aan de bouwplaats", "Letsel bij een bezoek aan een werk", "1", "3", "15", "VCA Basis en eigen PBM voor wie de bouwplaats op gaat"),
]
RISICOS = {
	"holding": KANTOOR,
	"advies": KANTOOR,
	"bouw": [
		("Werken op hoogte", "Vallen van steiger, dak of vloerrand", "3", "6", "40", "Randbeveiliging vóór het werk; steigerkeuring; valbeveiliging bij kort werk"),
		("Hijsen", "Vallende last bij het hijsen", "1", "3", "40", "Hijsplan per werk; hijsmiddelen jaarlijks keuren; niemand onder de last"),
		("Fysieke belasting", "Tillen van blokken en platen", "6", "6", "3", "Lijmblokken met de stenenklem; tillen boven 25 kg met twee man of hulpmiddel"),
		("Kwartsstof", "Stof bij zagen en slijpen van beton en steen", "3", "6", "7", "Nat zagen of afzuiging aan de bron; FFP3 als dat niet kan"),
		("Lawaai", "Lawaai van zagen en breken", "6", "3", "3", "Gehoorbescherming bij meer dan 80 dB(A); stille machines kiezen"),
		("Verkeer op de bouwplaats", "Aanrijding door kraan of vrachtwagen", "1", "6", "15", "Gescheiden looproutes; verkeersregelaar bij lossen"),
		("Orde en netheid", "Struikelen over materiaal", "3", "6", "3", "Dagelijks opruimen; looproutes vrijhouden"),
	],
	"installatie": [
		("Elektrisch werk", "Elektrocutie bij werk aan laagspanning", "1", "6", "40", "Spanningsloos werken volgens NEN 3140; meten voor je begint"),
		("Werken op hoogte", "Vallen van ladder of hoogwerker", "3", "3", "15", "Rolsteiger of hoogwerker in plaats van ladder; keuring"),
		("Gevaarlijke stoffen", "Solderen en lijmen in kleine ruimtes", "3", "3", "7", "Ventilatie; veiligheidsinformatiebladen op de bus"),
		("Besloten ruimtes", "Te weinig zuurstof in kruipruimtes", "1", "2", "40", "Meten vóór binnengaan; nooit alleen"),
	],
	"sonderingen": [
		("Werken langs de weg", "Aanrijding door verkeer", "1", "6", "40", "Afzetting volgens de CROW-richtlijn; signalisatie op de wagen"),
		("Machines", "Beknelling bij het indrukken van de conus", "1", "6", "15", "Afscherming en noodstop; jaarlijkse keuring"),
		("Kabels en leidingen", "Leiding raken bij het boren", "3", "3", "7", "KLIC-melding vóór elk werk; proefsleuf bij twijfel"),
	],
	"hout": [
		("Machines in de zagerij", "Snijwonden en amputatie", "1", "6", "40", "Beschermkappen; alleen opgeleide mensen; tweejaarlijkse machinekeuring"),
		("Houtstof", "Houtstof bij zagen en schuren", "6", "6", "3", "Afzuiging aan de bron; stofmetingen"),
		("Intern transport", "Aanrijding door heftruck", "3", "6", "7", "Looproutes markeren; heftruckcertificaat"),
	],
	"materieel": [
		("Onderhoud", "Beknelling onder materieel tijdens onderhoud", "1", "3", "40", "Blokkeren en borgen; LOTO-procedure"),
		("Gevaarlijke stoffen", "Olie en brandstof in de werkplaats", "3", "6", "3", "Lekbakken; absorptiemiddel; opslag volgens PGS 15"),
		("Lawaai", "Lawaai in de werkplaats", "6", "6", "1", "Gehoorbescherming; periodieke meting"),
	],
}
ONDERWERPEN = (
	"Werken op hoogte", "Valbeveiliging en steigers", "Hijsen en aanslaan", "Kwartsstof en zagen", "Orde en netheid",
	"Gevaarlijke stoffen", "Gehoorbescherming", "Werken in de winter", "Elektrisch handgereedschap", "Wat te doen bij een ongeval",
	"Tillen en fysieke belasting", "Verkeer op de bouwplaats",
)
# Afvalstroom: kans per afvoer en gewicht (kg) van-tot.
AFVAL = {
	"Bouw- en sloopafval gemengd": (0.6, 800, 3500),
	"Puin (steen en beton)": (0.5, 2000, 9000),
	"Hout (B-hout)": (0.6, 400, 1800),
	"Metaal": (0.3, 150, 900),
	"Gips": (0.3, 200, 900),
	"Kunststof": (0.2, 80, 400),
	"Isolatiemateriaal": (0.2, 100, 500),
	"Papier en karton": (0.3, 60, 300),
}
DOELEN = [
	("Ongevallen met verzuim per miljoen uur", "LTIF", "5"),
	("Iedereen bij elke toolbox", "Toolboxdeelname (%)", "90"),
	("Certificaten op orde", "Certificaten geldig (%)", "95"),
	("Afval gescheiden aan de bron", "Afval gescheiden (%)", "70"),
	("Werkplekinspecties", "Werkplekinspecties", "12"),
	("Maatregelen niet laten liggen", "Open maatregelen", "8"),
]
KANTOORDOELEN = ("LTIF", "Certificaten geldig (%)", "Open maatregelen")
VERWERKER = "Afvalinzameling Noorderkade (demo)"


def _verwerker() -> str:
	naam = frappe.db.get_value("Supplier", {"supplier_name": VERWERKER}, "name")
	if naam:
		return naam
	groep = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")
	return frappe.get_doc({"doctype": "Supplier", "supplier_name": VERWERKER, "supplier_group": groep, "country": "Netherlands"}).insert(ignore_permissions=True).name


def _rie(rng: random.Random, sleutel: str, bedrijf: str) -> dict:
	if frappe.db.exists("Risicoinventarisatie", {"bedrijf": bedrijf}):
		return {"rie": 0, "maatregelen": 0}
	gebruiker = frappe.db.get_value("Employee", {"company": bedrijf, "status": "Active", "user_id": ("is", "set")}, "user_id")
	datum = add_days(today(), -rng.randint(120, 300))
	doc = frappe.get_doc(
		{
			"doctype": "Risicoinventarisatie",
			"bedrijf": bedrijf,
			"datum": datum,
			"opgesteld_door": gebruiker,
			"erkend_instrument": "RI&E-instrument van de branche",
			"getoetst_door": "Kerndeskundige van de arbodienst",
			"toelichting": demo.MERK,
			"risicos": [
				{"onderwerp": o, "gevaar": g, "waarschijnlijkheid": w, "blootstelling": b, "effect": e, "maatregel": m, "wie": gebruiker, "uiterlijk": add_days(datum, rng.randint(60, 240))}
				for o, g, w, b, e, m in RISICOS[sleutel]
			],
		}
	)
	doc.insert(ignore_permissions=True)
	doc.status = "Vastgesteld"
	doc.save(ignore_permissions=True)
	actie = frappe.get_doc("Quality Action", kam.plan_van_aanpak(doc.name))
	# De oudste maatregelen zijn al gedaan.
	for regel in actie.resolutions:
		if regel.completion_by and getdate(regel.completion_by) < getdate(today()) and rng.random() < 0.8:
			regel.status = "Completed"
	actie.save(ignore_permissions=True)
	return {"rie": 1, "maatregelen": len(actie.resolutions)}


def _toolboxen(rng: random.Random, bedrijf: str) -> int:
	if frappe.db.exists("Toolbox", {"bedrijf": bedrijf, "status": "Gehouden"}):
		return 0
	projecten = frappe.get_all("Project", filters={"company": bedrijf, "status": "Open"}, pluck="name", order_by="name desc", limit=3)
	mensen = frappe.get_all("Employee", filters={"company": bedrijf, "status": "Active"}, fields=["name", "employee_name"], order_by="name")
	if not mensen:
		return 0
	pagina = {t: n for n, t in frappe.get_all("Handboekpagina", fields=["name", "titel"], as_list=True)}
	gever = mensen[0].name
	gemaakt = 0
	for maand in range(11, -1, -1):
		datum = add_days(add_months(today(), -maand), -rng.randint(0, 6))
		for project in projecten or [None]:
			onderwerp = ONDERWERPEN[(maand + gemaakt) % len(ONDERWERPEN)]
			if frappe.db.exists("Toolbox", {"bedrijf": bedrijf, "project": project, "onderwerp": onderwerp, "datum": datum}):
				continue
			erbij = kam._op_het_project(project, datum) if project else []
			groep = erbij or [m.name for m in rng.sample(mensen, min(len(mensen), rng.randint(4, 9)))]
			# Iemand mist er wel eens een; een paar mensen missen er vaak een.
			deelnemers = [{"medewerker": m, "aanwezig": int(rng.random() < (0.55 if m.endswith(("3", "7")) else 0.92))} for m in groep]
			if not any(d["aanwezig"] for d in deelnemers):
				deelnemers[0]["aanwezig"] = 1
			frappe.get_doc(
				{
					"doctype": "Toolbox",
					"onderwerp": onderwerp,
					"datum": datum,
					"project": project,
					"bedrijf": bedrijf,
					"gegeven_door": gever,
					"handboekpagina": pagina.get("De tien veiligheidsregels van de groep") if onderwerp == "Wat te doen bij een ongeval" else None,
					"inhoud": f"<p>{onderwerp}: de afspraken op dit werk. {demo.MERK}.</p>",
					"status": "Gehouden",
					"deelnemers": deelnemers,
				}
			).insert(ignore_permissions=True)
			gemaakt += 1
	# En één die nog moet komen.
	if projecten and not frappe.db.exists("Toolbox", {"bedrijf": bedrijf, "status": "Gepland"}):
		frappe.get_doc({"doctype": "Toolbox", "onderwerp": "Werken in de winter", "datum": add_days(today(), 5), "project": projecten[0], "bedrijf": bedrijf, "gegeven_door": gever}).insert(ignore_permissions=True)
		gemaakt += 1
	return gemaakt


def _afval(rng: random.Random, bedrijf: str) -> int:
	if frappe.db.exists("Afvalafvoer", {"bedrijf": bedrijf}):
		return 0
	verwerker = _verwerker()
	gemaakt = 0
	for project in frappe.get_all("Project", filters={"company": bedrijf, "status": ("!=", "Cancelled")}, pluck="name", order_by="name desc", limit=8):
		for keer in range(rng.randint(2, 6)):
			datum = add_days(today(), -rng.randint(3, 330))
			for stroom, (kans, laag, hoog) in AFVAL.items():
				if rng.random() > kans:
					continue
				frappe.get_doc(
					{
						"doctype": "Afvalafvoer",
						"datum": datum,
						"project": project,
						"bedrijf": bedrijf,
						"afvalstroom": stroom,
						"gewicht_kg": rng.randint(laag, hoog),
						"container": rng.choice(["6 m³", "10 m³", "20 m³", "big bag"]),
						"verwerker": verwerker,
						"begeleidingsbrief": f"BGL-{rng.randint(100000, 999999)}",
						"opmerking": demo.MERK,
					}
				).insert(ignore_permissions=True)
				gemaakt += 1
	return gemaakt


def _doelen(bedrijf: str, code: str, sleutel: str) -> str | None:
	jaar = getdate(today()).year
	naam = f"KAM {jaar} {code}"
	if not frappe.db.exists("Quality Goal", naam):
		frappe.get_doc(
			{
				"doctype": "Quality Goal",
				"goal": naam,
				"xyz_bedrijf": bedrijf,
				"xyz_jaar": jaar,
				"frequency": "Quarterly",
				"date": "1",
				# Een kantoor heeft geen bouwplaats: daar geen toolboxen, inspecties en afval.
				"objectives": [{"objective": o, "xyz_meting": m, "target": t} for o, m, t in DOELEN if sleutel in TOOLBOX or m in KANTOORDOELEN],
			}
		).insert(ignore_permissions=True)
	if not frappe.db.exists("Quality Review", {"goal": naam}):
		kam.beoordeel(naam)
	return naam


def maak(zaad: int = 2026) -> dict:
	"""RI&E, toolboxen, afval, doelen en een audit bij de bedrijven van de groep. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	bedrijven = {b["sleutel"]: b for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])}
	if not bedrijven:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	if not veiligheid.aan():
		profiel.zet_module(veiligheid.MODULE, 1)
	rng = random.Random(f"{zaad}-kam")
	uit = {"kwaliteitssysteem": demo_kwaliteit.maak(zaad), "rie": 0, "maatregelen": 0, "toolboxen": 0, "afvoer": 0, "doelen": []}
	for sleutel in MEE:
		if sleutel not in bedrijven or not mogelijkheden.staat_aan(veiligheid.PAD, bedrijven[sleutel]["naam"]):
			continue
		bedrijf = bedrijven[sleutel]["naam"]
		for k, v in _rie(rng, sleutel, bedrijf).items():
			uit[k] += v
		if sleutel in TOOLBOX:
			uit["toolboxen"] += _toolboxen(rng, bedrijf)
		if sleutel in ("bouw", "installatie"):
			uit["afvoer"] += _afval(rng, bedrijf)
		uit["doelen"].append(_doelen(bedrijf, bedrijven[sleutel]["afkorting"], sleutel))
	frappe.db.commit()
	from openaec_bouw import demo_kam_systeem

	uit["systeem"] = demo_kam_systeem.maak(zaad)
	from openaec_bouw import demo_iso

	uit["iso"] = demo_iso.maak(zaad)
	return uit
