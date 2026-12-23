"""De koper en zijn woning: zelf opties kiezen, de woning inrichten, delen met een leverancier, en wat hij nog moet regelen.

Dit bouwt voort op de kopersbegeleiding (`kopers.py`): daar kiest de kopersbegeleider, hier doet de koper het zelf in het
klantenportaal, op `/portaal/w/<bouwnummer>`.

- **Het bedrijf bepaalt wat mag**, per project (velden op het project): zelf opties kiezen, de woning inrichten, delen
  met een leverancier, en de lijst met wat de koper nog moet regelen. Alles staat uit tot het bedrijf het aanzet.
- **Zelf kiezen** (`portaal_kies`): de koper kiest uit de optielijst van zijn woningtype. Zijn keuze is zijn akkoord;
  vraagt de goedkeuringsregel ook een ander (de projectleider), dan wacht de optie daarop. Een optie die definitief is,
  haalt hij niet zelf meer weg.
- **Inrichten** (`bewaar_inrichting`): per ruimte een vloer, een wand, een plafond en raambekleding uit de **afwerkingen**
  van het bedrijf. Het is de schets van de koper: er wordt niets mee besteld. De ruimtes en hun maten staan op het
  woningtype; een ruimte kan bij een optie horen (de aanbouw) en is er dan alleen als de koper die koos.
- **Delen** (`deel`): een link voor een keukenleverancier of een andere leverancier, met de plattegrond, de maten en (als
  de koper dat wil) de inrichting en de gekozen opties. Zonder prijzen en zonder de naam van de koper; de link verloopt
  en is in te trekken.
- **Nog te regelen** (`regellijst`): de **regelpunten** van het bedrijf, uitgerekend voor deze woning: vloerbedekking per
  ruimte in vierkante meters met snijverlies, plinten in meters, raambekleding per raam. Een punt vervalt als de koper
  een betaalde optie koos waarmee het bedrijf het regelt. De koper vinkt af wat hij heeft geregeld.
- **Het model op de Git-server** (`samenstelling`, `naar_git`): het model van een bouwnummer is het moedermodel van
  zijn type met de lagen van de definitieve opties erop. Dat staat als `.ifcx` in de repository van het woningtype, en
  wordt bijgewerkt zodra een wijziging definitief is. De inrichting van de koper staat er als eigen laag in
  (`oxyz::inrichting`).
"""

import base64
import hashlib
import json
import math
import secrets

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, get_url, getdate, now_datetime, today

from openaec_bouw import kopers, portaal
from openaec_bouw.laag import VOORVOEGSEL

ONDERDELEN = ("Vloer", "Wand", "Plafond", "Raambekleding")
GELDIG_DAGEN = 60
MAX_DELINGEN = 20
LAAG = "oxyz::inrichting"
RECHTEN = ("kiest", "richt_in", "regellijst", "deelt")
TIMEOUT = 15


def _v(naam, soort, label=None, **rest):
	return {"fieldname": VOORVOEGSEL + naam, "fieldtype": soort, **({"label": label} if label else {}), **rest}


VELDEN = {
	"Project": [
		_v("sectie_koper", "Section Break", "Wat de koper zelf mag in het portaal", insert_after="xyz_locatie", collapsible=1),
		_v("koper_kiest", "Check", "Zelf opties kiezen", insert_after="xyz_sectie_koper", description="Uit de optielijst van zijn woningtype, tot de sluitingsdatum."),
		_v("koper_richt_in", "Check", "De woning inrichten", insert_after="xyz_koper_kiest", description="Per ruimte een vloer, een wand en raambekleding kiezen op de plattegrond."),
		_v("kolom_koper", "Column Break", insert_after="xyz_koper_richt_in"),
		_v("koper_regellijst", "Check", "De lijst met wat hij nog moet regelen", insert_after="xyz_kolom_koper", description="De regelpunten, met de hoeveelheden uit de maten van zijn woning."),
		_v("koper_deelt", "Check", "Delen met een leverancier", insert_after="xyz_koper_regellijst", description="Een link met de plattegrond en de maten, voor een keukenleverancier of een stoffeerder."),
	],
}


def na_migratie() -> None:
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(VELDEN, update=True)


# --- wie mag wat ------------------------------------------------------------------------------------------------


def mag(project: str) -> frappe._dict:
	"""Wat het bedrijf de kopers van dit project laat doen."""
	velden = [f"{VOORVOEGSEL}koper_{r}" for r in RECHTEN]
	if not frappe.db.has_column("Project", velden[0]):
		return frappe._dict({r: False for r in RECHTEN})
	rij = frappe.db.get_value("Project", project, velden, as_dict=True) or {}
	return frappe._dict({r: bool(rij.get(f"{VOORVOEGSEL}koper_{r}")) for r in RECHTEN})


def _wie(bouwnummer: str, recht: str | None = None) -> frappe._dict:
	"""Wie kijkt er naar dit bouwnummer: de koper zelf of het bedrijf. Een ander krijgt een PermissionError, zonder te
	horen of het bouwnummer bestaat. Met `recht`: alleen als het project dat de koper toestaat."""
	bn = frappe.db.get_value("Bouwnummer", bouwnummer, ["name", "nummer", "project", "woningtype", "koper", "adres"], as_dict=True)
	if not bn or frappe.session.user == "Guest":
		frappe.throw(_("Deze pagina bestaat niet of de link is verlopen."), frappe.PermissionError)
	t = portaal.toegang(bn.project)
	if t.soort == "klant" and (not bn.koper or bn.koper not in portaal.klanten_van(bn.project)):
		frappe.throw(_("Deze pagina bestaat niet of de link is verlopen."), frappe.PermissionError)
	rechten = mag(bn.project)
	if recht and not rechten[recht]:
		frappe.throw(_("Dit staat voor dit project niet aan."), frappe.PermissionError)
	return frappe._dict(bn=bn, soort=t.soort, mag=rechten)


# --- de ruimtes -------------------------------------------------------------------------------------------------


def _gekozen(bouwnummer: str) -> list[frappe._dict]:
	"""De opties van dit bouwnummer die gekozen zijn (definitief of onderweg), met code, categorie en prijs."""
	rijen = frappe.get_all("Wijziging", filters={"bouwnummer": bouwnummer, "soort": "Kopersoptie", "status": ("in", (*kopers.OPEN, "Goedgekeurd"))}, fields=["kopersoptie", "status", "prijs"])
	opties = {o.name: o for o in frappe.get_all("Kopersoptie", filters={"name": ("in", [r.kopersoptie for r in rijen] or [""])}, fields=["name", "code", "titel", "categorie", "model_pad", "omschrijving"])}
	return [frappe._dict(**opties[r.kopersoptie], status=r.status, prijs=r.prijs) for r in rijen if r.kopersoptie in opties]


def ruimtes(bouwnummer: str) -> list[frappe._dict]:
	"""De ruimtes van deze woning met hun maten: die van het woningtype, met de ruimtes van de gekozen opties erbij.
	Een ruimte van een optie met de naam van een andere vervangt die (de woonkamer met de aanbouw eraan)."""
	type_ = frappe.db.get_value("Bouwnummer", bouwnummer, "woningtype")
	codes = {o.code for o in _gekozen(bouwnummer) if o.code}
	rijen = frappe.get_all("Woningtype Ruimte", filters={"parent": type_, "parenttype": "Woningtype"}, fields=["ruimte", "verdieping", "soort", "x", "y", "breedte", "diepte", "hoogte", "ramen", "optie_code"], order_by="idx")
	vervangen = {(r.verdieping, r.ruimte) for r in rijen if r.optie_code and r.optie_code in codes}
	uit = []
	for r in rijen:
		if (r.optie_code and r.optie_code not in codes) or (not r.optie_code and (r.verdieping, r.ruimte) in vervangen):
			continue
		b, d, h = flt(r.breedte), flt(r.diepte), flt(r.hoogte) or 2.6
		r.update(oppervlakte=round(b * d, 2), omtrek=round(2 * (b + d), 2), wand=round(2 * (b + d) * h, 2), binnen=r.verdieping != "Buiten", ramen=cint(r.ramen))
		uit.append(r)
	return uit


def reken_type(doc) -> None:
	"""Bij het opslaan van een woningtype: de oppervlakte per ruimte, en de repository in één schrijfwijze."""
	for r in doc.get("ruimtes") or []:
		if flt(r.breedte) < 0 or flt(r.diepte) < 0:
			frappe.throw(_("Een maat van ruimte {0} is negatief.").format(r.ruimte))
		r.oppervlakte = round(flt(r.breedte) * flt(r.diepte), 1)
	if doc.get("model_repo"):
		doc.model_repo = doc.model_repo.strip().strip("/")
		if doc.model_repo.count("/") != 1 or ".." in doc.model_repo:
			frappe.throw(_("De repository is een eigenaar en een naam, zoals bouw/lindehof."))


# --- de inrichting ----------------------------------------------------------------------------------------------


def afwerkingen(project: str) -> list[dict]:
	return frappe.get_all(
		"Afwerking", filters={"actief": 1}, or_filters=[{"project": project}, {"project": ("is", "not set")}],
		fields=["name", "titel", "onderdeel", "kleur", "richtprijs", "eenheid", "omschrijving"], order_by="onderdeel, titel", limit=500,
	)


def inrichting(bouwnummer: str) -> dict:
	"""Wat de koper koos: `{ruimte: {onderdeel: {afwerking, titel, kleur, notitie}}}`."""
	uit: dict = {}
	rijen = frappe.get_all("Woninginrichting Keuze", filters={"parent": bouwnummer, "parenttype": "Woninginrichting"}, fields=["ruimte", "onderdeel", "afwerking", "notitie"], order_by="idx")
	namen = {a.name: a for a in frappe.get_all("Afwerking", filters={"name": ("in", [r.afwerking for r in rijen if r.afwerking] or [""])}, fields=["name", "titel", "kleur", "richtprijs", "eenheid"])}
	for r in rijen:
		a = namen.get(r.afwerking) or frappe._dict()
		uit.setdefault(r.ruimte, {})[r.onderdeel] = {"afwerking": r.afwerking, "titel": a.get("titel"), "kleur": a.get("kleur"), "richtprijs": a.get("richtprijs"), "eenheid": a.get("eenheid"), "notitie": r.notitie}
	return uit


def _doc(bouwnummer: str):
	if frappe.db.exists("Woninginrichting", bouwnummer):
		return frappe.get_doc("Woninginrichting", bouwnummer)
	return frappe.get_doc({"doctype": "Woninginrichting", "bouwnummer": bouwnummer})


def _bewaar(doc) -> None:
	doc.bijgewerkt_door, doc.bijgewerkt_op = frappe.utils.get_fullname(frappe.session.user), now_datetime()
	doc.save(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def bewaar_inrichting(bouwnummer: str, keuzes: str | list) -> dict:
	"""Bewaar de inrichting van de koper: `[{ruimte, onderdeel, afwerking, notitie}]`. Dit vervangt wat er stond; de
	volgende keer staat het er weer."""
	w = _wie(bouwnummer, "richt_in")
	if isinstance(keuzes, str):
		keuzes = json.loads(keuzes)
	if not isinstance(keuzes, list) or len(keuzes) > 400:
		frappe.throw(_("De inrichting is niet te lezen."))
	bestaat = {r.ruimte for r in ruimtes(bouwnummer)}
	soort = {a["name"]: a["onderdeel"] for a in afwerkingen(w.bn.project)}
	doc, gezien = _doc(bouwnummer), set()
	doc.set("keuzes", [])
	for k in keuzes:
		ruimte, onderdeel, afwerking = (k or {}).get("ruimte"), (k or {}).get("onderdeel"), (k or {}).get("afwerking") or None
		notitie = ((k or {}).get("notitie") or "").strip()[:140] or None
		if ruimte not in bestaat or onderdeel not in ONDERDELEN or (ruimte, onderdeel) in gezien or not (afwerking or notitie):
			continue
		if afwerking and soort.get(afwerking) != onderdeel:
			frappe.throw(_("Deze afwerking is niet te kiezen voor {0}.").format(_(onderdeel).lower()))
		gezien.add((ruimte, onderdeel))
		doc.append("keuzes", {"ruimte": ruimte, "onderdeel": onderdeel, "afwerking": afwerking, "notitie": notitie})
	_bewaar(doc)
	portaal.log("inrichting bewaard", w.bn.project, details=bouwnummer)
	return {"keuzes": len(doc.keuzes), "regellijst": regellijst(bouwnummer) if w.mag.regellijst else []}


# --- nog te regelen ---------------------------------------------------------------------------------------------

MAAT = {"Vloeroppervlak": ("oppervlakte", "m²"), "Wandoppervlak": ("wand", "m²"), "Omtrek": ("omtrek", "m"), "Aantal ramen": ("ramen", "stuk")}

# Een eerste lijst voor een bedrijf dat er nog geen heeft: (titel, categorie, per, soorten, hoeveelheid, toeslag,
# onderdeel, vervalt met, toelichting).
STANDAARD = (
	("Vloerbedekking", "Afwerking", "Ruimte", "Woonkamer, Keuken, Slaapkamer, Hal, Zolder", "Vloeroppervlak", 8, "Vloer", "", "De woning wordt opgeleverd met een kale dekvloer. De hoeveelheid is de vloer van de ruimte met snijverlies."),
	("Plinten", "Afwerking", "Ruimte", "Woonkamer, Keuken, Slaapkamer, Hal, Zolder", "Omtrek", 5, "", "", "De omtrek van de ruimte; trek de deuropeningen er zelf af."),
	("Wanden sauzen of behangen", "Afwerking", "Ruimte", "Woonkamer, Keuken, Slaapkamer, Hal, Zolder", "Wandoppervlak", 0, "Wand", "", "De wanden zijn behangklaar. De oppervlakte is zonder aftrek van ramen en deuren."),
	("Raambekleding", "Inrichting", "Ruimte", "Woonkamer, Keuken, Slaapkamer, Badkamer, Zolder", "Aantal ramen", 0, "Raambekleding", "", "Meet de ramen op na de oplevering: de maten op tekening zijn de maten van het kozijn."),
	("Keuken uitzoeken en laten plaatsen", "Inrichting", "Woning", "", "Geen", 0, "", "Keuken", "Zonder keuken van het bedrijf regelt u zelf een keuken. Deel de plattegrond met uw keukenleverancier voor de maten en de aansluitpunten."),
	("Verlichting", "Inrichting", "Woning", "", "Geen", 0, "", "", "Op de lichtpunten zitten bij de oplevering alleen fittingen."),
	("Energie, water en internet aanvragen", "Aansluitingen", "Woning", "", "Geen", 0, "", "", "Vraag ze aan op uw naam vanaf de dag van de oplevering."),
	("Opstalverzekering vanaf de oplevering", "Geld en papieren", "Woning", "", "Geen", 0, "", "", "Vanaf de sleuteloverdracht is de woning voor uw risico."),
	("Verhuizing plannen", "Overig", "Woning", "", "Geen", 0, "", "", ""),
	("Tuin aanleggen en erfafscheiding", "Buiten", "Ruimte", "Tuin", "Vloeroppervlak", 0, "", "Buiten", "De tuin wordt opgeleverd als vlakke grond."),
)


@frappe.whitelist(methods=["POST"])
def standaardlijst(project: str | None = None) -> int:
	"""Zet de standaardlijst met regelpunten neer (algemeen, of voor één project). Wat er al staat, blijft. De lijst is
	gegevens van het bedrijf, in het Nederlands; het bedrijf past haar aan."""
	kopers._vereis(kopers.BEGELEIDEN)
	nieuw = 0
	for n, (titel, categorie, per, soorten, hoeveelheid, toeslag, onderdeel, vervalt, toelichting) in enumerate(STANDAARD):
		if frappe.db.exists("Regelpunt", {"titel": titel, "project": project or ("is", "not set")}):
			continue
		frappe.get_doc(
			{"doctype": "Regelpunt", "titel": titel, "categorie": categorie, "per": per, "ruimtesoorten": soorten, "hoeveelheid": hoeveelheid, "toeslag": toeslag, "onderdeel": onderdeel, "vervalt_bij": vervalt, "toelichting": toelichting or None, "project": project, "volgorde": 10 * (n + 1)}
		).insert(ignore_permissions=True)
		nieuw += 1
	return nieuw


def _naar_boven(waarde: float, eenheid: str) -> float:
	return math.ceil(waarde - 1e-9) if eenheid == "stuk" else math.ceil(waarde * 10 - 1e-9) / 10


def regellijst(bouwnummer: str) -> list[dict]:
	"""Wat de koper van deze woning nog moet regelen, met de hoeveelheden uit de maten van zijn woning."""
	project = frappe.db.get_value("Bouwnummer", bouwnummer, "project")
	punten = frappe.get_all(
		"Regelpunt", filters={"actief": 1}, or_filters=[{"project": project}, {"project": ("is", "not set")}],
		fields=["name", "titel", "categorie", "per", "ruimtesoorten", "hoeveelheid", "toeslag", "onderdeel", "vervalt_bij", "toelichting", "volgorde"], order_by="volgorde, titel", limit=200,
	)
	alle = ruimtes(bouwnummer)
	betaald = {o.categorie for o in _gekozen(bouwnummer) if flt(o.prijs) > 0}
	keuzes = inrichting(bouwnummer)
	klaar = {(g.regelpunt, g.ruimte or ""): g for g in frappe.get_all("Woninginrichting Geregeld", filters={"parent": bouwnummer, "parenttype": "Woninginrichting"}, fields=["regelpunt", "ruimte", "klaar", "notitie"])}
	uit = []

	def regel(p, ruimte, waarde):
		veld, eenheid = MAAT.get(p.hoeveelheid, (None, None))
		rij = {"regelpunt": p.name, "ruimte": ruimte or "", "titel": p.titel, "categorie": p.categorie, "toelichting": p.toelichting, "hoeveelheid": None, "eenheid": None, "keuze": None, "indicatie": None}
		if veld:
			if not waarde:
				return
			rij["hoeveelheid"], rij["eenheid"] = _naar_boven(waarde * (1 + flt(p.toeslag) / 100), eenheid), eenheid
		if p.onderdeel and ruimte:
			keuze = (keuzes.get(ruimte) or {}).get(p.onderdeel)
			if keuze and (keuze.get("titel") or keuze.get("notitie")):
				rij["keuze"] = keuze.get("titel") or keuze.get("notitie")
				if rij["hoeveelheid"] and flt(keuze.get("richtprijs")) and keuze.get("eenheid") == eenheid:
					rij["indicatie"] = round(rij["hoeveelheid"] * flt(keuze["richtprijs"]), 2)
		g = klaar.get((p.name, ruimte or ""))
		rij["klaar"], rij["notitie"] = bool(g and g.klaar), g.notitie if g else None
		uit.append(rij)

	for p in punten:
		if p.vervalt_bij and p.vervalt_bij in betaald:
			continue
		veld = MAAT.get(p.hoeveelheid, (None,))[0]
		soorten = {s.strip() for s in (p.ruimtesoorten or "").split(",") if s.strip()}
		passend = [r for r in alle if (r.soort in soorten if soorten else r.binnen)]
		if p.per == "Ruimte":
			for r in passend:
				regel(p, r.ruimte, flt(r.get(veld)) if veld else 0)
		else:
			regel(p, None, sum(flt(r.get(veld)) for r in passend) if veld else 0)
	return uit


@frappe.whitelist(methods=["POST"])
def vink(bouwnummer: str, regelpunt: str, ruimte: str | None = None, klaar: int | str = 1, notitie: str | None = None) -> dict:
	"""De koper vinkt af wat hij heeft geregeld (of haalt het vinkje weer weg)."""
	_wie(bouwnummer, "regellijst")
	ruimte = ruimte or ""
	if not any(r["regelpunt"] == regelpunt and r["ruimte"] == ruimte for r in regellijst(bouwnummer)):
		frappe.throw(_("Dit punt staat niet op de lijst van deze woning."))
	doc = _doc(bouwnummer)
	rij = next((g for g in doc.geregeld if g.regelpunt == regelpunt and (g.ruimte or "") == ruimte), None) or doc.append("geregeld", {"regelpunt": regelpunt, "ruimte": ruimte or None})
	rij.klaar = 1 if cint(klaar) == 1 else 0
	if notitie is not None:
		rij.notitie = notitie.strip()[:140] or None
	_bewaar(doc)
	return {"klaar": bool(rij.klaar)}


# --- zelf kiezen ------------------------------------------------------------------------------------------------


def _optielijst(bouwnummer: str, zelf: bool) -> list[dict]:
	"""De optielijst voor het portaal: wat gekozen is, wat nog te kiezen is en wat de koper zelf mag."""
	zelf_te_kiezen = set(frappe.get_all("Kopersoptie", filters={"koper_kiest": 1}, pluck="name")) if zelf else set()
	uit, lijst = [], kopers.opties(bouwnummer)
	bezet = {o.keuzegroep for o in lijst if o.keuzegroep and o.status}
	for o in lijst:
		# Van een keuzegroep (de keukens) kan er maar één: is er een gekozen, dan zijn de andere niet te kiezen.
		o.te_kiezen = o.name in zelf_te_kiezen and not o.gesloten and not o.status and o.keuzegroep not in bezet
		o.weg_te_halen = o.name in zelf_te_kiezen and o.status in kopers.OPEN
		uit.append({k: o.get(k) for k in ("name", "code", "titel", "categorie", "prijs", "keuzegroep", "sluitingsdatum", "omschrijving", "status", "gesloten", "te_kiezen", "weg_te_halen")})
	return uit


@frappe.whitelist(methods=["POST"])
def portaal_kies(bouwnummer: str, optie: str, aan: int | str = 1) -> dict:
	"""De koper kiest zelf een optie uit de lijst van zijn woning, of haalt een optie die nog niet definitief is weer
	weg. Zijn keuze is zijn akkoord."""
	w = _wie(bouwnummer, "kiest")
	if w.soort != "klant":
		frappe.throw(_("Kies voor de koper in het scherm van de kopersbegeleiding."))
	if not frappe.db.get_value("Kopersoptie", optie, "koper_kiest"):
		frappe.throw(_("Deze optie kiest u samen met uw kopersbegeleider."))
	uit = kopers.kies(bouwnummer, optie, aan, beheert=False)
	portaal.log("optie gekozen" if uit.get("gekozen") else "optie weggehaald", w.bn.project, details=optie)
	if uit.get("gekozen") and uit.get("status") == "In goedkeuring":
		doc = frappe.get_doc("Wijziging", uit["wijziging"])
		rij = next((g for g in doc.goedkeuringen if g.status == "Open" and g.partij == "Koper"), None)
		if rij:
			uit["status"] = kopers._teken(doc, rij, True, frappe.utils.get_fullname(frappe.session.user), None)
	return uit


# --- delen met een leverancier ----------------------------------------------------------------------------------


def _hash(sleutel: str) -> str:
	return hashlib.sha256(sleutel.encode()).hexdigest()


@frappe.whitelist(methods=["POST"])
def deel(bouwnummer: str, met: str, soort: str = "Overig", dagen: int | str | None = None, toon_inrichting: int | str = 1, toon_opties: int | str = 1) -> dict:
	"""Een link voor een leverancier, met de plattegrond en de maten van de woning. De sleutel is alleen nu te zien."""
	w = _wie(bouwnummer, "deelt")
	if not (met or "").strip():
		frappe.throw(_("Zeg met wie u de woning deelt."))
	if frappe.db.count("Woningdeling", {"bouwnummer": bouwnummer, "ingetrokken": 0, "geldig_tot": (">=", today())}) >= MAX_DELINGEN:
		frappe.throw(_("Er staan al veel links open; trek er eerst een in."))
	sleutel = secrets.token_urlsafe(32)
	doc = frappe.get_doc(
		{
			"doctype": "Woningdeling", "bouwnummer": bouwnummer, "met": met.strip()[:140], "soort": soort, "geldig_tot": add_days(today(), min(max(cint(dagen) or GELDIG_DAGEN, 1), 365)),
			"toon_inrichting": 1 if cint(toon_inrichting) else 0, "toon_opties": 1 if cint(toon_opties) else 0, "sleutel_hash": _hash(sleutel), "gemaakt_door": frappe.utils.get_fullname(frappe.session.user),
		}
	).insert(ignore_permissions=True)
	portaal.log("woning gedeeld", w.bn.project, details=f"{bouwnummer}: {doc.met}")
	return {"naam": doc.name, "url": get_url(f"/woning/d/{sleutel}"), "geldig_tot": str(doc.geldig_tot)}


@frappe.whitelist(methods=["POST"])
def trek_deling_in(naam: str) -> dict:
	bouwnummer = frappe.db.get_value("Woningdeling", naam, "bouwnummer")
	if not bouwnummer:
		frappe.throw(_("Deze pagina bestaat niet of de link is verlopen."), frappe.PermissionError)
	_wie(bouwnummer)
	frappe.db.set_value("Woningdeling", naam, "ingetrokken", 1)
	return {"ingetrokken": True}


def delingen(bouwnummer: str) -> list[dict]:
	rijen = frappe.get_all("Woningdeling", filters={"bouwnummer": bouwnummer}, fields=["name", "met", "soort", "geldig_tot", "ingetrokken", "bezoeken", "laatst_bezocht"], order_by="creation desc", limit=50)
	for r in rijen:
		r.geldig = not r.ingetrokken and getdate(r.geldig_tot) >= getdate(today())
	return rijen


def gedeeld(sleutel: str | None) -> frappe._dict | None:
	"""Wat een leverancier via de link ziet: de woning zonder de koper en zonder prijzen. `None` als de link niet (meer)
	geldt."""
	if not sleutel or len(sleutel) < 20:
		return None
	d = frappe.db.get_value("Woningdeling", {"sleutel_hash": _hash(sleutel)}, ["name", "bouwnummer", "met", "soort", "geldig_tot", "ingetrokken", "toon_inrichting", "toon_opties"], as_dict=True)
	if not d or d.ingetrokken or getdate(d.geldig_tot) < getdate(today()):
		return None
	bn = frappe.db.get_value("Bouwnummer", d.bouwnummer, ["nummer", "project", "woningtype"], as_dict=True)
	from openaec_bouw import intranet

	bedrijf = frappe.db.get_value("Project", bn.project, "company")
	stijl = intranet.huisstijl(bedrijf) if bedrijf else None
	return frappe._dict(
		deling=d,
		nummer=bn.nummer,
		project=frappe.db.get_value("Project", bn.project, "project_name"),
		type=frappe.db.get_value("Woningtype", bn.woningtype, "typenaam"),
		bedrijf=frappe._dict(naam=stijl.naam, logo=stijl.logo, kleur=stijl.kleur) if stijl else None,
		ruimtes=ruimtes(d.bouwnummer),
		inrichting=inrichting(d.bouwnummer) if d.toon_inrichting else {},
		opties=[{"titel": o.titel, "omschrijving": o.omschrijving, "definitief": o.status == "Goedgekeurd"} for o in _gekozen(d.bouwnummer)] if d.toon_opties else [],
	)


def bekeken(deling: str) -> None:
	"""Een paginaverzoek is een GET: zelf vastleggen."""
	frappe.db.sql("update `tabWoningdeling` set bezoeken = ifnull(bezoeken, 0) + 1, laatst_bezocht = %s where name = %s", (now_datetime(), deling))
	frappe.db.commit()


# --- het scherm in het portaal ----------------------------------------------------------------------------------


def scherm(bouwnummer: str) -> frappe._dict:
	"""Alles voor de pagina van de woning in het portaal."""
	from openaec_bouw import nazorg

	w = _wie(bouwnummer)
	bn = frappe.db.get_value("Bouwnummer", bouwnummer, ["name", "nummer", "project", "woningtype", "adres", "koopsom", "opties_bedrag", "wensen_bedrag", "totaal", "in_behandeling"], as_dict=True)
	return frappe._dict(
		woning=bn,
		type=frappe.db.get_value("Woningtype", bn.woningtype, ["typenaam", "omschrijving"], as_dict=True),
		mag=w.mag,
		soort=w.soort,
		opties=_optielijst(bouwnummer, w.mag.kiest and w.soort == "klant"),
		ruimtes=ruimtes(bouwnummer),
		afwerkingen=afwerkingen(bn.project) if w.mag.richt_in else [],
		inrichting=inrichting(bouwnummer),
		regellijst=regellijst(bouwnummer) if w.mag.regellijst else [],
		delingen=delingen(bouwnummer) if w.mag.deelt else [],
		# Na de oplevering: de termijnen en de meldingen van de koper (`nazorg.py`).
		nazorg=nazorg.voor_portaal(bouwnummer),
	)


@frappe.whitelist()
def stand(bouwnummer: str) -> dict:
	"""De ruimtes, de optielijst en de regellijst opnieuw, na een keuze."""
	s = scherm(bouwnummer)
	return {"opties": s.opties, "ruimtes": s.ruimtes, "regellijst": s.regellijst, "woning": s.woning, "inrichting": s.inrichting}


# --- het model op de Git-server ---------------------------------------------------------------------------------


def samenstelling(bouwnummer: str) -> dict:
	"""Het model van dit bouwnummer als IFCX: het moedermodel van het type, de lagen van de definitieve opties en de
	inrichting van de koper. De lagen zijn paden in dezelfde repository."""
	bn = frappe.db.get_value("Bouwnummer", bouwnummer, ["nummer", "project", "woningtype", "adres"], as_dict=True)
	type_ = frappe.db.get_value("Woningtype", bn.woningtype, ["typenaam", "model_repo", "model_pad", "model_tak"], as_dict=True)
	definitief = sorted((o for o in _gekozen(bouwnummer) if o.status == "Goedgekeurd"), key=lambda o: o.code or o.titel)
	wortel = f"bouwnummer-{bn.nummer}"
	data = [
		{
			"path": wortel,
			"attributes": {
				"oxyz::woning": {"bouwnummer": bn.nummer, "woningtype": type_.typenaam, "adres": bn.adres, "opties": [{"code": o.code, "titel": o.titel, "laag": o.model_pad} for o in definitief]},
			},
		}
	]
	for ruimte, onderdelen in sorted(inrichting(bouwnummer).items()):
		data.append({"path": f"{wortel}/{ruimte}", "attributes": {LAAG: {o.lower(): {"afwerking": k.get("titel"), "kleur": k.get("kleur"), "notitie": k.get("notitie")} for o, k in sorted(onderdelen.items())}}})
	return {
		"header": {"id": f"oxyz:woning:{bouwnummer}", "ifcxVersion": "ifcx_alpha", "dataVersion": "1.0.0", "author": "OpenAEC Bouw", "timestamp": now_datetime().strftime("%Y-%m-%dT%H:%M:%SZ")},
		"imports": [{"uri": pad} for pad in [type_.model_pad, *[o.model_pad for o in definitief]] if pad],
		"schemas": {},
		"data": data,
	}


def _git() -> dict | None:
	"""De koppeling met de Git-server van de omgeving (de SuperCloud zet haar in de site_config)."""
	k = frappe.conf.get("openaec_dienst_git") or {}
	return k if k.get("intern") and k.get("sleutel") else None


def _api(k: dict, pad: str, methode: str = "get", **kwargs):
	import requests

	kop = {"Authorization": f"token {k['sleutel']}", "Accept": "application/json"}
	return getattr(requests, methode)(f"{k['intern'].rstrip('/')}/api/v1/{pad}", headers=kop, timeout=TIMEOUT, **kwargs)


def _inhoud(file_url: str) -> bytes:
	inhoud = frappe.get_doc("File", {"file_url": file_url}).get_content()
	return inhoud if isinstance(inhoud, bytes) else inhoud.encode()


def _zet_bestand(k: dict, repo: str, pad: str, inhoud: bytes, tak: str, bericht: str) -> str:
	"""Eén bestand in de repository: nieuw, of een nieuwe versie als het anders is. Geeft `nieuw`, `bijgewerkt` of
	`gelijk`."""
	adres = f"repos/{repo}/contents/{pad}"
	oud = _api(k, adres, params={"ref": tak})
	lichaam = {"content": base64.b64encode(inhoud).decode(), "branch": tak, "message": bericht}
	if oud.status_code == 200:
		if base64.b64decode(oud.json().get("content") or "") == inhoud:
			return "gelijk"
		lichaam["sha"] = oud.json().get("sha")
	elif oud.status_code != 404:
		raise RuntimeError(f"HTTP {oud.status_code} bij het lezen van {pad}")
	antwoord = _api(k, adres, "put" if oud.status_code == 200 else "post", json=lichaam)
	if antwoord.status_code not in (200, 201):
		raise RuntimeError(f"HTTP {antwoord.status_code} bij het schrijven van {pad}")
	return "bijgewerkt" if oud.status_code == 200 else "nieuw"


@frappe.whitelist(methods=["POST"])
def zorg_voor_repo(woningtype: str) -> dict:
	"""De repository van het woningtype op de Git-server, met het moedermodel en de lagen van de opties op hun pad:
	wat ontbreekt wordt aangemaakt (de organisatie, de repository, de bestanden), wat anders is bijgewerkt. Zo kan het
	model van elk bouwnummer er daarna naar verwijzen."""
	kopers._vereis(kopers.BEHEREN)
	type_ = frappe.db.get_value("Woningtype", woningtype, ["name", "model", "model_repo", "model_pad", "model_tak"], as_dict=True)
	k = _git()
	if not type_ or not type_.model_repo:
		return {"overgeslagen": "het woningtype heeft geen repository"}
	if not k:
		return {"overgeslagen": "deze omgeving heeft geen Git-server"}
	eigenaar, naam = type_.model_repo.split("/", 1)
	tak = type_.model_tak or "main"
	aangemaakt = False
	r = _api(k, f"repos/{type_.model_repo}")
	if r.status_code == 404:
		# Eerst de organisatie (bestaat zij al of is de eigenaar een gebruiker, dan geeft dat 422), dan de repository.
		if _api(k, f"orgs/{eigenaar}").status_code == 404 and _api(k, f"users/{eigenaar}").status_code == 404:
			o = _api(k, "orgs", "post", json={"username": eigenaar, "visibility": "private"})
			if o.status_code not in (201, 422):
				raise RuntimeError(f"HTTP {o.status_code} bij het maken van de organisatie {eigenaar}")
		r = _api(k, f"orgs/{eigenaar}/repos", "post", json={"name": naam, "private": True, "auto_init": True, "default_branch": tak, "description": _("Modellen van woningtype {0}").format(woningtype)})
		if r.status_code not in (200, 201):
			raise RuntimeError(f"HTTP {r.status_code} bij het maken van de repository {type_.model_repo}")
		aangemaakt = True
	elif r.status_code != 200:
		raise RuntimeError(f"HTTP {r.status_code} bij het lezen van de repository {type_.model_repo}")
	bestanden = {}
	if type_.model and type_.model_pad:
		bestanden[type_.model_pad] = type_.model
	for o in frappe.get_all("Kopersoptie", filters={"woningtype": woningtype, "model_pad": ("is", "set"), "model_laag": ("is", "set")}, fields=["model_pad", "model_laag"]):
		bestanden[o.model_pad] = o.model_laag
	uit = {pad: _zet_bestand(k, type_.model_repo, pad, _inhoud(url), tak, _("{0} bijgewerkt").format(pad)) for pad, url in sorted(bestanden.items())}
	return {"repo": type_.model_repo, "aangemaakt": aangemaakt, "bestanden": uit}


def naar_git(bouwnummer: str) -> dict:
	"""Schrijf het model van dit bouwnummer als `.ifcx` in de repository van het woningtype. Geeft `{versie}` of
	`{overgeslagen: reden}`; een fout van de Git-server komt als melding op het bouwnummer te staan."""
	import requests

	bn = frappe.db.get_value("Bouwnummer", bouwnummer, ["nummer", "woningtype"], as_dict=True)
	type_ = frappe.db.get_value("Woningtype", bn.woningtype, ["model_repo", "model_tak"], as_dict=True)
	k = _git()
	if not type_.model_repo:
		return {"overgeslagen": "het woningtype heeft geen repository"}
	if not k:
		return {"overgeslagen": "deze omgeving heeft geen Git-server"}
	model = samenstelling(bouwnummer)
	pad = f"bouwnummers/{frappe.scrub(str(bn.nummer)).replace('_', '-')}.ifcx"
	url = f"{k['intern'].rstrip('/')}/api/v1/repos/{type_.model_repo}/contents/{pad}"
	kop = {"Authorization": f"token {k['sleutel']}", "Accept": "application/json"}
	tak = type_.model_tak or "main"
	try:
		oud = requests.get(url, headers=kop, params={"ref": tak}, timeout=TIMEOUT)
		if oud.status_code == 200:
			# Alleen de tijd in de kop verschilt: dan is er niets veranderd en komt er geen nieuwe commit.
			was = json.loads(base64.b64decode(oud.json().get("content") or "") or b"{}")
			if {**was, "header": None} == {**model, "header": None}:
				return {"versie": frappe.db.get_value("Bouwnummer", bouwnummer, "model_versie"), "ongewijzigd": True}
		elif oud.status_code != 404:
			raise RuntimeError(f"HTTP {oud.status_code} bij het lezen")
		lichaam = {"content": base64.b64encode((json.dumps(model, indent=1, ensure_ascii=False) + "\n").encode()).decode(), "branch": tak, "message": f"Bouwnummer {bn.nummer}: model bijgewerkt"}
		if oud.status_code == 200:
			lichaam["sha"] = oud.json().get("sha")
		antwoord = (requests.put if oud.status_code == 200 else requests.post)(url, headers=kop, json=lichaam, timeout=TIMEOUT)
		if antwoord.status_code not in (200, 201):
			raise RuntimeError(f"HTTP {antwoord.status_code} bij het schrijven")
		versie = ((antwoord.json() or {}).get("commit") or {}).get("sha")
	except Exception as fout:
		frappe.db.set_value("Bouwnummer", bouwnummer, "model_melding", _("Het model is niet naar de Git-server geschreven: {0}").format(str(fout)[:200]), update_modified=False)
		return {"fout": str(fout)[:200]}
	frappe.db.set_value("Bouwnummer", bouwnummer, {"model_versie": versie, "model_bijgewerkt": now_datetime(), "model_melding": None}, update_modified=False)
	return {"versie": versie, "pad": pad}


def model_is_veranderd(bouwnummer: str) -> None:
	"""Een wijziging is definitief geworden: werk het model op de Git-server bij, buiten het verzoek om."""
	if _git() and frappe.db.get_value("Woningtype", frappe.db.get_value("Bouwnummer", bouwnummer, "woningtype"), "model_repo"):
		frappe.enqueue("openaec_bouw.woning.naar_git", bouwnummer=bouwnummer, queue="short", enqueue_after_commit=True)


@frappe.whitelist(methods=["POST"])
def werk_model_bij(bouwnummer: str) -> dict:
	"""De knop op het bouwnummer: schrijf het model nu naar de Git-server."""
	kopers._vereis(kopers.BEGELEIDEN)
	return naar_git(bouwnummer)


# --- het contract -----------------------------------------------------------------------------------------------


@frappe.whitelist(methods=["POST"])
def maak_contract(bouwnummer: str) -> str:
	"""Het contract met de koper (het Contract van ERPNext, als concept): de koopsom, de definitieve opties en wensen en
	het totaal. Wat daarna definitief wordt, is meerwerk bij dit contract. Er komt één contract per bouwnummer."""
	kopers._vereis(kopers.BEGELEIDEN)
	bn = frappe.get_doc("Bouwnummer", bouwnummer)
	if not bn.koper:
		frappe.throw(_("Dit bouwnummer heeft nog geen koper."))
	if bn.contract and frappe.db.exists("Contract", bn.contract):
		return bn.contract
	geld = lambda bedrag: frappe.format(bedrag, {"fieldtype": "Currency"})  # noqa: E731
	e = frappe.utils.escape_html
	regels = [(_("Koopsom woning type {0}").format(frappe.db.get_value("Woningtype", bn.woningtype, "typenaam")), bn.koopsom)]
	regels += [(w.titel, w.prijs) for w in frappe.get_all("Wijziging", filters={"bouwnummer": bouwnummer, "status": "Goedgekeurd"}, fields=["titel", "prijs"], order_by="creation")]
	tekst = "<p>{0}</p><table>{1}<tr><td><strong>{2}</strong></td><td style='text-align: right'><strong>{3}</strong></td></tr></table><p>{4}</p>".format(
		_("Bouwnummer {0} in project {1}{2}.").format(e(bn.nummer), e(frappe.db.get_value("Project", bn.project, "project_name") or bn.project), f", {e(bn.adres)}" if bn.adres else ""),
		"".join(f"<tr><td>{e(titel)}</td><td style='text-align: right'>{geld(bedrag)}</td></tr>" for titel, bedrag in regels),
		_("Totaal"), geld(sum(flt(b) for _t, b in regels)),
		_("Opties en wensen die na dit contract definitief worden, zijn meerwerk en komen bij dit bedrag."),
	)
	contract = frappe.get_doc({"doctype": "Contract", "party_type": "Customer", "party_name": bn.koper, "start_date": today(), "contract_terms": tekst, "document_type": "Project", "document_name": bn.project}).insert(ignore_permissions=True)
	bn.db_set("contract", contract.name)
	return contract.name
