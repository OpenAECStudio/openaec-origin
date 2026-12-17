"""Kopersbegeleiding en wijzigingen met goedkeuring: van optielijst en eigen wens tot definitief in het model.

Een woningbouwproject heeft **woningtypen** (elk met een moedermodel en een optielijst) en **bouwnummers** (elk een
woning van één type, met een koper). De kopersbegeleider kiest met de koper uit de **kopersopties** van het type, en
legt daarnaast eigen wensen vast: hij wijst in het model een onderdeel aan (een wandcontactdoos) en zegt waarheen.

Alles wat van het moedermodel afwijkt, is een **Wijziging**. Een wijziging is eerst een voorstel en wordt pas
definitief als aan de voorwaarden is voldaan; dat is voor een optie van een koper niet anders dan voor het model van
een leverancier:

    Concept → (Wacht op prijs →) In goedkeuring → Goedgekeurd      of: Afgewezen, Vervallen

- Een **Goedkeuringsregel** zegt per soort wijziging (en eventueel per project) of er eerst een prijs moet komen en
  welke partijen akkoord moeten geven. Zonder regel is een ingediende wijziging meteen definitief.
- **Prijs**: een optie uit de lijst heeft haar prijs al; een eigen wens krijgt er een van de calculator (`zet_prijs`).
  Verandert de prijs tijdens de goedkeuring, dan begint het akkoord opnieuw.
- **Akkoord** (`keur`): elke partij tekent haar eigen regel. Wie de verkoop of het project beheert, kan namens een
  partij zonder naam tekenen; de koper tekent in het klantenportaal (`portaal_akkoord`).
- **Definitief**: zijn alle verplichte partijen akkoord, dan telt de wijziging mee in de koopsom van het bouwnummer
  en hoort zij bij het model. Het model van een bouwnummer is het moedermodel van zijn type met de goedgekeurde
  wijzigingen erop; wat nog niet is goedgekeurd, is in het scherm te zien als voorstel. Het IFC-bestand zelf blijft
  ongewijzigd: de wijzigingen liggen er als lagen overheen.
- Een goedgekeurde **modelwijziging** met een doel wordt het model van dat gebouw in Vastgoed.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, now_datetime, today

ROL = "Kopersbegeleider"
BEGELEIDEN = {ROL, "Sales User", "Sales Manager", "Projects Manager", "System Manager"}
BEHEREN = {"Sales Manager", "Projects Manager", "System Manager"}
OPEN = ("Concept", "Wacht op prijs", "In goedkeuring")
VAST = ("Goedgekeurd", "Afgewezen", "Vervallen")


def na_migratie() -> None:
	if not frappe.db.exists("Role", ROL):
		frappe.get_doc({"doctype": "Role", "role_name": ROL, "desk_access": 1}).insert(ignore_permissions=True)


def _vereis(rollen: set[str]) -> None:
	if frappe.session.user == "Guest" or not rollen & set(frappe.get_roles()):
		frappe.throw(_("Je mag dit niet in de kopersbegeleiding."), frappe.PermissionError)


def _beheert() -> bool:
	return bool(BEHEREN & set(frappe.get_roles()))


# --- het bouwnummer ---------------------------------------------------------------------------------------------


def _bedragen(bouwnummer: str, zonder: str | None = None) -> frappe._dict:
	rijen = frappe.get_all("Wijziging", filters={"bouwnummer": bouwnummer, "status": ("!=", "Vervallen"), "name": ("!=", zonder or "")}, fields=["soort", "status", "prijs"])
	vast = [r for r in rijen if r.status == "Goedgekeurd"]
	return frappe._dict(
		opties=sum(flt(r.prijs) for r in vast if r.soort == "Kopersoptie"),
		wensen=sum(flt(r.prijs) for r in vast if r.soort != "Kopersoptie"),
		in_behandeling=sum(flt(r.prijs) for r in rijen if r.status in OPEN),
		open=sum(1 for r in rijen if r.status in OPEN),
	)


def reken_bouwnummer(doc) -> None:
	type_ = frappe.db.get_value("Woningtype", doc.woningtype, ["project", "basisprijs"], as_dict=True)
	if type_.project != doc.project:
		frappe.throw(_("Woningtype {0} is van een ander project.").format(doc.woningtype))
	if frappe.db.exists("Bouwnummer", {"project": doc.project, "nummer": doc.nummer, "name": ("!=", doc.name or "")}):
		frappe.throw(_("Bouwnummer {0} bestaat al in dit project.").format(doc.nummer))
	if not flt(doc.koopsom):
		doc.koopsom = flt(type_.basisprijs)
	if doc.koper and doc.status in ("Te koop", "In optie"):
		doc.status = "Verkocht"
	b = _bedragen(doc.name) if not doc.is_new() else frappe._dict(opties=0, wensen=0, in_behandeling=0, open=0)
	doc.opties_bedrag, doc.wensen_bedrag, doc.in_behandeling, doc.open_wijzigingen = b.opties, b.wensen, b.in_behandeling, b.open
	doc.totaal = flt(doc.koopsom) + b.opties + b.wensen


def werk_bouwnummer_bij(bouwnummer: str | None, zonder: str | None = None) -> None:
	if not bouwnummer or not frappe.db.exists("Bouwnummer", bouwnummer):
		return
	b = _bedragen(bouwnummer, zonder)
	koopsom = flt(frappe.db.get_value("Bouwnummer", bouwnummer, "koopsom"))
	frappe.db.set_value(
		"Bouwnummer", bouwnummer, {"opties_bedrag": b.opties, "wensen_bedrag": b.wensen, "in_behandeling": b.in_behandeling, "open_wijzigingen": b.open, "totaal": koopsom + b.opties + b.wensen}, update_modified=False
	)


# --- de wijziging -----------------------------------------------------------------------------------------------


def regel_voor(soort: str, project: str | None) -> str | None:
	"""De goedkeuringsregel die geldt: die van het project, anders de algemene."""
	for filters in ({"project": project}, {"project": ("is", "not set")}) if project else ({"project": ("is", "not set")},):
		naam = frappe.db.get_value("Goedkeuringsregel", {"soort": soort, "actief": 1, **filters}, "name", order_by="creation desc")
		if naam:
			return naam
	return None


def reken_wijziging(doc) -> None:
	if doc.bouwnummer:
		bn = frappe.db.get_value("Bouwnummer", doc.bouwnummer, ["project", "woningtype"], as_dict=True)
		doc.project = bn.project
		if doc.soort == "Kopersoptie":
			optie = frappe.db.get_value("Kopersoptie", doc.kopersoptie, ["woningtype", "titel", "prijs"], as_dict=True) if doc.kopersoptie else None
			if not optie or optie.woningtype != bn.woningtype:
				frappe.throw(_("Kies een optie uit de lijst van het woningtype van dit bouwnummer."))
			if doc.is_new():
				doc.titel, doc.prijs = doc.titel or optie.titel, optie.prijs
	elif doc.soort != "Modelwijziging":
		frappe.throw(_("Een optie of wens hoort bij een bouwnummer."))
	if doc.is_new():
		doc.status = "Concept"
		# De regel van dit moment bepaalt de voorwaarden; een latere regel verandert een lopende wijziging niet.
		doc.regel = regel_voor(doc.soort, doc.project)
		if doc.regel:
			regel = frappe.get_doc("Goedkeuringsregel", doc.regel)
			doc.prijs_nodig = regel.prijs_nodig
			if not doc.get("goedkeuringen"):
				for p in regel.partijen:
					doc.append("goedkeuringen", {"partij": p.partij, "wie": p.wie, "verplicht": p.verplicht, "status": "Open"})
		for g in doc.get("goedkeuringen") or []:
			g.status = "Open"
		# Een prijs die er bij het aanmaken al is (de optielijst, of de begeleider kent hem), is gegeven.
		if doc.soort == "Kopersoptie" or flt(doc.prijs):
			doc.geprijsd_op, doc.geprijsd_door = now_datetime(), frappe.session.user
		return
	if doc.flags.stap:
		return
	vorig = frappe.db.get_value("Wijziging", doc.name, "status")
	if vorig in VAST:
		frappe.throw(_("Deze wijziging ligt vast; maak een nieuwe als er iets anders moet."))
	if vorig != "Concept":
		# Onderweg verandert de inhoud niet: de prijs en het akkoord gaan over wat er stond.
		oud = frappe.get_doc("Wijziging", doc.name)
		for veld in ("titel", "omschrijving", "element_globalid", "dx", "dy", "dz", "kopersoptie", "bouwnummer", "model", "doel", "prijs"):
			if (doc.get(veld) or None) != (oud.get(veld) or None) and not (veld in ("dx", "dy", "dz", "prijs") and flt(doc.get(veld)) == flt(oud.get(veld))):
				frappe.throw(_("Deze wijziging is al ingediend; trek haar in om iets aan te passen."))
		if len(doc.get("goedkeuringen") or []) != len(oud.goedkeuringen):
			frappe.throw(_("Deze wijziging is al ingediend; trek haar in om iets aan te passen."))
	doc.status = vorig


def na_wijziging(doc) -> None:
	werk_bouwnummer_bij(doc.bouwnummer)


def wijziging_weg(doc) -> None:
	if doc.status == "Goedgekeurd":
		frappe.throw(_("Een goedgekeurde wijziging is niet te verwijderen."))
	werk_bouwnummer_bij(doc.bouwnummer, zonder=doc.name)


def _meld(gebruikers, tekst: str, naam: str) -> None:
	for gebruiker in set(gebruikers) - {frappe.session.user, None, ""}:
		frappe.get_doc({"doctype": "Notification Log", "for_user": gebruiker, "type": "Alert", "document_type": "Wijziging", "document_name": naam, "subject": tekst}).insert(ignore_permissions=True)


def _begeleider(doc) -> list[str]:
	return [frappe.db.get_value("Bouwnummer", doc.bouwnummer, "kopersbegeleider") if doc.bouwnummer else None, doc.owner]


def _definitief(doc) -> None:
	"""De wijziging is goedgekeurd: zij hoort bij het model."""
	if doc.soort == "Modelwijziging" and doc.doel and doc.model and frappe.db.has_column("Location", "xyz_model"):
		frappe.db.set_value("Location", doc.doel, "xyz_model", doc.model)
	if doc.linked_doctype and doc.linked_name and frappe.db.exists(doc.linked_doctype, doc.linked_name):
		frappe.get_doc(
			{"doctype": "Comment", "comment_type": "Info", "reference_doctype": doc.linked_doctype, "reference_name": doc.linked_name, "content": _("Wijziging goedgekeurd: {0}").format(frappe.utils.escape_html(doc.titel))}
		).insert(ignore_permissions=True)


def _sla_op(doc) -> None:
	doc.flags.stap = True
	doc.save(ignore_permissions=True)


def _verder(doc) -> str:
	"""Zet de wijziging op de stand die bij haar prijs en haar goedkeuringen hoort."""
	if doc.prijs_nodig and not doc.geprijsd_op:
		doc.status = "Wacht op prijs"
		_sla_op(doc)
		_meld([g.wie for g in doc.goedkeuringen if g.partij == "Calculator"], _("Wijziging wacht op een prijs: {0}").format(doc.titel), doc.name)
		return doc.status
	if any(g.status == "Afgewezen" for g in doc.goedkeuringen):
		doc.status = "Afgewezen"
	elif all(g.status == "Akkoord" for g in doc.goedkeuringen if g.verplicht):
		doc.status, doc.definitief_op = "Goedgekeurd", now_datetime()
	else:
		was = doc.status
		doc.status = "In goedkeuring"
		if was != doc.status:
			_meld([g.wie for g in doc.goedkeuringen if g.status == "Open"], _("Wijziging wacht op je akkoord: {0}").format(doc.titel), doc.name)
	_sla_op(doc)
	if doc.status == "Goedgekeurd":
		_definitief(doc)
		if doc.bouwnummer:
			from openaec_bouw import woning

			woning.model_is_veranderd(doc.bouwnummer)
		_meld(_begeleider(doc), _("Wijziging is definitief: {0}").format(doc.titel), doc.name)
	elif doc.status == "Afgewezen":
		_meld(_begeleider(doc), _("Wijziging is afgewezen: {0}").format(doc.titel), doc.name)
	return doc.status


@frappe.whitelist(methods=["POST"])
def dien_in(naam: str) -> str:
	"""Van concept naar voorstel: de wijziging gaat de prijs en de goedkeuring in."""
	_vereis(BEGELEIDEN)
	doc = frappe.get_doc("Wijziging", naam)
	if doc.status != "Concept":
		frappe.throw(_("Deze wijziging is al ingediend."))
	return _verder(doc)


@frappe.whitelist(methods=["POST"])
def zet_prijs(naam: str, prijs: float | str) -> str:
	"""Geef de wijziging een prijs. Tijdens de goedkeuring begint het akkoord daarna opnieuw."""
	doc = frappe.get_doc("Wijziging", naam)
	calculator = any(g.partij == "Calculator" and g.wie == frappe.session.user for g in doc.goedkeuringen)
	if not calculator:
		_vereis(BEHEREN)
	if doc.status in VAST:
		frappe.throw(_("Deze wijziging ligt vast; maak een nieuwe als er iets anders moet."))
	if doc.soort == "Kopersoptie":
		frappe.throw(_("De prijs van een optie staat in de optielijst."))
	anders = flt(prijs) != flt(doc.prijs)
	doc.prijs, doc.geprijsd_op, doc.geprijsd_door = flt(prijs), now_datetime(), frappe.session.user
	if doc.status == "In goedkeuring" and anders:
		for g in doc.goedkeuringen:
			g.status, g.door, g.op = "Open", None, None
	if doc.status == "Concept":
		_sla_op(doc)
		return doc.status
	return _verder(doc)


def _teken(doc, rij, akkoord: bool, door: str, opmerking: str | None) -> str:
	rij.status, rij.door, rij.op = ("Akkoord" if akkoord else "Afgewezen"), door, now_datetime()
	if opmerking:
		rij.opmerking = opmerking.strip()[:500]
	return _verder(doc)


@frappe.whitelist(methods=["POST"])
def keur(naam: str, akkoord: int | str = 1, partij: str | None = None, opmerking: str | None = None) -> str:
	"""Geef akkoord of wijs af. Wie bij een regel bij naam staat, tekent die; wie de verkoop of het project beheert,
	tekent met `partij` namens een partij zonder naam; de kopersbegeleider tekent namens de koper wat die op papier
	heeft getekend."""
	doc = frappe.get_doc("Wijziging", naam)
	if doc.status != "In goedkeuring":
		frappe.throw(_("Deze wijziging wacht niet op akkoord."))
	ja = cint(akkoord) == 1
	if not ja and not (opmerking or "").strip():
		frappe.throw(_("Zeg erbij waarom."))
	gebruiker, naam_gebruiker = frappe.session.user, frappe.utils.get_fullname(frappe.session.user)
	eigen = next((g for g in doc.goedkeuringen if g.status == "Open" and g.wie == gebruiker and (not partij or g.partij == partij)), None)
	if eigen:
		return _teken(doc, eigen, ja, naam_gebruiker, opmerking)
	rij = next((g for g in doc.goedkeuringen if g.status == "Open" and not g.wie and g.partij == partij), None) if partij else None
	if not rij:
		frappe.throw(_("Er staat geen open akkoord voor jou op deze wijziging."), frappe.PermissionError)
	_vereis(BEGELEIDEN if rij.partij in ("Koper", "Kopersbegeleider") else BEHEREN)
	return _teken(doc, rij, ja, naam_gebruiker if rij.partij == "Kopersbegeleider" else _("{0} (namens {1})").format(naam_gebruiker, _(rij.partij)), opmerking)


@frappe.whitelist(methods=["POST"])
def portaal_akkoord(wijziging: str, akkoord: int | str = 1, opmerking: str | None = None) -> str:
	"""De koper geeft in het klantenportaal akkoord op een wijziging van zijn eigen bouwnummer."""
	from openaec_bouw import portaal

	doc = frappe.get_doc("Wijziging", wijziging)
	t = portaal.toegang(doc.project)
	koper = frappe.db.get_value("Bouwnummer", doc.bouwnummer, "koper") if doc.bouwnummer else None
	if t.soort != "klant" or not koper or koper not in _klanten_van(doc.project):
		frappe.throw(_("Deze pagina bestaat niet of de link is verlopen."), frappe.PermissionError)
	rij = next((g for g in doc.goedkeuringen if g.status == "Open" and g.partij == "Koper"), None)
	if doc.status != "In goedkeuring" or not rij:
		frappe.throw(_("Deze wijziging wacht niet op akkoord."))
	ja = cint(akkoord) == 1
	if not ja and not (opmerking or "").strip():
		frappe.throw(_("Zeg erbij waarom."))
	portaal.log("akkoord" if ja else "afgewezen", doc.project, details=doc.name)
	return _teken(doc, rij, ja, frappe.utils.get_fullname(frappe.session.user), opmerking)


@frappe.whitelist(methods=["POST"])
def trek_in(naam: str) -> str:
	"""De wijziging vervalt. Wat al goedgekeurd is, kan alleen wie de verkoop beheert nog laten vervallen."""
	_vereis(BEGELEIDEN)
	return _vervalt(naam, _beheert())


def _vervalt(naam: str, ook_definitief: bool) -> str:
	doc = frappe.get_doc("Wijziging", naam)
	if doc.status in ("Afgewezen", "Vervallen") or (doc.status == "Goedgekeurd" and not ook_definitief):
		frappe.throw(_("Deze wijziging ligt vast; maak een nieuwe als er iets anders moet."))
	if doc.factuur:
		_factuur_terug(doc.factuur)
		doc.factuur = None
	doc.status = "Vervallen"
	_sla_op(doc)
	return doc.status


# --- meerwerk factureren ---------------------------------------------------------------------------------------


def _te_factureren(bouwnummer: str) -> list[frappe._dict]:
	return frappe.get_all(
		"Wijziging", filters={"bouwnummer": bouwnummer, "status": "Goedgekeurd", "prijs": ("!=", 0), "factuur": ("is", "not set")},
		fields=["name", "titel", "soort", "prijs"], order_by="definitief_op, creation",
	)


@frappe.whitelist(methods=["POST"])
def factureer_meerwerk(bouwnummer: str) -> str:
	"""Het goedgekeurde meerwerk van een bouwnummer dat nog niet gefactureerd is, op één conceptfactuur aan de koper:
	per wijziging een regel met haar prijs (een minderprijs wordt een negatieve regel). Wie factureert, kijkt de
	factuur na en boekt haar; tot dan blijft zij concept en kan het meerwerk nog vervallen."""
	_vereis(BEHEREN)
	frappe.has_permission("Sales Invoice", "create", throw=True)
	bn = frappe.db.get_value("Bouwnummer", bouwnummer, ["name", "nummer", "project", "bedrijf", "koper"], as_dict=True)
	if not bn:
		frappe.throw(_("Dit bouwnummer bestaat niet."))
	if not bn.koper:
		frappe.throw(_("Dit bouwnummer heeft nog geen koper."))
	rijen = _te_factureren(bouwnummer)
	if not rijen:
		frappe.throw(_("Er is geen goedgekeurd meerwerk dat nog gefactureerd moet worden."))
	bedrijf = bn.bedrijf or frappe.db.get_value("Project", bn.project, "company")
	opbrengst = frappe.get_cached_value("Company", bedrijf, "default_income_account")
	if not opbrengst:
		frappe.throw(_("Het bedrijf heeft geen standaard opbrengstrekening."))
	si = frappe.get_doc(
		{
			"doctype": "Sales Invoice", "company": bedrijf, "customer": bn.koper, "project": bn.project,
			"items": [
				{
					"item_name": (_("Kopersoptie") if r.soort == "Kopersoptie" else _("Meerwerk"))[:140],
					"description": _("Bouwnummer {0}: {1}").format(bn.nummer, r.titel),
					"qty": 1, "rate": flt(r.prijs), "income_account": opbrengst, "project": bn.project,
				}
				for r in rijen
			],
		}
	)
	si.run_method("set_missing_values")
	si.insert()
	for r in rijen:
		frappe.db.set_value("Wijziging", r.name, "factuur", si.name, update_modified=False)
	return si.name


def _factuur_terug(factuur: str) -> None:
	"""Een wijziging van een factuur halen: een conceptfactuur gaat weg (het overige meerwerk staat dan weer open om te
	factureren), een geboekte factuur moet eerst gecrediteerd worden."""
	docstatus = frappe.db.get_value("Sales Invoice", factuur, "docstatus")
	if docstatus is None:
		return
	if docstatus == 1:
		frappe.throw(_("Dit meerwerk staat op de geboekte factuur {0}. Crediteer die eerst.").format(factuur))
	if docstatus == 0:
		frappe.delete_doc("Sales Invoice", factuur, ignore_permissions=True)


def factuur_weg(doc, method=None) -> None:
	"""Een verwijderde of geannuleerde factuur: het meerwerk erop staat weer open om te factureren."""
	if frappe.db.table_exists("Wijziging"):
		frappe.db.set_value("Wijziging", {"factuur": doc.name}, "factuur", None, update_modified=False)


# --- opties en wensen -------------------------------------------------------------------------------------------


def _actief(bouwnummer: str, optie: str) -> frappe._dict | None:
	return frappe.db.get_value("Wijziging", {"bouwnummer": bouwnummer, "kopersoptie": optie, "status": ("in", (*OPEN, "Goedgekeurd"))}, ["name", "status"], as_dict=True)


def opties(bouwnummer: str) -> list[dict]:
	"""De optielijst van het woningtype, met per optie of zij gekozen is en of zij nog te kiezen is."""
	type_ = frappe.db.get_value("Bouwnummer", bouwnummer, "woningtype")
	uit = []
	for o in frappe.get_all("Kopersoptie", filters={"woningtype": type_, "actief": 1}, fields=["name", "code", "titel", "categorie", "prijs", "keuzegroep", "sluitingsdatum", "omschrijving", "afbeelding"], order_by="categorie, code, titel"):
		gekozen = _actief(bouwnummer, o.name)
		o.wijziging, o.status = (gekozen.name, gekozen.status) if gekozen else (None, None)
		o.gesloten = bool(o.sluitingsdatum and getdate(o.sluitingsdatum) < getdate(today()))
		uit.append(o)
	return uit


@frappe.whitelist(methods=["POST"])
def kies_optie(bouwnummer: str, optie: str, aan: int | str = 1) -> dict:
	"""Kies een optie voor de koper van dit bouwnummer, of haal haar weer weg."""
	_vereis(BEGELEIDEN)
	return kies(bouwnummer, optie, aan, beheert=_beheert())


def kies(bouwnummer: str, optie: str, aan: int | str = 1, beheert: bool = False) -> dict:
	"""De keuze zelf, zonder te kijken wie het doet: voor de kopersbegeleider (`kies_optie`) en voor de koper in het
	portaal (`woning.portaal_kies`)."""
	o = frappe.db.get_value("Kopersoptie", optie, ["titel", "keuzegroep", "sluitingsdatum", "actief", "woningtype"], as_dict=True)
	if not o or o.woningtype != frappe.db.get_value("Bouwnummer", bouwnummer, "woningtype"):
		frappe.throw(_("Kies een optie uit de lijst van het woningtype van dit bouwnummer."))
	gekozen = _actief(bouwnummer, optie)
	if cint(aan) != 1:
		if gekozen:
			_vervalt(gekozen.name, beheert)
		return {"optie": optie, "gekozen": False}
	if gekozen:
		return {"optie": optie, "gekozen": True, "wijziging": gekozen.name, "status": gekozen.status}
	if not o.actief:
		frappe.throw(_("Deze optie is niet meer te kiezen."))
	if o.sluitingsdatum and getdate(o.sluitingsdatum) < getdate(today()) and not beheert:
		frappe.throw(_("De sluitingsdatum van deze optie is voorbij ({0}).").format(frappe.utils.formatdate(o.sluitingsdatum)))
	if o.keuzegroep:
		for ander in frappe.get_all("Kopersoptie", filters={"woningtype": o.woningtype, "keuzegroep": o.keuzegroep, "name": ("!=", optie)}, fields=["name", "titel"]):
			if _actief(bouwnummer, ander.name):
				frappe.throw(_("{0} is al gekozen; van {1} kan er maar één.").format(ander.titel, o.keuzegroep))
	doc = frappe.get_doc({"doctype": "Wijziging", "soort": "Kopersoptie", "bouwnummer": bouwnummer, "kopersoptie": optie, "titel": o.titel})
	doc.insert(ignore_permissions=True)
	return {"optie": optie, "gekozen": True, "wijziging": doc.name, "status": _verder(doc)}


@frappe.whitelist(methods=["POST"])
def wens(
	bouwnummer: str, titel: str, omschrijving: str | None = None, element_globalid: str | None = None, element_naam: str | None = None,
	dx: float | str = 0, dy: float | str = 0, dz: float | str = 0, prijs: float | str | None = None, dien: int | str = 1,
) -> dict:
	"""Leg een eigen wens van de koper vast: wat er anders moet, en als het een onderdeel uit het model is, welk
	onderdeel en hoeveel het verschuift (in millimeters)."""
	_vereis(BEGELEIDEN)
	if not (titel or "").strip():
		frappe.throw(_("Zeg wat de koper anders wil."))
	doc = frappe.get_doc(
		{
			"doctype": "Wijziging", "soort": "Koperswens", "bouwnummer": bouwnummer, "titel": titel.strip()[:140], "omschrijving": omschrijving,
			"element_globalid": element_globalid, "element_naam": element_naam, "dx": flt(dx), "dy": flt(dy), "dz": flt(dz), "prijs": flt(prijs) if prijs not in (None, "") else 0,
		}
	)
	doc.insert(ignore_permissions=True)
	return {"wijziging": doc.name, "status": _verder(doc) if cint(dien) == 1 else doc.status}


# --- het scherm -------------------------------------------------------------------------------------------------


def _wijzigingen(bouwnummer: str) -> list[dict]:
	uit = []
	for w in frappe.get_all(
		"Wijziging", filters={"bouwnummer": bouwnummer, "status": ("!=", "Vervallen")},
		fields=["name", "titel", "soort", "status", "prijs", "prijs_nodig", "geprijsd_op", "omschrijving", "kopersoptie", "element_globalid", "element_naam", "dx", "dy", "dz", "definitief_op", "factuur"], order_by="creation",
	):
		w.goedkeuringen = frappe.get_all("Wijziging Goedkeuring", filters={"parent": w.name, "parenttype": "Wijziging"}, fields=["partij", "wie", "verplicht", "status", "door", "op", "opmerking"], order_by="idx")
		uit.append(w)
	return uit


@frappe.whitelist()
def scherm(bouwnummer: str) -> dict:
	"""Alles voor het scherm van de kopersbegeleider: het bouwnummer, de optielijst, de wijzigingen en het model."""
	_vereis(BEGELEIDEN)
	bn = frappe.get_doc("Bouwnummer", bouwnummer)
	type_ = frappe.db.get_value("Woningtype", bn.woningtype, ["name", "typenaam", "basisprijs", "model", "omschrijving"], as_dict=True)
	uit = {
		"bouwnummer": {k: bn.get(k) for k in ("name", "nummer", "project", "woningtype", "adres", "status", "koper", "koopsom", "opties_bedrag", "wensen_bedrag", "totaal", "in_behandeling", "open_wijzigingen")},
		"koper_naam": frappe.db.get_value("Customer", bn.koper, "customer_name") if bn.koper else None,
		"project_naam": frappe.db.get_value("Project", bn.project, "project_name"),
		"woningtype": type_,
		"opties": opties(bouwnummer),
		"wijzigingen": _wijzigingen(bouwnummer),
		"mag_beheren": _beheert(),
		"te_factureren": sum(flt(r.prijs) for r in _te_factureren(bouwnummer)),
		"gebruiker": frappe.session.user,
		"valuta": frappe.defaults.get_global_default("currency"),
		"vorm": None,
		"klassen": {},
	}
	from openaec_bouw import vastgoed

	uit["klassen"] = {k: _(n) for k, n in vastgoed.KLASSEN.items()}
	if type_.model:
		from openaec_bouw import vastgoed_scherm

		try:
			uit["vorm"] = vastgoed_scherm._vorm(type_.model)
		except Exception as fout:
			frappe.clear_messages()
			uit["fout"] = str(fout)[:200]
	return uit


@frappe.whitelist()
def wijk(project: str | None = None) -> dict:
	"""De bouwnummers van een project (of van alle projecten met bouwnummers), voor het overzicht."""
	_vereis(BEGELEIDEN)
	filters = {"project": project} if project else {}
	rijen = frappe.get_list(
		"Bouwnummer", filters=filters, fields=["name", "nummer", "project", "woningtype", "status", "koper", "koopsom", "totaal", "in_behandeling", "open_wijzigingen"], order_by="project, nummer", limit_page_length=500
	)
	types = dict(frappe.get_all("Woningtype", filters={"name": ("in", list({r.woningtype for r in rijen}) or [""])}, fields=["name", "typenaam"], as_list=True))
	kopers = dict(frappe.get_all("Customer", filters={"name": ("in", list({r.koper for r in rijen if r.koper}) or [""])}, fields=["name", "customer_name"], as_list=True))
	projecten = dict(frappe.get_all("Project", filters={"name": ("in", list({r.project for r in rijen}) or [""])}, fields=["name", "project_name"], as_list=True))
	for r in rijen:
		r.type, r.koper_naam, r.project_naam = types.get(r.woningtype), kopers.get(r.koper), projecten.get(r.project)
	return {"bouwnummers": rijen, "valuta": frappe.defaults.get_global_default("currency")}


# --- het klantenportaal -----------------------------------------------------------------------------------------


def _klanten_van(project: str) -> set[str]:
	"""De klanten waarvoor de ingelogde portaalgebruiker toegang heeft tot dit project."""
	from openaec_bouw import portaal

	return set(portaal.klanten_van(project))


def voor_portaal(t) -> list[dict]:
	"""De woning van de koper in het portaal: wat hij koos, wat het kost en waar hij nog akkoord op moet geven. Alleen
	voor wie is ingelogd als klant; via een verborgen link staan er geen prijzen."""
	if t.soort != "klant":
		return []
	uit = []
	for bn in frappe.get_all("Bouwnummer", filters={"project": t.project, "koper": ("in", list(_klanten_van(t.project)) or [""])}, fields=["name", "nummer", "woningtype", "adres", "koopsom", "opties_bedrag", "wensen_bedrag", "totaal", "in_behandeling"], order_by="nummer"):
		bn.type = frappe.db.get_value("Woningtype", bn.woningtype, "typenaam")
		bn.wijzigingen = []
		for w in _wijzigingen(bn.name):
			if w.status == "Concept":
				continue
			w.wacht_op_koper = w.status == "In goedkeuring" and any(g.partij == "Koper" and g.status == "Open" for g in w.goedkeuringen)
			bn.wijzigingen.append({k: w.get(k) for k in ("name", "titel", "soort", "status", "prijs", "omschrijving", "wacht_op_koper", "geprijsd_op")})
		uit.append(bn)
	return uit
