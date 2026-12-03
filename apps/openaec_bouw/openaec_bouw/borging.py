"""Kwaliteitsborging onder de Wkb: borgen, vastleggen en bewaken. Ontwerp: `docs/y-en-z-in-xyz.md` (Kwaliteitsborging).

Een **borgingsplan** per project hoort bij de bouwmelding: de kwaliteitsborger, het instrument, de risicobeoordeling.
Elk risico krijgt **borgingsmomenten**: wat er wanneer gecontroleerd wordt, door wie, en welk bewijs nodig is. Het
bewijs zijn **waarnemingen** (foto, meting, document, verklaring); wat niet klopt, is een **afwijking** met herstel.
Uit dat alles komen de **dossiers**: dat voor het bevoegd gezag (bij de gereedmelding) en het consumentendossier (bij
de oplevering).

Het model: uit een IFC- of IFCX-bestand komen per bouwdeel de momenten, met de GlobalId van de elementen; de stand gaat
terug als een eigen laag (`oxyz::borging`) die over het model valt, zonder het model zelf te veranderen.

Wat deze module niet doet: het toegelaten instrument van de kwaliteitsborger vervangen. De borger toetst met zijn eigen
instrument; XYZ levert het bewijs en houdt bij wat hij vond.
"""

import json

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, escape_html, flt, getdate, now_datetime, today

from openaec_bouw import profiel

MODULE = "kwaliteitsborging"
AF = ("Uitgevoerd", "Akkoord", "Vervallen")
OPEN_AFWIJKING = ("Open", "In herstel", "Heropend")
MELDEN = (7, 1, 0)
KLASSE = {("Laag", "Laag"): "Laag", ("Laag", "Midden"): "Laag", ("Midden", "Laag"): "Laag", ("Laag", "Hoog"): "Midden",
	("Midden", "Midden"): "Midden", ("Hoog", "Laag"): "Midden", ("Midden", "Hoog"): "Hoog", ("Hoog", "Midden"): "Hoog", ("Hoog", "Hoog"): "Hoog"}

# De bibliotheek: per bouwdeel de risico's en hun momenten, voor een woning in gevolgklasse 1. Bewust zonder
# artikelnummers: die verschillen per bouwwerk en per versie van het Bbl; de aannemer vult ze aan.
# (bouwdeel, aspect, risico, maatregel, ifc-klassen, fase, [(moment, bewijs, aantal, eis, dagen na de start)])
BIBLIOTHEEK = [
	("Fundering", "Constructieve veiligheid", "Funderingspalen niet op diepte of niet op de juiste plek",
		"Heiplan volgen, kalenderstaat per paal, maatvoering inmeten", "IfcPile,IfcFooting", "Fundering",
		[("Kalenderstaat en paalposities heiwerk", "Document", 1, "Volgens funderingsadvies en heiplan", 10),
		("Wapening funderingsbalken voor het storten", "Foto", 2, "Volgens wapeningstekening, dekking volgens berekening", 20)]),
	("Vloeren", "Constructieve veiligheid", "Wapening of dekking van de vloer wijkt af van de berekening",
		"Controle voor het storten, druksterkte vastleggen", "IfcSlab", "Ruwbouw",
		[("Wapening en dekking begane-grondvloer", "Foto en meting", 2, "Dekking volgens berekening", 30),
		("Druksterkte beton (kubussen of leverbon)", "Document", 1, "Sterkteklasse volgens berekening", 45)]),
	("Draagconstructie", "Constructieve veiligheid", "Stabiliteit tijdens en na de bouw niet geborgd",
		"Stabiliteitsvoorzieningen en verankering controleren", "IfcWall,IfcColumn,IfcBeam,IfcMember", "Ruwbouw",
		[("Stabiliteitswanden, ankers en koppelingen", "Foto", 2, "Volgens constructietekeningen", 60)]),
	("Wanden en scheidingen", "Brandveiligheid", "Brandwerende scheiding of doorvoering niet dicht",
		"Doorvoeringen afdichten met een getest systeem en labelen", "IfcWall,IfcFlowSegment,IfcDistributionFlowElement", "Installaties",
		[("Brandwerende doorvoeringen afgedicht en gelabeld", "Foto", 3, "WBDBO volgens brandveiligheidsplan", 120),
		("Brandwerende scheiding tussen woningen en bergingen", "Foto", 1, "Volgens brandcompartimentering", 110)]),
	("Gevel en kozijnen", "Energiezuinigheid en milieu", "Isolatie of luchtdichting onderbroken",
		"Isolatie en aansluitingen controleren voor het dichtzetten", "IfcWall,IfcWindow,IfcDoor,IfcCurtainWall", "Gevel en dak",
		[("Gevelisolatie: dikte en aansluitingen", "Foto en meting", 2, "Rc volgens BENG-berekening", 90),
		("Luchtdichte aansluiting kozijnen", "Foto", 2, "Volgens detail", 95)]),
	("Gevel en kozijnen", "Sociale veiligheid", "Inbraakwerendheid van gevelelementen niet aangetoond",
		"Hang- en sluitwerk met certificaat", "IfcWindow,IfcDoor", "Gevel en dak",
		[("Inbraakwerend hang- en sluitwerk (certificaat)", "Document", 1, "Weerstandsklasse 2", 100)]),
	("Dak", "Gezondheid", "Lekkage of vochtophoping door een slechte dakaansluiting",
		"Dakbedekking en aansluitingen controleren", "IfcRoof,IfcSlab", "Gevel en dak",
		[("Dakisolatie en dakbedekking met aansluitingen", "Foto en meting", 2, "Rc volgens BENG-berekening, waterdicht", 105)]),
	("Trappen en hekwerken", "Gebruiksveiligheid", "Valgevaar door een te laag hekwerk of een trap buiten de maat",
		"Maten meten voor de oplevering", "IfcStair,IfcRailing", "Afbouw",
		[("Hoogte hekwerken en openingen", "Meting", 1, "Volgens Bbl, gemeten op de bouw", 140),
		("Trap: optrede, aantrede en vrije hoogte", "Meting", 1, "Volgens Bbl", 140)]),
	("Installaties", "Gezondheid", "Ventilatie haalt de capaciteit niet",
		"Inregelen en meten per ruimte", "IfcFlowTerminal,IfcAirTerminal,IfcUnitaryEquipment", "Installaties",
		[("Ventilatie ingeregeld (inregelrapport)", "Document", 1, "Capaciteit per ruimte volgens berekening", 150)]),
	("Installaties", "Brandveiligheid", "Rookmelders ontbreken of werken niet",
		"Plaatsen volgens tekening en testen", "IfcSensor,IfcAlarm", "Afbouw",
		[("Rookmelders geplaatst en getest", "Foto", 1, "Volgens tekening, gekoppeld waar nodig", 155)]),
	("Installaties", "Gezondheid", "Drinkwater of riolering lekt of is niet schoon",
		"Drukproef, dichtheidsproef en desinfectie vastleggen", "IfcPipeSegment,IfcFlowSegment", "Installaties",
		[("Drukproef en desinfectie leidingwater", "Document", 1, "Volgens NEN 1006 en het waterbedrijf", 130),
		("Dichtheidsproef riolering", "Document", 1, "Volgens het rioleringsplan", 60)]),
	("Installaties", "Gebruiksveiligheid", "Elektrische installatie niet veilig",
		"Opleverkeuring door een erkend installateur", "IfcElectricDistributionBoard,IfcCableSegment", "Oplevering",
		[("Opleverkeuring elektra (NEN 1010)", "Document", 1, "Keuringsrapport zonder afkeur", 165)]),
	("Afbouw", "Energiezuinigheid en milieu", "Luchtdichtheid of energieprestatie haalt de berekening niet",
		"Luchtdichtheid meten, prestatie vastleggen", "", "Oplevering",
		[("Luchtdichtheidsmeting (blowerdoortest)", "Meting", 1, "qv10 volgens BENG-berekening", 170),
		("Energieprestatie zoals gebouwd (BENG en EP-online)", "Document", 1, "Gelijk aan of beter dan de bouwmelding", 175)]),
	("Afbouw", "Bruikbaarheid", "Toegankelijkheid of maten van de woning wijken af",
		"Maten en drempels meten", "IfcDoor,IfcSpace", "Oplevering",
		[("Vrije doorgangen en drempelhoogten", "Meting", 1, "Volgens Bbl", 170)]),
]


def aan() -> bool:
	return MODULE in (profiel.ingeschakeld() or [])


# --- valideren ---------------------------------------------------------------------------------------------------


def valideer_plan(doc) -> None:
	if doc.project and not doc.bedrijf:
		doc.bedrijf = frappe.db.get_value("Project", doc.project, "company")
	for r in doc.risicos:
		r.klasse = KLASSE.get((r.kans, r.gevolg), "")
	doc.wkb, doc.wkb_reden = wkb_check(doc.gevolgklasse, doc.bouwwerk, doc.soort_bouw)
	doc.referentiewoningen = "\n".join(steekproef(doc.bouwnummers, doc.steekproef)) or None
	if not doc.is_new():
		_risico_stand(doc)
	ontbreekt = bouwmelding_ontbreekt(doc)
	doc.bouwmelding_compleet, doc.bouwmelding_ontbreekt = int(not ontbreekt), "\n".join(ontbreekt) or None
	_vul_dossier(doc)
	for d in doc.dossieronderdelen:
		if d.bestand and d.status == "Ontbreekt":
			d.status = "Aanwezig"
	if doc.status in ("Gereed gemeld", "Afgesloten") and not doc.is_new():
		_stand(doc)
		if not doc.klaar_voor_gereedmelding and doc.get_doc_before_save() and doc.get_doc_before_save().status not in ("Gereed gemeld", "Afgesloten"):
			frappe.throw(_("Nog niet klaar voor de gereedmelding: {0} momenten open en {1} afwijkingen open").format(
				cint(doc.momenten) - cint(doc.gedaan), cint(doc.afwijkingen_open)))


def valideer_moment(doc) -> None:
	if doc.status in ("Uitgevoerd", "Akkoord"):
		bewijs = [w for w in doc.waarnemingen if w.soort != "Opmerking"]
		if len(bewijs) < cint(doc.aantal_bewijs or 1):
			frappe.throw(_("Leg eerst het bewijs vast: {0} nodig, {1} aanwezig").format(cint(doc.aantal_bewijs or 1), len(bewijs)))
		if any(w.voldoet == "Nee" for w in doc.waarnemingen):
			frappe.throw(_("Een waarneming voldoet niet: meld een afwijking of zet het moment op afgekeurd"))
		doc.uitgevoerd = doc.uitgevoerd or today()
	if doc.akkoord_borger:
		doc.akkoord_op = doc.akkoord_op or today()
		if doc.status == "Uitgevoerd":
			doc.status = "Akkoord"
	if doc.stoppunt and doc.status == "Akkoord" and not doc.akkoord_borger:
		frappe.throw(_("Dit is een stoppunt: het akkoord komt van de kwaliteitsborger"))
	for w in doc.waarnemingen:
		w.ifc_globalid = w.ifc_globalid or (doc.ifc_globalids or "").split("\n")[0].strip() or None


def valideer_afwijking(doc) -> None:
	if doc.gemeld_bevoegd_gezag:
		doc.gemeld_bevoegd_gezag_op = doc.gemeld_bevoegd_gezag_op or today()
	if doc.status in ("Hersteld", "Gesloten") and not (doc.herstel and (doc.herstel_bewijs or doc.gemeld_door != "Kwaliteitsborger")):
		frappe.throw(_("Leg vast wat er is hersteld (en bij een afwijking van de kwaliteitsborger ook het bewijs)"))
	if doc.status == "Gesloten" and doc.gemeld_door == "Kwaliteitsborger" and not doc.akkoord_borger:
		frappe.throw(_("Een afwijking van de kwaliteitsborger sluit pas met zijn akkoord"))
	if not doc.uiterlijk:
		doc.uiterlijk = add_days(doc.gemeld_op or today(), {"Kritiek": 2, "Hoog": 7, "Midden": 14}.get(doc.ernst, 28))


def bijgewerkt(doc) -> None:
	plan = doc.name if doc.doctype == "Borgingsplan" else doc.plan
	if doc.doctype != "Borgingsplan" and plan:
		werk_stand_bij(plan)
	if doc.doctype == "Borgingsmoment" and doc.status == "Afgekeurd" and not frappe.db.exists("Borgingsafwijking", {"moment": doc.name}):
		frappe.get_doc({"doctype": "Borgingsafwijking", "plan": doc.plan, "moment": doc.name, "omschrijving": _kort(_("Afgekeurd: {0}").format(doc.omschrijving)),
			"bouwdeel": doc.bouwdeel, "ernst": "Hoog", "gemeld_door": doc.flags.gemeld_door or doc.controle_door, "verantwoordelijke": doc.medewerker,
			"toelichting": doc.opmerking_borger if doc.flags.gemeld_door == "Kwaliteitsborger" else None,
			"ifc_globalid": (doc.ifc_globalids or "").split("\n")[0].strip() or None}).insert(ignore_permissions=True)


def weg(doc) -> None:
	if doc.doctype == "Borgingsplan":
		for d in ("Borgingsafwijking", "Borgingsmoment"):
			for naam in frappe.get_all(d, filters={"plan": doc.name}, pluck="name"):
				frappe.delete_doc(d, naam, force=True)
	elif doc.plan and frappe.db.exists("Borgingsplan", doc.plan):
		frappe.flags.borging_weg = doc.name
		werk_stand_bij(doc.plan)
		frappe.flags.borging_weg = None


def _kort(tekst: str | None, lengte: int = 140) -> str:
	tekst = " ".join((tekst or "").split())
	return tekst if len(tekst) <= lengte else tekst[: lengte - 1] + "…"


# --- Wkb-check, bouwmelding en steekproef ----------------------------------------------------------------------------


def wkb_check(gevolgklasse, bouwwerk, soort_bouw="Nieuwbouw") -> tuple[int, str]:
	"""Valt dit bouwwerk onder de Wkb? Sinds 1 januari 2024 nieuwbouw in gevolgklasse 1."""
	if soort_bouw == "Verbouw":
		return 0, _("Verbouw valt op dit moment niet onder de Wkb; vrijwillig borgen kan. Controleer de actuele regels.")
	if str(gevolgklasse or "1") != "1":
		return 0, _("Gevolgklasse {0}: nog niet onder de Wkb; de gemeente toetst de bouwtechniek bij de vergunning.").format(gevolgklasse)
	if bouwwerk == "Anders":
		return 1, _("Gevolgklasse 1; ga na of het bouwwerk vergunningvrij is of onder een uitzondering valt.")
	return 1, _("Gevolgklasse 1 ({0}): bouwmelding, kwaliteitsborger en gereedmelding verplicht.").format(_(bouwwerk or "Woning"))


def bouwmelding_ontbreekt(doc) -> list[str]:
	"""Wat er nog ontbreekt voor de bouwmelding (art. 2.19 Bbl). Buiten de Wkb is er geen bouwmelding."""
	if not doc.wkb:
		return []
	uit = []
	for ok, tekst in (
		(doc.bedrijf, _("de bouwer")),
		(adres(doc), _("de locatie (het adres van de bouwmelding)")),
		(doc.omschrijving and doc.gebruiksfunctie, _("de omschrijving en de gebruiksfunctie")),
		(doc.kwaliteitsborger and doc.instrument, _("de kwaliteitsborger en het instrument")),
		(doc.risicos, _("de risicobeoordeling")),
		(not doc.is_new() and frappe.db.exists("Borgingsmoment", {"plan": doc.name}), _("het borgingsplan (borgingsmomenten)")),
	):
		if not ok:
			uit.append(tekst)
	start = frappe.db.get_value("Vergunning", doc.vergunning, "start_bouw") if doc.vergunning else None
	if start and date_diff(start, today()) < 28 and doc.status == "Concept":
		uit.append(_("de termijn: de bouwmelding moet minstens 4 weken voor de start ({0})").format(frappe.format(start, {"fieldtype": "Date"})))
	return uit


def adres(doc) -> str | None:
	"""Het adres van het bouwwerk: dat van de bouwmelding, anders dat van het project."""
	if doc.vergunning and (a := frappe.db.get_value("Vergunning", doc.vergunning, "adres")):
		return a
	if doc.project and frappe.get_meta("Project").has_field("custom_address"):
		return frappe.db.get_value("Project", doc.project, "custom_address")
	return None


def steekproef(bouwnummers: str | None, deel=10) -> list[str]:
	"""De referentiewoningen: de eerste, de laatste, de eerste van elk type, en verder gelijk verdeeld tot het deel
	(standaard 10%) is gehaald. `bouwnummers`: één per regel, nummer en type."""
	regels = [r.split(None, 1) for r in (bouwnummers or "").splitlines() if r.strip()]
	if not regels:
		return []
	nummers = [r[0] for r in regels]
	types = {r[0]: (r[1].strip() if len(r) > 1 else "") for r in regels}
	gekozen = {nummers[0], nummers[-1]}
	gezien = set()
	for nr in nummers:
		if types[nr] not in gezien:
			gezien.add(types[nr])
			gekozen.add(nr)
	nodig = max(len(gekozen), -(-len(nummers) * flt(deel or 10) // 100))
	stap = max(1, len(nummers) // int(nodig or 1))
	i = 0
	while len(gekozen) < nodig and i < len(nummers):
		gekozen.add(nummers[i])
		i += stap
	return [nr for nr in nummers if nr in gekozen]


def _risico_stand(doc) -> None:
	stand = {}
	for m in frappe.get_all("Borgingsmoment", filters={"plan": doc.name, "status": ("!=", "Vervallen")}, fields=["risico", "status"]):
		stand.setdefault(m.risico, []).append(m.status in AF)
	for r in doc.risicos:
		lijst = stand.get(r.risico) or []
		r.status = "Geborgd" if lijst and all(lijst) else "In uitvoering" if any(lijst) else "Open"


# --- de stand ----------------------------------------------------------------------------------------------------


def _stand(plan) -> dict:
	weg = frappe.flags.borging_weg or ""
	momenten = frappe.get_all("Borgingsmoment", filters={"plan": plan.name, "status": ("!=", "Vervallen"), "name": ("!=", weg)}, fields=["status", "gepland"])
	open_af = frappe.db.count("Borgingsafwijking", {"plan": plan.name, "status": ("in", OPEN_AFWIJKING), "name": ("!=", weg)})
	gedaan = sum(1 for m in momenten if m.status in AF)
	te_laat = sum(1 for m in momenten if m.status not in AF and m.gepland and getdate(m.gepland) < getdate(today()))
	plan.momenten, plan.gedaan, plan.te_laat, plan.afwijkingen_open = len(momenten), gedaan, te_laat, open_af
	plan.voortgang = round(100 * gedaan / len(momenten), 1) if momenten else 0
	plan.klaar_voor_gereedmelding = int(bool(momenten) and gedaan == len(momenten) and not open_af)
	return {k: plan.get(k) for k in ("momenten", "gedaan", "te_laat", "voortgang", "afwijkingen_open", "klaar_voor_gereedmelding")}


def werk_stand_bij(plan: str) -> dict:
	doc = frappe.get_doc("Borgingsplan", plan)
	uit = _stand(doc)
	frappe.db.set_value("Borgingsplan", plan, uit, update_modified=False)
	return uit


@frappe.whitelist()
def stand(plan: str) -> dict:
	frappe.has_permission("Borgingsplan", "read", doc=plan, throw=True)
	uit = werk_stand_bij(plan)
	uit["per_bouwdeel"] = frappe.db.sql(
		"""select bouwdeel, count(*) totaal, sum(status in ('Uitgevoerd','Akkoord','Vervallen')) gedaan
		from `tabBorgingsmoment` where plan=%s group by bouwdeel order by bouwdeel""", plan, as_dict=True)
	return uit


# --- de bibliotheek ----------------------------------------------------------------------------------------------


def _start(plan) -> str:
	return frappe.db.get_value("Project", plan.project, "expected_start_date") or today()


# Deze bouwdelen zijn één keer voor het hele werk; de rest per referentiewoning als er een steekproef is.
PER_WERK = ("Fundering", "Draagconstructie")


@frappe.whitelist(methods=["POST"])
def vul_uit_bibliotheek(plan: str) -> dict:
	"""Zet de risico's en momenten uit de bibliotheek in het plan; met referentiewoningen per woning. Wat er al staat,
	komt er niet nog eens in."""
	doc = frappe.get_doc("Borgingsplan", plan)
	doc.check_permission("write")
	al = {r.risico for r in doc.risicos}
	woningen = [w for w in (doc.referentiewoningen or "").splitlines() if w.strip()] or [None]
	start, risicos, momenten = _start(doc), 0, 0
	for bouwdeel, aspect, risico, maatregel, klassen, fase, lijst in BIBLIOTHEEK:
		if risico not in al:
			doc.append("risicos", {"bouwdeel": bouwdeel, "aspect": aspect, "risico": risico, "maatregel": maatregel, "ifc_klasse": klassen,
				"bewijs": lijst[0][1], "kans": "Midden", "gevolg": "Hoog" if aspect in ("Constructieve veiligheid", "Brandveiligheid") else "Midden"})
			risicos += 1
		for omschrijving, bewijs, aantal, eis, dagen in lijst:
			for i, woning in enumerate([None] if bouwdeel in PER_WERK else woningen):
				if frappe.db.exists("Borgingsmoment", {"plan": plan, "omschrijving": omschrijving, "bouwnummer": woning or ("is", "not set")}):
					continue
				frappe.get_doc({"doctype": "Borgingsmoment", "plan": plan, "omschrijving": omschrijving, "bouwdeel": bouwdeel, "aspect": aspect,
					"fase": fase, "bouwnummer": woning, "bewijs": bewijs, "aantal_bewijs": aantal, "eis": eis,
					# De woningen volgen elkaar op: elke volgende referentiewoning een paar dagen later.
					"gepland": add_days(start, dagen + 3 * i), "ifc_klasse": klassen.split(",")[0] if klassen else None, "risico": risico,
					# Voor het dichtmaken wacht het werk op de borger: wapening en isolatie.
					"stoppunt": int(omschrijving.startswith(("Wapening", "Gevelisolatie", "Dakisolatie")))}).insert()
				momenten += 1
	doc.save()
	werk_stand_bij(plan)
	return {"risicos": risicos, "momenten": momenten}


# --- dossiers ------------------------------------------------------------------------------------------------------

# Het dossier bevoegd gezag (art. 2.21 Bbl, onderdelen d tot en met i) en het consumentendossier (art. 7:757a BW).
DOSSIER = [
	("Bevoegd gezag", "d", "Verklaring van de kwaliteitsborger: het instrument, gewerkt volgens het instrument, het bouwwerk voldoet aan de bouwtechnische regels"),
	("Bevoegd gezag", "e", "Maatregelen uit het borgingsplan, voor zover van belang voor het bevoegd gezag"),
	("Bevoegd gezag", "f", "Gebruiksfuncties, verblijfsgebieden en -ruimten met afmetingen, bezetting en oppervlakte per gebruiksfunctie"),
	("Bevoegd gezag", "g", "Bewijs voor constructieve veiligheid, luchtverversing, energiezuinigheid en milieuprestatie"),
	("Bevoegd gezag", "h", "Gegevens over de brandveiligheid"),
	("Bevoegd gezag", "i", "Toegepaste gelijkwaardige maatregelen"),
	("Consument", "1", "Tekeningen en berekeningen van het bouwwerk en de installaties"),
	("Consument", "2", "Omschrijving van de toegepaste materialen en installaties"),
	("Consument", "3", "De gebruiksfuncties"),
	("Consument", "4", "Informatie voor het gebruik en het onderhoud"),
]
# Welke onderdelen XYZ zelf kan aantonen: (code, aspecten van de momenten die allemaal gedaan moeten zijn).
UIT_MOMENTEN = {"e": None, "g": ("Constructieve veiligheid", "Gezondheid", "Energiezuinigheid en milieu"), "h": ("Brandveiligheid",)}


def _vul_dossier(doc) -> None:
	al = {(d.dossier, d.code) for d in doc.dossieronderdelen}
	for dossier, code, wat in DOSSIER:
		if (dossier, code) not in al:
			doc.append("dossieronderdelen", {"dossier": dossier, "code": code, "onderdeel": wat, "status": "Ontbreekt"})
	if doc.is_new():
		return
	momenten = frappe.get_all("Borgingsmoment", filters={"plan": doc.name, "status": ("!=", "Vervallen")}, fields=["aspect", "status"])
	for d in doc.dossieronderdelen:
		if d.dossier != "Bevoegd gezag" or d.code not in UIT_MOMENTEN or d.bestand:
			continue
		aspecten = UIT_MOMENTEN[d.code]
		lijst = [m for m in momenten if aspecten is None or m.aspect in aspecten]
		if d.code == "i" or not lijst:
			continue
		d.status = "Aanwezig" if all(m.status in AF for m in lijst) else "Ontbreekt"
		d.toelichting = _("Uit de borgingsmomenten: {0} van {1} gedaan").format(sum(1 for m in lijst if m.status in AF), len(lijst))
	if not doc.gelijkwaardigheid:
		for d in doc.dossieronderdelen:
			if d.code == "i" and d.status == "Ontbreekt":
				d.status = "n.v.t."


def _html_dossier(doc, dossier: str) -> str:
	e = escape_html
	momenten = frappe.get_all("Borgingsmoment", filters={"plan": doc.name, "status": ("!=", "Vervallen")},
		fields=["name", "omschrijving", "bouwdeel", "aspect", "bouwnummer", "status", "uitgevoerd", "akkoord_borger", "eis"], order_by="bouwdeel, gepland")
	afwijkingen = frappe.get_all("Borgingsafwijking", filters={"plan": doc.name}, fields=["name", "omschrijving", "status", "ernst", "herstel"])
	regels = [f"<h1>{e(_('Dossier bevoegd gezag') if dossier == 'Bevoegd gezag' else _('Consumentendossier'))}</h1>",
		f"<p><b>{e(doc.titel)}</b><br>{e(_('Project'))}: {e(doc.project)} · {e(_('Adres'))}: {e(adres(doc) or '-')}<br>"
		f"{e(_('Bouwer'))}: {e(doc.bedrijf or '-')} · {e(_('Gebruiksfunctie'))}: {e(doc.gebruiksfunctie or '-')}<br>"
		f"{e(_('Kwaliteitsborger'))}: {e(doc.kwaliteitsborger or '-')} · {e(_('Instrument'))}: {e(doc.instrument or '-')}</p>",
		f"<h2>{e(_('Onderdelen'))}</h2><table border=1 cellpadding=4 style='border-collapse:collapse'><tr><th></th><th>{e(_('Wat'))}</th><th>{e(_('Stand'))}</th></tr>"]
	for d in doc.dossieronderdelen:
		if d.dossier == dossier:
			regels.append(f"<tr><td>{e(d.code)}</td><td>{e(d.onderdeel)}<br><small>{e(d.toelichting or '')}</small></td><td>{e(_(d.status))}</td></tr>")
	regels.append("</table>")
	if dossier == "Bevoegd gezag":
		regels.append(f"<h2>{e(_('Borgingsmomenten en bewijs'))}</h2><table border=1 cellpadding=4 style='border-collapse:collapse'>"
			f"<tr><th>{e(_('Bouwdeel'))}</th><th>{e(_('Moment'))}</th><th>{e(_('Woning'))}</th><th>{e(_('Stand'))}</th><th>{e(_('Datum'))}</th></tr>")
		for m in momenten:
			regels.append(f"<tr><td>{e(m.bouwdeel or '')}</td><td>{e(m.omschrijving)}<br><small>{e(m.eis or '')}</small></td><td>{e(m.bouwnummer or '')}</td>"
				f"<td>{e(_(m.status))}{' ✓' if m.akkoord_borger else ''}</td><td>{e(str(m.uitgevoerd or ''))}</td></tr>")
		regels.append(f"</table><h2>{e(_('Afwijkingen'))}</h2><ul>" + "".join(
			f"<li>{e(a.omschrijving)} ({e(_(a.ernst))}, {e(_(a.status))}){': ' + e(a.herstel) if a.herstel else ''}</li>" for a in afwijkingen) + "</ul>")
		if doc.gelijkwaardigheid:
			regels.append(f"<h2>{e(_('Gelijkwaardige maatregelen'))}</h2><p>{e(doc.gelijkwaardigheid)}</p>")
	else:
		if doc.kwaliteitsverklaringen:
			regels.append(f"<h2>{e(_('Toegepaste producten en kwaliteitsverklaringen'))}</h2><p>{e(doc.kwaliteitsverklaringen)}</p>")
	regels.append(f"<p><small>{e(_('Samengesteld op {0} uit borgingsplan {1}, versie {2}.').format(frappe.format(now_datetime(), {'fieldtype': 'Datetime'}), doc.name, doc.versie or 1))}</small></p>")
	return "<html><head><meta charset='utf-8'><style>body{font-family:sans-serif;font-size:11pt}</style></head><body>" + "\n".join(regels) + "</body></html>"


def _bewaar(doc, naam: str, inhoud, veld: str) -> str:
	oud = frappe.db.get_value("File", {"attached_to_doctype": "Borgingsplan", "attached_to_name": doc.name, "file_name": naam}, "name")
	if oud:
		frappe.delete_doc("File", oud, ignore_permissions=True)
	f = frappe.get_doc({"doctype": "File", "file_name": naam, "attached_to_doctype": "Borgingsplan", "attached_to_name": doc.name,
		"is_private": 1, "content": inhoud}).insert(ignore_permissions=True)
	frappe.db.set_value("Borgingsplan", doc.name, veld, f.file_url, update_modified=False)
	return f.file_url


@frappe.whitelist(methods=["POST"])
def maak_dossiers(plan: str) -> dict:
	"""Stelt het dossier voor het bevoegd gezag en het consumentendossier samen (HTML, af te drukken als PDF), en een
	zip met beide en al het bewijs in genummerde mappen per bouwdeel."""
	import io
	import zipfile

	doc = frappe.get_doc("Borgingsplan", plan)
	doc.check_permission("write")
	doc.save()  # de stand van de onderdelen bijwerken
	bg, cons = _html_dossier(doc, "Bevoegd gezag"), _html_dossier(doc, "Consument")
	uit = {"bevoegd_gezag": _bewaar(doc, f"dossier-bevoegd-gezag-{doc.name}.html", bg, "dossier_bevoegd_gezag"),
		"consument": _bewaar(doc, f"consumentendossier-{doc.name}.html", cons, "consumentendossier")}
	buffer = io.BytesIO()
	with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
		z.writestr("00 Dossier bevoegd gezag.html", bg)
		z.writestr("00 Consumentendossier.html", cons)
		for d in doc.dossieronderdelen:
			if d.bestand:
				_in_zip(z, d.bestand, f"01 Onderdelen/{d.dossier} {d.code} - {d.bestand.rsplit('/', 1)[-1]}")
		bouwdelen = sorted({m.bouwdeel or "Algemeen" for m in frappe.get_all("Borgingsmoment", filters={"plan": plan}, fields=["bouwdeel"])})
		for nr, bouwdeel in enumerate(bouwdelen, start=2):
			for m in frappe.get_all("Borgingsmoment", filters={"plan": plan, "bouwdeel": bouwdeel}, pluck="name"):
				for w in frappe.get_all("Borgingswaarneming", filters={"parent": m, "bestand": ("is", "set")}, fields=["bestand", "idx"]):
					_in_zip(z, w.bestand, f"{nr:02d} {bouwdeel}/{m} - {w.idx} - {w.bestand.rsplit('/', 1)[-1]}")
		for a in frappe.get_all("Borgingsafwijking", filters={"plan": plan, "herstel_bewijs": ("is", "set")}, fields=["name", "herstel_bewijs"]):
			_in_zip(z, a.herstel_bewijs, f"90 Afwijkingen en herstel/{a.name} - {a.herstel_bewijs.rsplit('/', 1)[-1]}")
		for url in (doc.model, doc.borgingslaag):
			if url:
				_in_zip(z, url, f"91 Model/{url.rsplit('/', 1)[-1]}")
	uit["zip"] = _bewaar(doc, f"dossiers-{doc.name}.zip", buffer.getvalue(), "dossier_zip")
	return uit


def _in_zip(z, url: str, pad: str) -> None:
	naam = frappe.db.get_value("File", {"file_url": url}, "name")
	if naam:
		try:
			z.writestr(pad, frappe.get_doc("File", naam).get_content())
		except Exception:
			z.writestr(pad + ".ontbreekt.txt", _("Het bestand {0} kon niet gelezen worden").format(url))


# --- de leeslink voor de kwaliteitsborger ----------------------------------------------------------------------------


@frappe.whitelist(methods=["POST"])
def maak_borger_link(plan: str, uren: int = 72, beoordelen: int = 1) -> dict:
	"""Een link waarmee de kwaliteitsborger zonder account het plan, de stand, het bewijs en de afwijkingen leest, en
	(met `beoordelen`) uitgevoerde momenten goed- of afkeurt. Hij verloopt na `uren`; een nieuwe link maakt de oude
	ongeldig."""
	import secrets

	doc = frappe.get_doc("Borgingsplan", plan)
	doc.check_permission("write")
	sleutel = secrets.token_urlsafe(24)
	tot = frappe.utils.add_to_date(now_datetime(), hours=cint(uren) or 72)
	link = frappe.utils.get_url(f"/borging/{sleutel}")
	frappe.db.set_value("Borgingsplan", plan, {"borger_sleutel": sleutel, "borger_link_tot": tot, "borger_link": link, "borger_mag_beoordelen": cint(beoordelen)}, update_modified=False)
	return {"link": link, "tot": str(tot)}


def plan_bij_sleutel(sleutel: str):
	"""Het plan bij een geldige leessleutel, of None."""
	if not sleutel or len(sleutel) < 20:
		return None
	naam = frappe.db.get_value("Borgingsplan", {"borger_sleutel": sleutel}, "name")
	if not naam:
		return None
	doc = frappe.get_doc("Borgingsplan", naam)
	if not doc.borger_link_tot or getdate(doc.borger_link_tot) < getdate(today()) or frappe.utils.get_datetime(doc.borger_link_tot) < now_datetime():
		return None
	return doc


# --- taken -------------------------------------------------------------------------------------------------------


@frappe.whitelist(methods=["POST"])
def maak_taken(plan: str) -> dict:
	"""Elk open moment en elke open afwijking zonder taak wordt een taak in het project, voor de uitvoerder."""
	doc = frappe.get_doc("Borgingsplan", plan)
	doc.check_permission("write")
	from frappe.desk.form.assign_to import add as wijs_toe

	eind = frappe.db.get_value("Project", doc.project, "expected_end_date")
	gemaakt = 0
	rijen = [("Borgingsmoment", m, m.gepland, m.medewerker, _("Borging")) for m in frappe.get_all("Borgingsmoment",
		filters={"plan": plan, "status": ("in", ("Gepland", "Afgekeurd")), "taak": ("is", "not set")}, fields=["name", "omschrijving", "gepland", "medewerker", "bouwdeel"])]
	rijen += [("Borgingsafwijking", a, a.uiterlijk, a.verantwoordelijke, _("Afwijking")) for a in frappe.get_all("Borgingsafwijking",
		filters={"plan": plan, "status": ("in", OPEN_AFWIJKING), "taak": ("is", "not set")}, fields=["name", "omschrijving", "uiterlijk", "verantwoordelijke", "bouwdeel"])]
	for doctype, r, termijn, medewerker, soort in rijen:
		taak = frappe.get_doc({"doctype": "Task", "subject": _kort(f"{soort} {r.bouwdeel or ''}: {r.omschrijving}".replace("  ", " ")),
			"project": doc.project, "company": doc.bedrijf,
			"exp_end_date": termijn if not (eind and termijn and getdate(termijn) > getdate(eind)) else None,
			"description": _("{0} {1} uit borgingsplan {2}").format(_(doctype), r.name, doc.name)}).insert()
		gebruiker = frappe.db.get_value("Employee", medewerker, "user_id") if medewerker else None
		if gebruiker:
			wijs_toe({"doctype": "Task", "name": taak.name, "assign_to": [gebruiker], "notify": 0})
		frappe.db.set_value(doctype, r.name, "taak", taak.name)
		gemaakt += 1
	return {"gemaakt": gemaakt}


def taak_bijgewerkt(taak, method=None) -> None:
	"""Een afwijking met een afgeronde taak is in herstel tot het bewijs er is; een moment volgt zijn taak niet,
	want daar hoort het bewijs bij."""
	if taak.status == "Completed":
		for naam in frappe.get_all("Borgingsafwijking", filters={"taak": taak.name, "status": "Open"}, pluck="name"):
			frappe.db.set_value("Borgingsafwijking", naam, "status", "In herstel")


# --- meldingen ---------------------------------------------------------------------------------------------------


def _meld(gebruiker, doctype, naam, tekst) -> None:
	if not gebruiker:
		return
	frappe.get_doc({"doctype": "Notification Log", "for_user": gebruiker, "type": "Alert", "document_type": doctype, "document_name": naam,
		"subject": tekst}).insert(ignore_permissions=True)


def meldingen(op=None) -> int:
	"""Een moment dat eraan komt of te laat is, en een afwijking over haar termijn. Geeft het aantal."""
	vandaag, n = getdate(op or today()), 0
	for m in frappe.get_all("Borgingsmoment", filters={"status": "Gepland", "gepland": ("is", "set")}, fields=["name", "omschrijving", "gepland", "medewerker", "owner"]):
		over = date_diff(m.gepland, vandaag)
		wie = (frappe.db.get_value("Employee", m.medewerker, "user_id") if m.medewerker else None) or m.owner
		if over in MELDEN:
			_meld(wie, "Borgingsmoment", m.name, _("Borgingsmoment {0}: {1}").format(_("vandaag") if over == 0 else _("morgen") if over == 1 else _("over {0} dagen").format(over), m.omschrijving))
			n += 1
		elif over == -1:
			_meld(wie, "Borgingsmoment", m.name, _("Borgingsmoment te laat, bewijs ontbreekt: {0}").format(m.omschrijving))
			n += 1
	for a in frappe.get_all("Borgingsafwijking", filters={"status": ("in", OPEN_AFWIJKING), "uiterlijk": ("is", "set")}, fields=["name", "omschrijving", "uiterlijk", "verantwoordelijke", "owner"]):
		if date_diff(a.uiterlijk, vandaag) == -1:
			wie = (frappe.db.get_value("Employee", a.verantwoordelijke, "user_id") if a.verantwoordelijke else None) or a.owner
			_meld(wie, "Borgingsafwijking", a.name, _("Afwijking niet op tijd hersteld: {0}").format(a.omschrijving))
			n += 1
	return n


def dagelijks() -> None:
	if aan():
		meldingen()
		for plan in frappe.get_all("Borgingsplan", filters={"status": ("in", ("Ingediend", "In uitvoering"))}, pluck="name"):
			werk_stand_bij(plan)


# --- het project ---------------------------------------------------------------------------------------------------


def project_dashboard(data: dict) -> dict:
	data = frappe._dict(data or {})
	data.setdefault("transactions", [])
	data["transactions"].append({"label": _("Kwaliteitsborging"), "items": ["Borgingsplan", "Borgingsmoment", "Borgingsafwijking"]})
	return data


# --- het model (IFC en IFCX) ---------------------------------------------------------------------------------------

LAAG = "oxyz::borging"  # de namespace van XYZ in IFCX, zoals ocss:: en oses:: bij de andere programma's
LAAG_SCHEMA = {
	"value": {
		"dataType": "Object",
		"objectRestrictions": {
			"values": {
				"status": {"dataType": "Enum", "enumRestrictions": {"options": ["gepland", "gedaan", "akkoord", "afgekeurd", "afwijking"]}},
				"momenten": {"dataType": "Integer"},
				"gedaan": {"dataType": "Integer"},
				"afwijkingen": {"dataType": "Integer"},
				"laatst": {"dataType": "String", "optional": True},
				"plan": {"dataType": "String"},
				"bewijs": {"dataType": "Array", "arrayRestrictions": {"value": {"dataType": "String"}}},
			}
		},
	}
}


def _bestand(url: str) -> tuple[str, str]:
	"""(naam, inhoud) van een bestand in de omgeving."""
	naam = frappe.db.get_value("File", {"file_url": url}, "name")
	if not naam:
		frappe.throw(_("Het bestand {0} staat niet in deze omgeving.").format(url))
	doc = frappe.get_doc("File", naam)
	doc.check_permission("read")
	ruw = doc.get_content()
	return doc.file_name or url, ruw.decode("utf-8", errors="replace") if isinstance(ruw, bytes) else ruw


def lees_elementen(tekst: str) -> list[dict]:
	"""De bouwdelen uit een IFCX-bestand (IFC5, JSON) of een IFC-bestand (STEP): klasse, naam, GlobalId en pad."""
	if tekst.lstrip().startswith("{"):
		from openaec_bouw.ifc import globalid

		knopen: dict[str, dict] = {}
		for laag in json.loads(tekst).get("data") or []:
			# IFCX legt lagen over elkaar: dezelfde knoop (pad) mag vaker voorkomen, de attributen vullen aan.
			knopen.setdefault(laag["path"], {}).update(laag.get("attributes") or {})
		uit = []
		for pad, a in knopen.items():
			klasse = (a.get("bsi::ifc::class") or {}).get("code")
			if not klasse:
				continue
			gid = (a.get("openaec::ifc4") or {}).get("globalId")
			if not gid:
				try:
					gid = globalid(pad)
				except ValueError:
					gid = ""
			uit.append({"klasse": klasse, "naam": a.get("bsi::ifc::prop::Name") or "", "globalid": gid, "pad": pad})
		return uit
	from openaec_bouw.ifc import lees

	return [{"klasse": _ifc_naam(e["klasse"]), "naam": e["naam"], "globalid": e["globalid"], "pad": None} for e in lees(tekst, schil=True)["elementen"]]


def _ifc_naam(hoofdletters: str) -> str:
	"""IFCSLAB → IfcSlab: de schrijfwijze van IFCX, voor één vergelijking."""
	from openaec_bouw.ifc import SCHIL

	return next((k for k in _KLASSEN if k.upper() == hoofdletters), hoofdletters.title())


_KLASSEN = sorted({k for rij in BIBLIOTHEEK for k in rij[4].split(",") if k} | {"IfcWallStandardCase", "IfcSlabStandardCase", "IfcStairFlight"})


@frappe.whitelist(methods=["POST"])
def uit_model(plan: str) -> dict:
	"""Koppelt de bouwdelen uit het model van het plan aan de momenten: per moment de GlobalId's van de elementen van
	zijn IFC-klassen. Een moment zonder elementen in het model blijft staan (niet alles is getekend)."""
	doc = frappe.get_doc("Borgingsplan", plan)
	doc.check_permission("write")
	if not doc.model:
		frappe.throw(_("Hang eerst het bouwmodel (IFC of IFCX) aan het plan"))
	elementen = lees_elementen(_bestand(doc.model)[1])
	per_klasse: dict[str, list[dict]] = {}
	for e in elementen:
		k = {"IfcWallStandardCase": "IfcWall", "IfcSlabStandardCase": "IfcSlab", "IfcStairFlight": "IfcStair"}.get(e["klasse"], e["klasse"])
		if e["globalid"]:
			per_klasse.setdefault(k, []).append(e)
	risico_klassen = {r.risico: [k.strip() for k in (r.ifc_klasse or "").split(",") if k.strip()] for r in doc.risicos}
	momenten = frappe.get_all("Borgingsmoment", filters={"plan": plan}, fields=["name", "ifc_klasse", "risico", "bouwnummer"])
	# Herkent het model de woningen (in de naam: "woning 5" of "bouwnummer 5")? Dan alleen de bouwdelen van die woning.
	per_woning = any(_van_woning(e, m.bouwnummer) for m in momenten if m.bouwnummer for e in elementen)
	gekoppeld = 0
	for m in momenten:
		klassen = risico_klassen.get(m.risico) or ([m.ifc_klasse] if m.ifc_klasse else [])
		ids = [e["globalid"] for k in klassen for e in per_klasse.get(k, []) if not (per_woning and m.bouwnummer) or _van_woning(e, m.bouwnummer)]
		if ids:
			frappe.db.set_value("Borgingsmoment", m.name, "ifc_globalids", "\n".join(dict.fromkeys(ids)))
			gekoppeld += 1
	return {"elementen": len(elementen), "momenten_gekoppeld": gekoppeld, "per_woning": per_woning, "klassen": {k: len(v) for k, v in sorted(per_klasse.items())}}


def _van_woning(element: dict, nummer: str | None) -> bool:
	import re

	return bool(nummer) and bool(re.search(rf"\b(woning|bouwnummer|bnr)\s*{re.escape(str(nummer))}\b", element.get("naam") or "", re.I))


def _status_element(momenten: list, afwijkingen: int) -> str:
	if afwijkingen:
		return "afwijking"
	if any(m.status == "Afgekeurd" for m in momenten):
		return "afgekeurd"
	if momenten and all(m.status in ("Akkoord", "Vervallen") for m in momenten):
		return "akkoord"
	if momenten and all(m.status in AF for m in momenten):
		return "gedaan"
	return "gepland"


@frappe.whitelist(methods=["POST"])
def maak_borgingslaag(plan: str) -> dict:
	"""De stand per bouwdeel als IFCX-laag: per element van het model een attribuut `oxyz::borging` met de status,
	de momenten en het bewijs. De laag verandert het model niet; een viewer legt hem eroverheen en kleurt erop."""
	doc = frappe.get_doc("Borgingsplan", plan)
	doc.check_permission("write")
	if not doc.model:
		frappe.throw(_("Hang eerst het bouwmodel (IFC of IFCX) aan het plan"))
	naam, tekst = _bestand(doc.model)
	elementen = {e["globalid"]: e for e in lees_elementen(tekst) if e["globalid"]}
	momenten = frappe.get_all("Borgingsmoment", filters={"plan": plan}, fields=["name", "status", "uitgevoerd", "ifc_globalids"])
	afwijkingen = frappe.get_all("Borgingsafwijking", filters={"plan": plan, "status": ("in", OPEN_AFWIJKING)}, fields=["name", "ifc_globalid", "moment"])
	per_element: dict[str, list] = {}
	for m in momenten:
		for gid in (m.ifc_globalids or "").split():
			per_element.setdefault(gid, []).append(m)
	data = []
	from openaec_bouw.ifc import globalid

	for gid, lijst in per_element.items():
		e = elementen.get(gid)
		open_af = sum(1 for a in afwijkingen if a.ifc_globalid == gid or a.moment in {m.name for m in lijst})
		data.append({
			# Zelfde pad als in het model (IFCX), of het pad dat bij de GlobalId hoort (IFC): de laag valt erover.
			"path": (e or {}).get("pad") or _pad_bij(gid),
			"attributes": {LAAG: {
				"status": _status_element(lijst, open_af),
				"momenten": len(lijst),
				"gedaan": sum(1 for m in lijst if m.status in AF),
				"afwijkingen": open_af,
				"laatst": str(max((m.uitgevoerd for m in lijst if m.uitgevoerd), default="")) or None,
				"plan": doc.name,
				"bewijs": [m.name for m in lijst],
			}},
		})
	for d in data:
		if d["attributes"][LAAG]["laatst"] is None:
			del d["attributes"][LAAG]["laatst"]
	laag = {
		"header": {"id": f"oxyz:borging:{doc.name}", "ifcxVersion": "ifcx_alpha", "dataVersion": "1.0.0",
			"author": "OpenAEC XYZ", "timestamp": now_datetime().isoformat()},
		"imports": [],
		"schemas": {LAAG: LAAG_SCHEMA},
		"data": data,
	}
	bestandsnaam = f"borging-{doc.name}.ifcx"
	oud = frappe.db.get_value("File", {"attached_to_doctype": "Borgingsplan", "attached_to_name": doc.name, "file_name": bestandsnaam}, "name")
	if oud:
		frappe.delete_doc("File", oud, ignore_permissions=True)
	f = frappe.get_doc({"doctype": "File", "file_name": bestandsnaam, "attached_to_doctype": "Borgingsplan", "attached_to_name": doc.name,
		"is_private": 1, "content": json.dumps(laag, ensure_ascii=False, indent=1)}).insert(ignore_permissions=True)
	frappe.db.set_value("Borgingsplan", doc.name, "borgingslaag", f.file_url, update_modified=False)
	return {"elementen": len(data), "bestand": f.file_url, "model": naam}


def _pad_bij(gid: str) -> str:
	"""Het pad (UUID) bij een GlobalId van 22 tekens, zoals IFCX ze schrijft."""
	from openaec_bouw.ifc import _TEKENS

	getal = 0
	for teken in gid:
		getal = getal * 64 + _TEKENS.index(teken)
	import uuid

	return str(uuid.UUID(int=getal))


# --- de stand in 3D ------------------------------------------------------------------------------------------------

KLEUR = {"gepland": "#9aa5b1", "gedaan": "#4e79a7", "akkoord": "#2e9d5b", "afgekeurd": "#d1453b", "afwijking": "#f28e2b"}


def _maal(m, p):
	return [m[0][0] * p[0] + m[1][0] * p[1] + m[2][0] * p[2] + m[3][0], m[0][1] * p[0] + m[1][1] * p[1] + m[2][1] * p[2] + m[3][1],
		m[0][2] * p[0] + m[1][2] * p[1] + m[2][2] * p[2] + m[3][2]]


def vormen_ifcx(tekst: str) -> list[dict]:
	"""De vormen per element uit een IFCX-bestand: de meshes (`usd::usdgeom::mesh`) van het element en zijn delen, met
	de verschuivingen (`usd::xformop`) onderweg. Een element is een knoop met een IFC-klasse die geen plek is."""
	from openaec_bouw.ifc import globalid

	knopen: dict[str, dict] = {}
	for laag in json.loads(tekst).get("data") or []:
		k = knopen.setdefault(laag["path"], {"attributes": {}, "children": {}})
		k["attributes"].update(laag.get("attributes") or {})
		k["children"].update(laag.get("children") or {})
	plek = {"IfcProject", "IfcSite", "IfcBuilding", "IfcBuildingStorey", "IfcSpace"}

	def klasse(pad):
		return ((knopen.get(pad) or {}).get("attributes", {}).get("bsi::ifc::class") or {}).get("code")

	def verzamel(pad, matrix, p, i, diepte=0):
		k = knopen.get(pad)
		if not k or diepte > 32:
			return
		m = (k["attributes"].get("usd::xformop") or {}).get("transform")
		if m:
			matrix = m if matrix is None else [[sum(m[r][x] * matrix[x][c] for x in range(4)) for c in range(4)] for r in range(4)]
		mesh = k["attributes"].get("usd::usdgeom::mesh")
		if mesh and mesh.get("points") and mesh.get("faceVertexIndices"):
			begin = len(p) // 3
			for punt in mesh["points"]:
				p.extend(_maal(matrix, punt) if matrix else punt)
			i.extend(begin + n for n in mesh["faceVertexIndices"])
		for kind in k["children"].values():
			if not (klasse(kind) and klasse(kind) not in plek):  # een ander element tekent zichzelf
				verzamel(kind, matrix, p, i, diepte + 1)

	uit = []
	for pad, k in knopen.items():
		code = klasse(pad)
		if not code or code in plek:
			continue
		p, i = [], []
		verzamel(pad, None, p, i)
		if p:
			gid = (k["attributes"].get("openaec::ifc4") or {}).get("globalId") or globalid(pad)
			uit.append({"id": gid, "klasse": code, "naam": k["attributes"].get("bsi::ifc::prop::Name") or "", "p": [round(x, 4) for x in p], "i": i})
	return uit


@frappe.whitelist()
def borging_3d(plan: str) -> dict:
	"""Het model van een plan in 3D met per bouwdeel de stand: de vormen, de kleur en de momenten."""
	frappe.has_permission("Borgingsplan", "read", doc=plan, throw=True)
	doc = frappe.get_doc("Borgingsplan", plan)
	if not doc.model:
		return {"dingen": [], "fout": _("Er hangt nog geen model aan dit plan")}
	tekst = _bestand(doc.model)[1]
	if tekst.lstrip().startswith("{"):
		dingen = vormen_ifcx(tekst)
	else:
		from openaec_bouw import ifc_vorm

		dingen = [{"id": d["id"], "klasse": _ifc_naam(d["klasse"]), "naam": "", "p": d["p"], "i": d["i"]} for d in ifc_vorm.vormen(tekst)["dingen"]]
	momenten = frappe.get_all("Borgingsmoment", filters={"plan": plan}, fields=["name", "omschrijving", "status", "bouwnummer", "gepland", "ifc_globalids"])
	open_af = frappe.get_all("Borgingsafwijking", filters={"plan": plan, "status": ("in", OPEN_AFWIJKING)}, fields=["name", "omschrijving", "ifc_globalid", "moment"])
	per: dict[str, list] = {}
	for m in momenten:
		for gid in (m.ifc_globalids or "").split():
			per.setdefault(gid, []).append(m)
	stand = {}
	for d in dingen:
		lijst = per.get(d["id"])
		if not lijst:
			continue
		namen = {m.name for m in lijst}
		af = [a for a in open_af if a.ifc_globalid == d["id"] or a.moment in namen]
		status = _status_element(lijst, len(af))
		stand[d["id"]] = {"status": status, "kleur": KLEUR[status],
			"momenten": [{"name": m.name, "omschrijving": m.omschrijving, "status": m.status, "bouwnummer": m.bouwnummer} for m in lijst],
			"afwijkingen": [{"name": a.name, "omschrijving": a.omschrijving} for a in af]}
	return {"plan": doc.name, "titel": doc.titel, "dingen": dingen, "stand": stand, "kleuren": KLEUR}


# --- de kwaliteitsborger via de link: akkoord en afkeur ------------------------------------------------------------


def _plan_of_fout(sleutel: str):
	doc = plan_bij_sleutel(sleutel)
	if not doc:
		raise frappe.PermissionError(_("Deze link is niet geldig of verlopen"))
	if not doc.borger_mag_beoordelen:
		raise frappe.PermissionError(_("Met deze link kun je alleen lezen"))
	return doc


@frappe.whitelist(allow_guest=True, methods=["POST"])
def borger_oordeel(sleutel: str, moment: str, oordeel: str, opmerking: str | None = None) -> dict:
	"""De kwaliteitsborger keurt een uitgevoerd moment goed of af, zonder account. Afkeur wordt een afwijking die de
	borger meldde. Wie het deed, staat in de opmerking en in het logboek van het moment."""
	plan = _plan_of_fout(sleutel)
	if oordeel not in ("Akkoord", "Afgekeurd"):
		frappe.throw(_("Kies akkoord of afgekeurd"))
	m = frappe.get_doc("Borgingsmoment", moment)
	if m.plan != plan.name:
		raise frappe.PermissionError(_("Dit moment hoort niet bij dit plan"))
	if m.status not in ("Uitgevoerd", "Akkoord", "Afgekeurd"):
		frappe.throw(_("Dit moment is nog niet uitgevoerd"))
	tekst = (opmerking or "").strip()[:500]
	m.flags.ignore_permissions = True
	m.opmerking_borger = tekst or m.opmerking_borger
	if oordeel == "Akkoord":
		m.update({"akkoord_borger": 1, "akkoord_op": today(), "status": "Akkoord"})
	else:
		m.update({"akkoord_borger": 0, "status": "Afgekeurd"})
		m.flags.gemeld_door = "Kwaliteitsborger"
	m.save(ignore_permissions=True)
	m.add_comment("Comment", _("Kwaliteitsborger via de link ({0}): {1}{2}").format(plan.kwaliteitsborger or "-", _(oordeel), f" — {tekst}" if tekst else ""))
	return {"moment": m.name, "status": m.status}


# --- de onderaannemer via een herstellink ----------------------------------------------------------------------------

TOEGESTAAN = {"image/jpeg", "image/png", "image/webp", "image/heic", "application/pdf"}
MAX_BESTAND = 8 * 1024 * 1024


@frappe.whitelist(methods=["POST"])
def maak_herstellink(afwijking: str, uren: int = 168) -> dict:
	"""Een link waarmee de onderaannemer (zonder account) deze ene afwijking ziet en het herstel meldt, met foto."""
	import secrets

	doc = frappe.get_doc("Borgingsafwijking", afwijking)
	doc.check_permission("write")
	sleutel = secrets.token_urlsafe(24)
	tot = frappe.utils.add_to_date(now_datetime(), hours=cint(uren) or 168)
	link = frappe.utils.get_url(f"/herstel/{sleutel}")
	frappe.db.set_value("Borgingsafwijking", afwijking, {"herstel_sleutel": sleutel, "herstel_link_tot": tot, "herstel_link": link}, update_modified=False)
	return {"link": link, "tot": str(tot)}


def afwijking_bij_sleutel(sleutel: str):
	if not sleutel or len(sleutel) < 20:
		return None
	naam = frappe.db.get_value("Borgingsafwijking", {"herstel_sleutel": sleutel}, "name")
	if not naam:
		return None
	doc = frappe.get_doc("Borgingsafwijking", naam)
	if not doc.herstel_link_tot or frappe.utils.get_datetime(doc.herstel_link_tot) < now_datetime():
		return None
	return doc


@frappe.whitelist(allow_guest=True, methods=["POST"])
def meld_herstel(sleutel: str, herstel: str, bestandsnaam: str | None = None, inhoud: str | None = None) -> dict:
	"""De onderaannemer meldt het herstel: wat er gedaan is en een foto of document (base64, hoogstens 8 MB). De
	afwijking gaat naar hersteld; sluiten blijft aan de aannemer (en bij een afwijking van de borger aan de borger)."""
	import base64
	import mimetypes

	doc = afwijking_bij_sleutel(sleutel)
	if not doc:
		raise frappe.PermissionError(_("Deze link is niet geldig of verlopen"))
	if doc.status in ("Hersteld", "Gesloten"):
		frappe.throw(_("Het herstel is al gemeld"))
	herstel = (herstel or "").strip()[:1000]
	if not herstel or not inhoud:
		frappe.throw(_("Beschrijf het herstel en voeg een foto of document toe"))
	soort = mimetypes.guess_type(bestandsnaam or "")[0]
	if soort not in TOEGESTAAN:
		frappe.throw(_("Alleen een foto (jpg, png, webp, heic) of een pdf"))
	data = base64.b64decode(inhoud.split(",", 1)[-1], validate=True)
	if len(data) > MAX_BESTAND:
		frappe.throw(_("Het bestand is groter dan 8 MB"))
	f = frappe.get_doc({"doctype": "File", "file_name": f"herstel-{doc.name}-{frappe.scrub(bestandsnaam)[-40:]}", "attached_to_doctype": "Borgingsafwijking",
		"attached_to_name": doc.name, "is_private": 1, "content": data}).insert(ignore_permissions=True)
	doc.update({"herstel": herstel, "herstel_bewijs": f.file_url, "status": "Hersteld"})
	doc.save(ignore_permissions=True)
	doc.add_comment("Comment", _("Herstel gemeld via de herstellink ({0})").format(doc.onderaannemer or "-"))
	# De link is eenmalig: na de melding vervalt hij.
	frappe.db.set_value("Borgingsafwijking", doc.name, {"herstel_sleutel": None, "herstel_link_tot": None}, update_modified=False)
	return {"afwijking": doc.name, "status": doc.status}


# --- in het veld (het scherm van Y) ----------------------------------------------------------------------------------


@frappe.whitelist()
def veld_momenten(project: str | None = None, alles: int = 0) -> list[dict]:
	"""De momenten voor de telefoon: wat open staat, het eerst geplande bovenaan. Zonder `alles` alleen die van de
	gebruiker (als uitvoerder) en die zonder uitvoerder."""
	frappe.has_permission("Borgingsmoment", "read", throw=True)
	filters = {"status": ("in", ("Gepland", "Afgekeurd"))}
	if project:
		filters["project"] = project
	momenten = frappe.get_list("Borgingsmoment", filters=filters,
		fields=["name", "omschrijving", "plan", "project", "bouwdeel", "bouwnummer", "fase", "gepland", "status", "bewijs", "aantal_bewijs", "eis", "stoppunt", "medewerker"],
		order_by="gepland asc", limit_page_length=200)
	if not cint(alles):
		ik = frappe.db.get_value("Employee", {"user_id": frappe.session.user}, "name")
		momenten = [m for m in momenten if not m.medewerker or m.medewerker == ik]
	namen = {p.name: p.project_name for p in frappe.get_all("Project", filters={"name": ("in", list({m.project for m in momenten if m.project}) or [""])}, fields=["name", "project_name"])}
	for m in momenten:
		m.project_naam = namen.get(m.project) or m.project
		m.aantal = frappe.db.count("Borgingswaarneming", {"parent": m.name, "parenttype": "Borgingsmoment", "soort": ("!=", "Opmerking")})
	return momenten


@frappe.whitelist(methods=["POST"])
def leg_vast(moment: str, soort: str = "Foto", omschrijving: str | None = None, meetwaarde=None, eenheid: str | None = None,
		voldoet: str = "Ja", breedte=None, lengte=None, bestandsnaam: str | None = None, inhoud: str | None = None, klaar: int = 0) -> dict:
	"""Een waarneming vanuit het veld: een foto of document (base64), een meting, met de plek. Met `klaar` gaat het
	moment naar uitgevoerd (als het bewijs compleet is; anders zegt het wat er ontbreekt). Een foto wordt ook een
	bouwfoto van het project, niet gedeeld met de klant."""
	import base64
	import mimetypes

	m = frappe.get_doc("Borgingsmoment", moment)
	m.check_permission("write")
	bestand, bouwfoto = None, None
	if inhoud:
		data = base64.b64decode(inhoud.split(",", 1)[-1], validate=True)
		if len(data) > MAX_BESTAND:
			frappe.throw(_("Het bestand is groter dan 8 MB"))
		if mimetypes.guess_type(bestandsnaam or "")[0] not in TOEGESTAAN:
			frappe.throw(_("Alleen een foto (jpg, png, webp, heic) of een pdf"))
		f = frappe.get_doc({"doctype": "File", "file_name": f"{m.name}-{frappe.scrub(bestandsnaam)[-40:]}", "attached_to_doctype": "Borgingsmoment",
			"attached_to_name": m.name, "is_private": 1, "content": data}).insert()
		bestand = f.file_url
		if soort == "Foto" and m.project:
			bouwfoto = frappe.get_doc({"doctype": "Bouwfoto", "project": m.project, "datum": today(), "foto": bestand, "gedeeld": 0,
				"bijschrift": _kort(f"{m.omschrijving}{' — ' + m.bouwnummer if m.bouwnummer else ''}: {omschrijving or ''}")}).insert().name
	m.append("waarnemingen", {"soort": soort, "omschrijving": omschrijving, "meetwaarde": flt(meetwaarde) if meetwaarde not in (None, "") else None,
		"eenheid": eenheid, "eis": m.eis if soort == "Meting" else None, "voldoet": voldoet if voldoet in ("Ja", "Nee", "n.v.t.") else "Ja",
		"bestand": bestand, "bouwfoto": bouwfoto, "datum": now_datetime(), "door": frappe.session.user,
		"breedte": flt(breedte) or None, "lengte": flt(lengte) or None})
	if cint(klaar):
		m.status = "Afgekeurd" if any(w.voldoet == "Nee" for w in m.waarnemingen) else "Uitgevoerd"
	m.save()
	return {"moment": m.name, "status": m.status, "aantal": len(m.waarnemingen)}
