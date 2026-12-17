"""Het demonstratiebedrijf, deel kopers in het portaal: vier rijwoningen met kopers die zelf kiezen en inrichten.

Wat dit laat zien:

- het project **Vier rijwoningen Lindehof** van de aannemer, waar de koper in het portaal zelf opties mag kiezen, zijn
  woning mag inrichten, de lijst krijgt met wat hij nog moet regelen en zijn woning mag delen met een leverancier;
- één **woningtype** met ruimtes en maten, en een optielijst met een **aanbouw** en een **dakkapel** die de plattegrond
  veranderen (de woonkamer wordt dieper, de zolder krijgt meer licht);
- vier **kopers** met naam, adres en contactpersoon, elk met toegang tot het portaal, een **contract** en een eigen
  gesprek met de kopersbegeleider;
- wat zij kozen: bij bouwnummer 1 de aanbouw, de dakkapel en een keuken; bij 2 een dakkapel en een aanbouw die op de
  koper wacht; bouwnummer 3 heeft nog niets gekozen; bij 4 de aanbouw en de tuin;
- de **inrichting** van bouwnummer 1 (vloeren, wanden, raambekleding), een paar afgevinkte regelpunten en een link die
  de koper aan zijn keukenleverancier gaf.

Alles is verzonnen, ook de kopers.

    bench --site <site> execute openaec_bouw.demo_rijwoningen.maak
"""

import hashlib

import frappe
from frappe.utils import add_days, add_to_date, now_datetime, today

from openaec_bouw import demo, demo_kopers, demo_vastgoed, kopers, woning
from openaec_bouw.ifc import Keuze

PROJECT = "Vier rijwoningen Lindehof"
REPO = "noorderkade/lindehof"
BEGELEIDER = "Kopersbegeleiding Noorderkade"
# (ruimte, verdieping, soort, x, y, breedte, diepte, hoogte, ramen, alleen met optie)
RUIMTES = (
	("Hal", "Begane grond", "Hal", 0, 0, 2.0, 4.0, 2.6, 0, None),
	("Toilet", "Begane grond", "Toilet", 0, 4.0, 2.0, 1.4, 2.6, 0, None),
	("Keuken", "Begane grond", "Keuken", 2.0, 0, 3.4, 5.4, 2.6, 1, None),
	("Woonkamer", "Begane grond", "Woonkamer", 0, 5.4, 5.4, 4.2, 2.6, 1, None),
	("Woonkamer", "Begane grond", "Woonkamer", 0, 5.4, 5.4, 6.6, 2.6, 2, "A1"),
	("Tuin", "Buiten", "Tuin", 0, 0, 5.4, 9.0, 0, 0, None),
	("Tuin", "Buiten", "Tuin", 0, 0, 5.4, 6.6, 0, 0, "A1"),
	("Slaapkamer 1", "Verdieping", "Slaapkamer", 0, 0, 3.0, 4.2, 2.6, 1, None),
	("Slaapkamer 2", "Verdieping", "Slaapkamer", 3.0, 0, 2.4, 4.2, 2.6, 1, None),
	("Overloop", "Verdieping", "Hal", 0, 4.2, 2.2, 2.0, 2.6, 0, None),
	("Badkamer", "Verdieping", "Badkamer", 2.2, 4.2, 3.2, 2.0, 2.6, 1, None),
	("Slaapkamer 3", "Verdieping", "Slaapkamer", 0, 6.2, 5.4, 3.4, 2.6, 1, None),
	("Zolder", "Zolder", "Zolder", 0, 0, 5.4, 9.6, 2.2, 1, None),
	("Zolder", "Zolder", "Zolder", 0, 0, 5.4, 9.6, 2.4, 3, "D1"),
)
# (code, titel, categorie, prijs, keuzegroep, dagen tot de sluitingsdatum, de koper kiest zelf, laag in het model, omschrijving)
OPTIES = (
	("A1", "Aanbouw achtergevel 2,40 m", "Uitbouw", 27500, None, 40, 1, "opties/aanbouw.ifc", "De woonkamer 2,40 m dieper over de volle breedte, met een dubbele tuindeur."),
	("D1", "Dakkapel voorzijde", "Dak", 12400, None, 40, 1, "opties/dakkapel.ifc", "Dakkapel van 3,00 m breed op de zolder, met twee draaikiepramen."),
	("K1", "Keuken basis", "Keuken", 0, "Keuken", 75, 1, None, "De keuken uit de koopsom: recht blok met inductie en vaatwasser."),
	("K2", "Keuken comfort", "Keuken", 6200, "Keuken", 75, 1, None, "Hoekopstelling met combi-oven, composiet blad en een kokendwaterkraan."),
	("B1", "Badkamer met ligbad", "Badkamer", 4300, None, 60, 0, None, "Ligbad naast de inloopdouche; de indeling tekent de kopersbegeleider met u uit."),
	("E1", "Laadpaal voorbereiding", "Elektra", 1250, None, 60, 1, None, "Mantelbuis en een eigen groep voor een laadpaal aan de voorzijde."),
	("X1", "Tuinaanleg en schutting", "Buiten", 5900, None, 90, 1, None, "Terras van 15 m², gazon en een schutting van 1,80 m op de erfgrens."),
)
# (bouwnummer, naam, contactpersoon, e-mail, huidig adres, postcode, plaats)
KOPERS = (
	("1", "S. van Dalen en M. Okafor", ("Sanne", "van Dalen"), "koper1-lindehof@voorbeeld.test", "Molenpad 14", "8011 AB", "Zwolle"),
	("2", "J. Bakker", ("Jeroen", "Bakker"), "koper2-lindehof@voorbeeld.test", "Havenkade 3-II", "8261 CD", "Kampen"),
	("3", "A. en R. El Amrani", ("Amina", "El Amrani"), "koper3-lindehof@voorbeeld.test", "Beukenlaan 27", "7731 EF", "Ommen"),
	("4", "T. Visser en L. de Boer", ("Tessa", "Visser"), "koper4-lindehof@voorbeeld.test", "Stationsstraat 61", "8051 GH", "Hattem"),
)
# (naam, onderdeel, kleur, richtprijs, eenheid, omschrijving)
AFWERKINGEN = (
	("Eiken parket, naturel", "Vloer", "#c9a26b", 89, "m²", "Lamelparket met een toplaag van 4 mm eiken."),
	("PVC visgraat, licht eiken", "Vloer", "#b9a488", 54, "m²", "Geschikt voor vloerverwarming."),
	("Laminaat, grijs gewassen", "Vloer", "#b8b8b2", 32, "m²", "Klikplank van 8 mm."),
	("Vloertegel 60 x 60, antraciet", "Vloer", "#5b5f66", 68, "m²", "Keramische tegel, gerectificeerd."),
	("Tapijt, zand", "Vloer", "#d9cfbd", 39, "m²", "Lusvloerbedekking voor slaapkamers."),
	("Sauswerk wit", "Wand", "#fafafa", 14, "m²", "Twee lagen muurverf op behangklaar werk."),
	("Sauswerk zachtgroen", "Wand", "#cfdccb", 16, "m²", "Twee lagen muurverf in kleur."),
	("Vliesbehang linnenstructuur", "Wand", "#e8e1d5", 28, "m²", "Overschilderbaar."),
	("Spuitwerk wit", "Plafond", "#ffffff", 12, "m²", "Fijne korrel."),
	("Gordijnen op rails", "Raambekleding", "#a9b7c6", 380, "stuk", "Per raam, op maat gemaakt."),
	("Houten jaloezieën", "Raambekleding", "#b08d57", 290, "stuk", "Lamel van 50 mm, per raam."),
	("Plisségordijn", "Raambekleding", "#e6e6e6", 210, "stuk", "Top-down, per raam."),
)
MIJLPALEN = (("Fundering gestort", -70, "Completed"), ("Ruwbouw begane grond en verdieping", -25, "Completed"), ("Dak dicht, wind- en waterdicht", 15, "Working"), ("Afbouw en installaties", 80, "Open"), ("Voorschouw met de koper", 125, "Open"), ("Oplevering en sleuteloverdracht", 140, "Open"))
# Het gesprek per bouwnummer: (dagen geleden, van de klant, tekst).
GESPREKKEN = {
	"1": (
		(34, 0, "Welkom in het portaal van Lindehof. Hier volgt u de bouw, kiest u uw opties en richt u uw woning in. De optielijst sluit over ruim vijf weken."),
		(31, 1, "Dank! Wij twijfelen nog tussen de aanbouw en een grotere schuur. Tot wanneer kan de aanbouw erbij?"),
		(30, 0, "De aanbouw kan tot de sluitingsdatum op de optielijst. Daarna is de fundering besteld en kan het niet meer. Een schuur kunt u later zelf plaatsen."),
		(22, 1, "We hebben de aanbouw, de dakkapel en de keuken comfort gekozen. Kunnen we de plattegrond delen met onze keukenzaak voor de maten?"),
		(22, 0, "Zeker: onder 'Delen met een leverancier' maakt u een link. Uw naam en de prijzen staan er niet op."),
		(6, 0, "Het contract met de koopsom en uw drie opties staat voor u klaar. De eerste termijn volgt na het storten van de vloer van de aanbouw."),
	),
	"2": (
		(33, 0, "Welkom in het portaal van Lindehof. Hier volgt u de bouw en kiest u uw opties."),
		(18, 1, "Ik heb de dakkapel gekozen. Over de aanbouw wil ik nog nadenken; kunt u die als voorstel klaarzetten?"),
		(17, 0, "Dat heb ik gedaan: de aanbouw staat als voorstel bij uw woning. Geeft u akkoord vóór de sluitingsdatum, dan nemen wij haar mee."),
	),
	"3": (
		(33, 0, "Welkom in het portaal van Lindehof. Hier volgt u de bouw en kiest u uw opties."),
		(9, 0, "Ter herinnering: u heeft nog geen keuken en geen opties gekozen. Zullen we een afspraak maken om de lijst samen door te lopen?"),
		(8, 1, "Graag, volgende week dinsdag na vijf uur past ons."),
	),
	"4": (
		(33, 0, "Welkom in het portaal van Lindehof. Hier volgt u de bouw en kiest u uw opties."),
		(20, 1, "Kan het ligbad ook onder het dakraam komen in plaats van naast de douche?"),
		(19, 0, "Dat tekenen wij graag met u uit; het ligbad is een optie die wij samen kiezen omdat de afvoer dan anders loopt. Ik bel u voor een afspraak."),
	),
}


def _koper(naam, contact, email, straat, postcode, plaats, gebied) -> str:
	klant = frappe.db.get_value("Customer", {"customer_name": naam}, "name")
	if klant:
		return klant
	klant = frappe.get_doc({"doctype": "Customer", "customer_name": naam, "customer_type": "Individual", "customer_group": demo._groep("Customer Group", "Particulier"), "territory": gebied}).insert(ignore_permissions=True).name
	koppeling = [{"link_doctype": "Customer", "link_name": klant}]
	frappe.get_doc({"doctype": "Address", "address_title": naam, "address_type": "Billing", "address_line1": straat, "pincode": postcode, "city": plaats, "country": "Netherlands", "links": koppeling}).insert(ignore_permissions=True)
	frappe.get_doc({"doctype": "Contact", "first_name": contact[0], "last_name": contact[1], "email_ids": [{"email_id": email, "is_primary": 1}], "links": koppeling}).insert(ignore_permissions=True)
	return klant


def _lagen(b: float, d: float) -> dict[str, str]:
	"""De lagen van de twee opties die de vorm veranderen, elk als eigen IFC-bestand: wat de optie aan het moedermodel
	toevoegt."""
	uit = {}
	for code, naam, blokken in (
		("A1", "Aanbouw", (("IfcSlab", "Vloer aanbouw", (0, d, -0.25, b, 2.4, 0.25), "FLOOR"), ("IfcWall", "Achtergevel aanbouw", (0, d + 2.4, 0, b, 0.3, 2.7), "SOLIDWALL"), ("IfcSlab", "Dak aanbouw", (-0.3, d, 2.7, b + 0.6, 2.7, 0.25), "ROOF"))),
		("D1", "Dakkapel", (("IfcWall", "Voorwand dakkapel", (1.2, 0.6, 5.4, 3.0, 0.2, 1.5), "SOLIDWALL"), ("IfcSlab", "Dak dakkapel", (1.1, 0.5, 6.9, 3.2, 2.2, 0.15), "ROOF"))),
	):
		m = demo_vastgoed.Model(f"lindehof/optie/{code}", f"Optie {naam}", (203900.0, 502650.0))
		dingen = [m.r(klasse, m.gid(titel), None, titel, None, None, m.plaatsing, m.blok(*maat, (0.72, 0.42, 0.30), 0.3), naam, Keuze(soort)) for klasse, titel, maat, soort in blokken]
		m.rel("IfcRelAggregates", "project", m.project, dingen)
		uit[code] = demo_vastgoed._bestand(f"Lindehof optie {naam}.ifc", m.tekst(f"Optie {naam}.ifc"), None)
	return uit


def maak(zaad: int = 2026) -> dict:
	"""Vier rijwoningen met kopers, contracten, keuzes, inrichting en gesprekken. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	bedrijf = next((b["naam"] for b in demo.BEDRIJVEN if b["sleutel"] == "bouw" and frappe.db.exists("Company", b["naam"])), None)
	if not bedrijf:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	kopers.na_migratie()
	woning.na_migratie()
	if frappe.db.exists("Project", {"project_name": PROJECT}):
		return {"bestond_al": True}
	demo_kopers._regels()
	gebied = frappe.db.get_value("Territory", {"is_group": 0}, "name") or frappe.db.get_value("Territory", {}, "name")
	project = frappe.get_doc(
		{
			"doctype": "Project", "project_name": PROJECT, "company": bedrijf, "status": "Open", "expected_start_date": add_days(today(), -90), "expected_end_date": add_days(today(), 140),
			"xyz_koper_kiest": 1, "xyz_koper_richt_in": 1, "xyz_koper_regellijst": 1, "xyz_koper_deelt": 1,
		}
	).insert(ignore_permissions=True).name
	for titel, dagen, status in MIJLPALEN:
		frappe.get_doc({"doctype": "Task", "subject": titel, "project": project, "status": status, "is_milestone": 1, "xyz_zichtbaar_voor_klant": 1, "exp_start_date": add_days(today(), dagen - 14), "exp_end_date": add_days(today(), dagen)}).insert(ignore_permissions=True)

	model, _ids = demo_kopers._model("R", 5.4, 9.6)
	type_ = frappe.get_doc(
		{
			"doctype": "Woningtype", "typenaam": "Rijwoning", "project": project, "basisprijs": 365000, "omschrijving": "Rijwoning van 5,40 m breed, 119 m², drie slaapkamers en een vrije zolder. De aanbouw en de dakkapel zijn opties.",
			"model": demo_vastgoed._bestand("Lindehof rijwoning.ifc", model, None), "model_repo": REPO, "model_pad": "modellen/rijwoning.ifc", "model_tak": "main",
			"ruimtes": [{"ruimte": r, "verdieping": v, "soort": s, "x": x, "y": y, "breedte": b, "diepte": d, "hoogte": h, "ramen": ramen, "optie_code": code} for r, v, s, x, y, b, d, h, ramen, code in RUIMTES],
		}
	).insert(ignore_permissions=True).name
	lagen = _lagen(5.4, 9.6)
	lijst = {}
	for code, titel, categorie, prijs, groep, dagen, zelf, laag, tekst in OPTIES:
		lijst[code] = frappe.get_doc(
			{"doctype": "Kopersoptie", "code": code, "titel": titel, "woningtype": type_, "categorie": categorie, "prijs": prijs, "keuzegroep": groep, "sluitingsdatum": add_days(today(), dagen), "koper_kiest": zelf, "model_pad": laag, "model_laag": lagen.get(code), "omschrijving": tekst}
		).insert(ignore_permissions=True).name
	for naam, onderdeel, kleur, prijs, eenheid, tekst in AFWERKINGEN:
		if not frappe.db.exists("Afwerking", {"titel": naam}):
			frappe.get_doc({"doctype": "Afwerking", "titel": naam, "onderdeel": onderdeel, "kleur": kleur, "richtprijs": prijs, "eenheid": eenheid, "omschrijving": tekst}).insert(ignore_permissions=True)
	regelpunten = woning.standaardlijst()

	bouwnummers = {}
	for nummer, naam, contact, email, straat, postcode, plaats in KOPERS:
		klant = _koper(naam, contact, email, straat, postcode, plaats, gebied)
		bn = frappe.get_doc({"doctype": "Bouwnummer", "nummer": nummer, "project": project, "woningtype": type_, "adres": f"Lindehof {2 * int(nummer) - 1}", "koper": klant, "status": "Verkocht", "opmerking": demo.MERK}).insert(ignore_permissions=True).name
		bouwnummers[nummer] = (bn, klant, naam)
		frappe.get_doc({"doctype": "Portaaltoegang", "project": project, "klant": klant, "rol": "Koper", "email": email, "actief": 1}).insert(ignore_permissions=True)
		for dagen, van_klant, tekst in GESPREKKEN[nummer]:
			bericht = frappe.get_doc({"doctype": "Portaalbericht", "project": project, "klant": klant, "van": frappe.session.user, "van_naam": naam if van_klant else BEGELEIDER, "van_klant": van_klant, "gelezen": 1, "tekst": tekst}).insert(ignore_permissions=True)
			frappe.db.set_value("Portaalbericht", bericht.name, "creation", add_to_date(now_datetime(), days=-dagen, hours=-int(hashlib.sha256(tekst.encode()).hexdigest(), 16) % 8), update_modified=False)

	# Wat de kopers kozen. Definitief is wat de koper heeft bevestigd; bij bouwnummer 2 wacht de aanbouw nog op hem.
	gekozen = 0
	for nummer, codes, wacht in (("1", ("A1", "D1", "K2"), ()), ("2", ("D1", "K1", "A1"), ("A1",)), ("4", ("A1", "K1", "X1"), ())):
		for code in codes:
			uit = kopers.kies_optie(bouwnummers[nummer][0], lijst[code])
			gekozen += 1
			if code not in wacht and uit["status"] == "In goedkeuring":
				kopers.keur(uit["wijziging"], partij="Koper")
	contracten = 0
	for nummer in ("1", "2", "4"):
		contract = frappe.get_doc("Contract", woning.maak_contract(bouwnummers[nummer][0]))
		contract.update({"is_signed": 1, "signee": bouwnummers[nummer][2], "signed_on": add_to_date(now_datetime(), days=-5)})
		contract.save(ignore_permissions=True)
		contract.submit()
		contracten += 1

	# De inrichting van bouwnummer 1, zoals de koper haar in het portaal bewaarde, en wat hij al regelde.
	afwerking = {a.titel: a.name for a in frappe.get_all("Afwerking", fields=["name", "titel"])}
	bn1 = bouwnummers["1"][0]
	inrichting = frappe.get_doc({"doctype": "Woninginrichting", "bouwnummer": bn1, "bijgewerkt_door": bouwnummers["1"][2], "bijgewerkt_op": add_to_date(now_datetime(), days=-3)})
	for ruimte, vloer, wand, raam, notitie in (
		("Woonkamer", "Eiken parket, naturel", "Sauswerk zachtgroen", "Gordijnen op rails", "Bank tegen de linkerwand"),
		("Keuken", "Vloertegel 60 x 60, antraciet", "Sauswerk wit", "Plisségordijn", None),
		("Hal", "Vloertegel 60 x 60, antraciet", "Sauswerk wit", None, None),
		("Slaapkamer 1", "Tapijt, zand", "Vliesbehang linnenstructuur", "Gordijnen op rails", None),
		("Slaapkamer 2", "Laminaat, grijs gewassen", None, "Plisségordijn", "Werkkamer"),
		("Zolder", "PVC visgraat, licht eiken", None, None, None),
	):
		for onderdeel, titel in (("Vloer", vloer), ("Wand", wand), ("Raambekleding", raam)):
			if titel:
				inrichting.append("keuzes", {"ruimte": ruimte, "onderdeel": onderdeel, "afwerking": afwerking[titel], "notitie": notitie if onderdeel == "Vloer" else None})
	punt = {p.titel: p.name for p in frappe.get_all("Regelpunt", fields=["name", "titel"])}
	for titel, ruimte in (("Vloerbedekking", "Woonkamer"), ("Vloerbedekking", "Keuken"), ("Opstalverzekering vanaf de oplevering", None)):
		if titel in punt:
			inrichting.append("geregeld", {"regelpunt": punt[titel], "ruimte": ruimte, "klaar": 1})
	inrichting.insert(ignore_permissions=True)

	# De koper van bouwnummer 1 deelde zijn woning met de keukenzaak. De sleutel staat alleen in dit antwoord.
	sleutel = frappe.generate_hash(length=40)
	frappe.get_doc({"doctype": "Woningdeling", "bouwnummer": bn1, "met": "Keukenstudio De Maat (verzonnen)", "soort": "Keuken", "geldig_tot": add_days(today(), 45), "toon_inrichting": 1, "toon_opties": 1, "sleutel_hash": woning._hash(sleutel), "gemaakt_door": bouwnummers["1"][2], "bezoeken": 3, "laatst_bezocht": add_to_date(now_datetime(), days=-2)}).insert(ignore_permissions=True)
	frappe.db.commit()
	frappe.clear_messages()
	return {"project": project, "bouwnummers": {n: b[0] for n, b in bouwnummers.items()}, "opties_gekozen": gekozen, "contracten": contracten, "regelpunten_nieuw": regelpunten, "deling": f"/woning/d/{sleutel}", "regellijst_bn1": len(woning.regellijst(bn1)), "git": naar_git()}


def naar_git() -> dict:
	"""De repository van de rijwoning op de Git-server van de omgeving, met het moedermodel, de lagen van de opties en
	het model van elk bouwnummer. Zonder Git-server: overgeslagen. Ook los te draaien."""
	frappe.only_for("System Manager")
	type_ = frappe.db.get_value("Woningtype", {"model_repo": REPO}, "name")
	if not type_:
		return {"overgeslagen": "de rijwoningen staan er nog niet"}
	if not woning._git():
		return {"overgeslagen": "deze omgeving heeft geen Git-server"}
	try:
		uit = woning.zorg_voor_repo(type_)
	except Exception as fout:
		frappe.clear_messages()
		return {"fout": str(fout)[:200]}
	uit["bouwnummers"] = {bn: woning.naar_git(bn) for bn in frappe.get_all("Bouwnummer", filters={"woningtype": type_}, pluck="name", order_by="nummer")}
	return uit
