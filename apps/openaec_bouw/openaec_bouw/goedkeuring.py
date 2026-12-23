"""Goedkeuringsstromen: per bedrijf en per soort document instellen wie er achter elkaar tekent.

Een **Goedkeuringsstroom** (doctype) geldt voor één bedrijf en één soort document, desgewenst alleen tussen twee
bedragen, voor één afdeling of voor één project. Zij heeft **stappen** in volgorde; per stap wie tekent (een vaste
gebruiker, iedereen met een rol, de projectleider van het project, de budgethouder van het bedrijf, het afdelingshoofd
of de leidinggevende van de aanvrager) en vanaf welk bedrag de stap geldt. Een klein bedrag slaat de latere stappen
over. Gelden er meer stromen, dan wint de meest bepaalde: eerst die van het project, dan die van de afdeling, dan die
met de hoogste ondergrens.

De soorten documenten staan in `SOORTEN`; een soort erbij is één regel daar. De module hangt met `*` aan elk document
(`hooks.py`) en doet alleen iets bij een soort uit de lijst.

- **Blokkade** (`voor_indienen`): een document waarvoor een stroom geldt, kan niet ingediend worden voordat elke stap
  akkoord is. Wie zelf alle stappen die nog open staan mag tekenen en het document indient, tekent ze daarmee.
- **Vragen en geven** (`vraag`, `keur`): akkoord vragen zet de eerste stap bij wie tekent in Nog te doen, met een
  melding, en deelt het document met hem om te lezen. Na een akkoord krijgt de volgende stap bericht. Afwijzen vraagt
  een reden en stopt de stroom; wie het document aanpast, vraagt opnieuw. Verandert het bedrag terwijl de stroom
  loopt of klaar is, dan begint hij opnieuw.
- **Vier ogen** (per stroom): wie het document maakte of om akkoord vroeg (en bij een declaratie de medewerker zelf),
  tekent niet.
- **Vervanger** (doctype Vervanging): wie afwezig is, wijst voor een periode een vervanger aan. Die ziet het in Nog te
  doen en mag tekenen; in het spoor staat voor wie hij tekende.
- **Spoor** (doctype Goedkeuringsbesluit): elke vraag, elk akkoord, elke afwijzing, elke herinnering en elke keer dat
  een akkoord vervalt, is een eigen record dat alleen deze module schrijft. Niemand heeft het recht het te maken of
  te wijzigen, ook niet via de API. De stand op het document zelf (`xyz_akkoord_…`) wordt bij elk opslaan teruggezet
  naar wat er stond.
- **Herinnering** (`dagelijks`): staat een stap langer dan het aantal dagen van de stroom, dan krijgt wie tekent
  opnieuw bericht.

Heeft een bedrijf voor een soort **geen actieve stroom**, dan geldt voor de inkooporder en de inkoopfactuur wat er
was: de grenzen in de Bedrijfsinstellingen (`inkoopgoedkeuring.py`, één goedkeurder). Zodra er een stroom is, gaat
die voor.

Het is geen Workflow van Frappe: die neemt het indienen en de status van het document over, is één per doctype voor
de hele omgeving en kent alleen rollen, geen projectleider, bedragstrap per stap of vervanger.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, fmt_money, get_datetime, getdate, now_datetime, today

from openaec_bouw import inkoopgoedkeuring as inkoop
from openaec_bouw.inkoopgoedkeuring import AF, GOED, NIET_NODIG, NODIG, WACHT

# Een soort document: de velden waar het bedrag (zonder btw, in de valuta van het bedrijf; `tabel.veld` telt de regels
# op), het project, het bedrijf, de partij en de datum in staan, na welk veld de goedkeuring op het formulier komt, en
# waar het zinvol is de afdeling en de medewerker om wie het gaat. Een soort erbij is één regel hier.
SOORTEN = {
	"Purchase Order": {"bedrag": ("base_net_total", "net_total"), "project": "project", "bedrijf": "company", "partij": "supplier_name", "datum": "transaction_date", "na": "base_rounded_total"},
	"Purchase Invoice": {"bedrag": ("base_net_total", "net_total"), "project": "project", "bedrijf": "company", "partij": "supplier_name", "datum": "posting_date", "na": "xyz_inhouding_vrijgegeven_op"},
	"Material Request": {"bedrag": ("items.amount",), "project": None, "bedrijf": "company", "partij": "title", "datum": "transaction_date", "na": "items"},
	"Quotation": {"bedrag": ("base_net_total", "net_total"), "project": None, "bedrijf": "company", "partij": "customer_name", "datum": "transaction_date", "na": "in_words"},
	"Expense Claim": {"bedrag": ("base_total_claimed_amount", "total_claimed_amount"), "project": "project", "bedrijf": "company", "partij": "employee_name", "datum": "posting_date", "na": "total_amount_reimbursed",
		"afdeling": "department", "medewerker": "employee"},
}

VAST, ROL, PROJECTLEIDER, BUDGETHOUDER, AFDELINGSHOOFD, LEIDINGGEVENDE = "Vaste gebruiker", "Rol", "Projectleider van het project", "Budgethouder", "Afdelingshoofd", "Leidinggevende van de aanvrager"
GEVRAAGD, GOEDGEKEURD, AFGEWEZEN, VERVALLEN, HERINNERD = "Gevraagd", "Goedgekeurd", "Afgewezen", "Vervallen", "Herinnerd"
EXTRA = ("xyz_akkoord_wacht_op", "xyz_akkoord_stroom", "xyz_akkoord_stap", "xyz_akkoord_gevraagd_door")
ALLE = inkoop.AKKOORD + EXTRA


def _extra() -> list[dict]:
	return [
		{"fieldname": "xyz_akkoord_wacht_op", "fieldtype": "Data", "label": "Stap", "insert_after": "xyz_akkoord_van", "read_only": 1, "no_copy": 1, "description": "De stap van de goedkeuringsstroom die aan de beurt is."},
		{"fieldname": "xyz_akkoord_gevraagd_door", "fieldtype": "Link", "label": "Akkoord gevraagd door", "insert_after": "xyz_akkoord_bedrag", "options": "User", "read_only": 1, "no_copy": 1, "ignore_user_permissions": 1},
		{"fieldname": "xyz_akkoord_stroom", "fieldtype": "Link", "label": "Goedkeuringsstroom", "insert_after": "xyz_akkoord_gevraagd_door", "options": "Goedkeuringsstroom", "read_only": 1, "no_copy": 1, "ignore_user_permissions": 1},
		{"fieldname": "xyz_akkoord_stap", "fieldtype": "Int", "label": "Stap van de stroom", "insert_after": "xyz_akkoord_stroom", "read_only": 1, "no_copy": 1, "hidden": 1},
		{"fieldname": "xyz_sectie_akkoord_spoor", "fieldtype": "Section Break", "insert_after": "xyz_akkoord_stap", "depends_on": "xyz_akkoord_status", "hide_border": 1},
		{"fieldname": "xyz_akkoord_spoor", "fieldtype": "HTML", "label": "Spoor van de goedkeuring", "insert_after": "xyz_sectie_akkoord_spoor"},
	]


# De inkooporder en de inkoopfactuur hebben de velden van de stand al (`inkoopgoedkeuring.VELDEN`); hier komt erbij wat
# de stroom nodig heeft. De andere soorten krijgen beide.
VELDEN = {doctype: ([] if doctype in inkoop.VELDEN else inkoop._velden(soort["na"])) + _extra() for doctype, soort in SOORTEN.items()}


def na_migratie() -> None:
	if "erpnext" not in frappe.get_installed_apps():
		return
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	inkoop.na_migratie()
	create_custom_fields({doctype: velden for doctype, velden in VELDEN.items() if frappe.db.exists("DocType", doctype)}, update=True)


def boot(bootinfo) -> None:
	"""`extend_bootinfo`: de soorten documenten waar het formulier de knoppen van de goedkeuring op zet."""
	bootinfo.xyz_goedkeuring_soorten = list(SOORTEN)


# --- welke stroom, welke stappen, wie tekent ---------------------------------------------------------------------


def bedrag(doc) -> float:
	"""Het bedrag waar de stroom over gaat: zonder btw, in de valuta van het bedrijf."""
	for veld in SOORTEN[doc.doctype]["bedrag"]:
		if "." in veld:
			tabel, kolom = veld.split(".")
			return flt(sum(flt(r.get(kolom)) for r in doc.get(tabel) or []), 2)
		if doc.get(veld):
			return flt(doc.get(veld), 2)
	return 0.0


def _project(doc) -> str | None:
	veld = SOORTEN[doc.doctype]["project"]
	return (doc.get(veld) if veld else None) or next((r.get("project") for r in doc.get("items") or [] if r.get("project")), None)


def _aanvrager(doc) -> frappe._dict:
	"""De medewerker om wie het gaat: die van het document (declaratie), anders die van wie het maakte."""
	veld = SOORTEN[doc.doctype].get("medewerker")
	filters = {"name": doc.get(veld)} if veld and doc.get(veld) else {"user_id": doc.owner or frappe.session.user}
	return frappe.db.get_value("Employee", filters, ["name", "user_id", "department", "reports_to"], as_dict=True) or frappe._dict()


def _afdeling(doc) -> str | None:
	veld = SOORTEN[doc.doctype].get("afdeling")
	return (doc.get(veld) if veld else None) or _aanvrager(doc).get("department")


def _er_is() -> bool:
	return bool(frappe.db.table_exists("Goedkeuringsstroom"))


def regel(doc) -> frappe._dict:
	"""Wat voor dit document geldt: `stromen` (het bedrijf heeft voor deze soort een actieve stroom, dus de stromen
	gaan erover en niet de grenzen in de Bedrijfsinstellingen), `nodig`, de `stroom` en de `stappen` die bij het
	bedrag horen."""
	uit = frappe._dict(stromen=False, nodig=False, stroom=None, stappen=[], bedrag=bedrag(doc))
	bedrijf = doc.get(SOORTEN[doc.doctype]["bedrijf"])
	if not bedrijf or not _er_is():
		return uit
	rijen = frappe.get_all("Goedkeuringsstroom", filters={"actief": 1, "bedrijf": bedrijf, "soort": doc.doctype}, fields=["name", "bedrag_vanaf", "bedrag_tot", "afdeling", "project"], order_by="creation")
	if not rijen:
		return uit
	uit.stromen = True
	b = uit.bedrag
	if doc.get("is_return") or b < 0:
		return uit
	if doc.doctype == "Purchase Invoice" and cint(inkoop.instellingen(bedrijf).get("inkoop_factuur_op_order_vrij")) and inkoop._binnen_order(doc):
		return uit
	project = _project(doc) if any(r.project for r in rijen) else None
	afdeling = _afdeling(doc) if any(r.afdeling for r in rijen) else None
	past = [r for r in rijen if b >= flt(r.bedrag_vanaf) and (not flt(r.bedrag_tot) or b < flt(r.bedrag_tot)) and (not r.project or r.project == project) and (not r.afdeling or r.afdeling == afdeling)]
	if not past:
		return uit
	uit.stroom = frappe.get_cached_doc("Goedkeuringsstroom", max(past, key=lambda r: (bool(r.project), bool(r.afdeling), flt(r.bedrag_vanaf))).name)
	uit.stappen = [s for s in uit.stroom.stappen if b >= flt(s.vanaf_bedrag)]
	uit.nodig = bool(uit.stappen)
	return uit


def vervangers(gebruiker: str, op=None) -> list[str]:
	"""Wie vandaag voor deze gebruiker mag tekenen."""
	if not frappe.db.table_exists("Vervanging"):
		return []
	dag = getdate(op or today())
	return [v for v in frappe.get_all("Vervanging", filters={"gebruiker": gebruiker, "afwezig_van": ("<=", dag), "afwezig_tot": (">=", dag)}, pluck="vervanger") if inkoop._actief(v)]


def vervangt(gebruiker: str, op=None) -> list[str]:
	"""Voor wie deze gebruiker vandaag vervanger is."""
	if not frappe.db.table_exists("Vervanging"):
		return []
	dag = getdate(op or today())
	return frappe.get_all("Vervanging", filters={"vervanger": gebruiker, "afwezig_van": ("<=", dag), "afwezig_tot": (">=", dag)}, pluck="gebruiker")


def _aangewezen(doc, stap) -> list[str]:
	"""Wie de stap zelf aanwijst, zonder vervangers en zonder vier ogen."""
	if stap.wie == VAST:
		wie = [stap.gebruiker]
	elif stap.wie == ROL:
		from frappe.utils.user import get_users_with_role

		wie = sorted(get_users_with_role(stap.rol)) if stap.rol else []
	elif stap.wie == PROJECTLEIDER:
		wie = [inkoop.projectleider(_project(doc))]
	elif stap.wie == BUDGETHOUDER:
		wie = [inkoop.instellingen(doc.get(SOORTEN[doc.doctype]["bedrijf"])).get("inkoop_budgethouder")]
	elif stap.wie == AFDELINGSHOOFD:
		afdeling = _afdeling(doc)
		hoofd = frappe.db.get_value("Department", afdeling, "xyz_hoofd") if afdeling and frappe.db.has_column("Department", "xyz_hoofd") else None
		wie = [frappe.db.get_value("Employee", hoofd, "user_id")] if hoofd else []
	elif stap.wie == LEIDINGGEVENDE:
		chef = _aanvrager(doc).get("reports_to")
		wie = [frappe.db.get_value("Employee", chef, "user_id")] if chef else []
	else:
		wie = []
	return [u for u in wie if inkoop._actief(u) and u != "Administrator"]


def _uitgesloten(doc, stroom) -> set[str]:
	"""Vier ogen: wie het document maakte of om akkoord vroeg, en bij een declaratie de medewerker zelf."""
	if not cint(stroom.vier_ogen):
		return set()
	uit = {doc.owner or frappe.session.user, doc.get("xyz_akkoord_gevraagd_door")}
	if SOORTEN[doc.doctype].get("medewerker"):
		uit.add(_aanvrager(doc).get("user_id"))
	return uit - {None}


def tekenaars(doc, stroom, stap) -> dict[str, str | None]:
	"""Wie deze stap mag tekenen → voor wie (leeg: voor zichzelf). Eerst wie de stap aanwijst, dan hun vervangers van
	vandaag; blijft er niemand over, dan de terugval van de stroom."""
	weg = _uitgesloten(doc, stroom)
	direct = [u for u in _aangewezen(doc, stap) if u not in weg]
	uit: dict[str, str | None] = {u: None for u in direct}
	for u in direct:
		for v in vervangers(u):
			if v not in weg:
				uit.setdefault(v, u)
	if not uit and inkoop._actief(stroom.terugval) and stroom.terugval not in weg:
		uit[stroom.terugval] = None
	return uit


def _huidige(doc, r):
	"""De stap die aan de beurt is: die van het document zolang het wacht, anders de eerste."""
	if doc.get("xyz_akkoord_status") == WACHT and doc.get("xyz_akkoord_stroom") == r.stroom.name:
		return next((s for s in r.stappen if s.idx == cint(doc.xyz_akkoord_stap)), r.stappen[0])
	return r.stappen[0]


def _stapnaam(r, stap) -> str:
	return f"{r.stappen.index(stap) + 1}/{len(r.stappen)} {stap.omschrijving or stap.wie}"


def _toon(doc, r, stap) -> None:
	"""Wie nu tekent en welke stap, voor het formulier en de lijst."""
	wie = [u for u, namens in tekenaars(doc, r.stroom, stap).items() if not namens] if stap else []
	doc.xyz_akkoord_van = wie[0] if len(wie) == 1 else None
	doc.xyz_akkoord_wacht_op = _stapnaam(r, stap)[:140] if stap else None
	doc.xyz_akkoord_stroom = r.stroom.name
	doc.xyz_akkoord_stap = stap.idx if stap else 0


def _begin(doc, r) -> None:
	inkoop._leeg(doc, NODIG)
	doc.xyz_akkoord_gevraagd_door = None
	_toon(doc, r, r.stappen[0])


def _zonder_stroom(doc) -> None:
	for veld in EXTRA:
		doc.set(veld, 0 if veld == "xyz_akkoord_stap" else None)


# --- het spoor ----------------------------------------------------------------------------------------------------


def schrijf_spoor(doc, besluit: str, stap=None, stapnaam: str | None = None, namens: str | None = None, opmerking: str | None = None, stroom: str | None = None) -> None:
	"""Eén regel in het spoor. Alleen deze functie maakt een Goedkeuringsbesluit."""
	if not frappe.db.table_exists("Goedkeuringsbesluit") or not doc.name:
		return
	rij = frappe.get_doc(
		{"doctype": "Goedkeuringsbesluit", "soort_document": doc.doctype, "document": doc.name, "bedrijf": doc.get(SOORTEN[doc.doctype]["bedrijf"]) if doc.doctype in SOORTEN else None, "stroom": stroom, "stap": cint(stap), "stap_naam": (stapnaam or "")[:140] or None,
		 "besluit": besluit, "door": frappe.session.user, "namens": namens, "op": now_datetime(), "bedrag": bedrag(doc) if doc.doctype in SOORTEN else 0, "opmerking": (opmerking or "").strip()[:500] or None}
	)
	rij.flags.xyz_goedkeuring = True
	rij.insert(ignore_permissions=True)


def spoor(doctype: str, naam: str) -> list[frappe._dict]:
	"""Het spoor van een document, de oudste regel eerst."""
	if not frappe.db.table_exists("Goedkeuringsbesluit"):
		return []
	return frappe.get_all("Goedkeuringsbesluit", filters={"soort_document": doctype, "document": naam}, fields=["besluit", "stap", "stap_naam", "door", "namens", "op", "bedrag", "opmerking"], order_by="op asc, creation asc", limit=200)


def weg(doc, method=None) -> None:
	"""Elk document (on_trash): met het concept verdwijnt zijn spoor."""
	if doc.doctype in SOORTEN and frappe.db.table_exists("Goedkeuringsbesluit"):
		frappe.db.delete("Goedkeuringsbesluit", {"soort_document": doc.doctype, "document": doc.name})


# --- bij het opslaan en het indienen ------------------------------------------------------------------------------


def beoordeel(doc, method=None) -> None:
	"""Elk document (validate): de stand volgt de stroom. De velden van de goedkeuring komen alleen van `vraag` en
	`keur`: wat het formulier of de API meestuurt, wordt teruggezet naar wat er stond."""
	if doc.doctype not in SOORTEN or not doc.meta.has_field("xyz_akkoord_stroom"):
		if doc.doctype in inkoop.SOORTEN:
			inkoop.beoordeel(doc)
		return
	r = regel(doc)
	if not r.stromen and doc.doctype in inkoop.SOORTEN:
		# Geen stroom: de grenzen in de Bedrijfsinstellingen, zoals het was.
		inkoop.beoordeel(doc)
		_zonder_stroom(doc)
		return
	if not doc.flags.xyz_akkoord:
		oud = (frappe.db.get_value(doc.doctype, doc.name, ALLE, as_dict=True) if not doc.is_new() else None) or {}
		for veld in ALLE:
			doc.set(veld, oud.get(veld))
	if not r.nodig:
		inkoop._leeg(doc, NIET_NODIG)
		_zonder_stroom(doc)
		return
	stand, reden = doc.xyz_akkoord_status, None
	if doc.xyz_akkoord_stroom != r.stroom.name:
		reden = _("Er geldt een andere goedkeuringsstroom; vraag opnieuw akkoord.") if stand in (WACHT, GOED) else None
		_begin(doc, r)
	elif stand in (WACHT, GOED) and abs(r.bedrag - flt(doc.xyz_akkoord_bedrag)) > 0.005:
		reden = _("Het bedrag is gewijzigd; de goedkeuring begint opnieuw.")
		_begin(doc, r)
	elif stand == WACHT and cint(doc.xyz_akkoord_stap) not in [s.idx for s in r.stappen]:
		reden = _("De stappen van de stroom zijn gewijzigd; vraag opnieuw akkoord.")
		_begin(doc, r)
	elif stand == WACHT:
		_toon(doc, r, _huidige(doc, r))
	elif stand == GOED:
		doc.xyz_akkoord_wacht_op = None
	elif stand != AF:
		_begin(doc, r)
	if reden:
		doc.xyz_akkoord_opmerking = reden
		schrijf_spoor(doc, VERVALLEN, opmerking=reden, stroom=r.stroom.name)


def _klaar(doc, r) -> bool:
	return doc.xyz_akkoord_status == GOED and doc.xyz_akkoord_stroom == r.stroom.name and abs(r.bedrag - flt(doc.xyz_akkoord_bedrag)) <= 0.005


def voor_indienen(doc, method=None) -> None:
	"""Elk document (before_submit): niet indienen voordat elke stap akkoord is. Wie zelf alle stappen die nog open
	staan mag tekenen, tekent ze door in te dienen."""
	if doc.doctype not in SOORTEN or not doc.meta.has_field("xyz_akkoord_stroom"):
		if doc.doctype in inkoop.SOORTEN:
			inkoop.voor_indienen(doc)
		return
	r = regel(doc)
	if not r.stromen:
		if doc.doctype in inkoop.SOORTEN:
			inkoop.voor_indienen(doc)
		return
	if not r.nodig or _klaar(doc, r):
		return
	stap = _huidige(doc, r)
	if doc.xyz_akkoord_status != AF:
		rest = r.stappen[r.stappen.index(stap):]
		if all(frappe.session.user in tekenaars(doc, r.stroom, s) for s in rest):
			for s in rest:
				_teken(doc, r, s, True, None)
			return
	wie = tekenaars(doc, r.stroom, stap)
	if not wie:
		frappe.throw(_niemand(r, stap))
	frappe.throw(
		_("{0} heeft akkoord nodig van {1} voordat het ingediend kan worden (stap {2}).").format(doc.name, _namen(wie), _stapnaam(r, stap)),
		title=_("Nog geen akkoord"),
	)


def _niemand(r, stap) -> str:
	return _("Stap {0} van de goedkeuringsstroom {1} wijst niemand aan die mag tekenen. Vul de stap aan of stel in de stroom in wie dan tekent.").format(_stapnaam(r, stap), r.stroom.titel)


def _namen(wie) -> str:
	return ", ".join(frappe.utils.get_fullname(u) for u in list(wie)[:4]) + (" …" if len(wie) > 4 else "")


def _teken(doc, r, stap, akkoord: bool, opmerking: str | None) -> frappe._dict:
	"""Zet het akkoord of de afwijzing van de gebruiker op de stap: het spoor en de stand op het document (in het
	geheugen; de aanroeper bewaart). Geeft terug wat er daarna geldt."""
	namens = tekenaars(doc, r.stroom, stap).get(frappe.session.user)
	tekst = (opmerking or "").strip()[:500] or None
	schrijf_spoor(doc, GOEDGEKEURD if akkoord else AFGEWEZEN, stap.idx, _stapnaam(r, stap), namens, tekst, r.stroom.name)
	doc.xyz_akkoord_door, doc.xyz_akkoord_op, doc.xyz_akkoord_opmerking = frappe.session.user, now_datetime(), tekst
	doc.xyz_akkoord_stroom, doc.xyz_akkoord_bedrag = r.stroom.name, r.bedrag
	volgende = None
	if not akkoord:
		doc.xyz_akkoord_status = AF
	else:
		rest = r.stappen[r.stappen.index(stap) + 1:]
		volgende = rest[0] if rest else None
		doc.xyz_akkoord_status = WACHT if volgende else GOED
		_toon(doc, r, volgende)
		if not volgende:
			doc.xyz_akkoord_stap = stap.idx
	return frappe._dict(volgende=volgende, namens=namens)


# --- vragen en geven ----------------------------------------------------------------------------------------------


def _concept(doctype: str, naam: str):
	if doctype not in SOORTEN:
		frappe.throw(_("Voor deze soort document is geen goedkeuring ingericht."))
	doc = frappe.get_doc(doctype, naam)
	if doc.docstatus != 0:
		frappe.throw(_("Dit document is al ingediend of geannuleerd."))
	return doc


def _omschrijving(doc) -> str:
	valuta = frappe.get_cached_value("Company", doc.get(SOORTEN[doc.doctype]["bedrijf"]), "default_currency")
	return _("{0} {1} van {2}, {3} zonder btw").format(_(doc.doctype), doc.name, doc.get(SOORTEN[doc.doctype]["partij"]) or "?", fmt_money(bedrag(doc), currency=valuta))


def _bewaar(doc) -> None:
	doc.db_set({veld: doc.get(veld) for veld in ALLE})


def _stuur(doc, r, stap, tekst: str) -> dict:
	"""Geef wie de stap tekent bericht en laat hem het document lezen."""
	wie = tekenaars(doc, r.stroom, stap)
	# Een rol met veel mensen: de eerste vijfentwintig krijgen bericht; tekenen mag iedereen met de rol.
	for u in list(wie)[:25]:
		if not frappe.has_permission(doc.doctype, "read", doc=doc, user=u):
			frappe.share.add_docshare(doc.doctype, doc.name, user=u, read=1, flags={"ignore_share_permission": True})
		inkoop._meld(u, doc, tekst)
	return wie


@frappe.whitelist(methods=["POST"])
def vraag(doctype: str, naam: str) -> dict:
	"""Vraag akkoord: de eerste stap komt bij wie tekent in Nog te doen, met een melding."""
	doc = _concept(doctype, naam)
	r = regel(doc)
	if not r.stromen:
		if doctype in inkoop.SOORTEN:
			return inkoop.vraag(doctype, naam)
		frappe.throw(_("Dit document heeft geen akkoord nodig."))
	doc.check_permission("write")
	if not r.nodig:
		frappe.throw(_("Dit document heeft geen akkoord nodig."))
	if _klaar(doc, r):
		frappe.throw(_("Dit document is al goedgekeurd."))
	if doc.xyz_akkoord_status == WACHT and doc.xyz_akkoord_stroom == r.stroom.name and abs(r.bedrag - flt(doc.xyz_akkoord_bedrag)) <= 0.005:
		frappe.throw(_("Dit document wacht al op akkoord."))
	stap = r.stappen[0]
	inkoop._leeg(doc, WACHT)
	doc.xyz_akkoord_gevraagd_door, doc.xyz_akkoord_bedrag = frappe.session.user, r.bedrag
	_toon(doc, r, stap)
	if not tekenaars(doc, r.stroom, stap):
		frappe.throw(_niemand(r, stap))
	_bewaar(doc)
	schrijf_spoor(doc, GEVRAAGD, stap.idx, _stapnaam(r, stap), stroom=r.stroom.name)
	wie = _stuur(doc, r, stap, _("Akkoord gevraagd: {0}").format(_omschrijving(doc)))
	doc.add_comment("Info", _("Akkoord gevraagd aan {0}").format(_namen(wie)))
	return {"status": WACHT, "van": doc.xyz_akkoord_van, "stap": doc.xyz_akkoord_wacht_op, "wie": list(wie)}


@frappe.whitelist(methods=["POST"])
def keur(doctype: str, naam: str, akkoord: int | str = 1, opmerking: str | None = None) -> dict:
	"""Het akkoord of de afwijzing van wie de stap tekent (of van zijn vervanger). Afwijzen vraagt een reden."""
	doc = _concept(doctype, naam)
	r = regel(doc)
	if not r.stromen:
		if doctype in inkoop.SOORTEN:
			return inkoop.keur(doctype, naam, akkoord, opmerking)
		frappe.throw(_("Dit document heeft geen akkoord nodig."))
	if not r.nodig:
		frappe.throw(_("Dit document heeft geen akkoord nodig."))
	if _klaar(doc, r):
		frappe.throw(_("Dit document is al goedgekeurd."))
	if doc.xyz_akkoord_status == AF:
		frappe.throw(_("Dit document is afgekeurd; pas het aan en vraag opnieuw akkoord."))
	stap = _huidige(doc, r)
	if frappe.session.user not in tekenaars(doc, r.stroom, stap):
		if frappe.session.user in _uitgesloten(doc, r.stroom):
			frappe.throw(_("Vier ogen: wie het document maakte of om akkoord vroeg, keurt het niet zelf goed."), frappe.PermissionError)
		frappe.throw(_("Alleen wie deze stap tekent, of zijn vervanger, kan dit document beoordelen."), frappe.PermissionError)
	ja = bool(cint(akkoord))
	if not ja and not (opmerking or "").strip():
		frappe.throw(_("Zeg waarom je het document afkeurt."))
	naam_stap = _stapnaam(r, stap)
	na = _teken(doc, r, stap, ja, opmerking)
	_bewaar(doc)
	door = frappe.utils.get_fullname(frappe.session.user) + (" " + _("(voor {0})").format(frappe.utils.get_fullname(na.namens)) if na.namens else "")
	doc.add_comment("Info", (_("Goedgekeurd door {0}") if ja else _("Afgekeurd door {0}")).format(door) + f" ({naam_stap})" + (f": {doc.xyz_akkoord_opmerking}" if doc.xyz_akkoord_opmerking else ""))
	if na.volgende:
		_stuur(doc, r, na.volgende, _("Akkoord gevraagd: {0}").format(_omschrijving(doc)))
	else:
		for u in {doc.owner, doc.xyz_akkoord_gevraagd_door} - {None}:
			inkoop._meld(u, doc, (_("Goedgekeurd door {0}: {1}") if ja else _("Afgekeurd door {0}: {1}")).format(door, _omschrijving(doc)))
	return {"status": doc.xyz_akkoord_status, "door": frappe.session.user, "namens": na.namens, "stap": doc.xyz_akkoord_wacht_op}


@frappe.whitelist()
def stand(doctype: str, naam: str) -> dict:
	"""Voor het formulier: de stand, de stappen, wie nu tekent, of de gebruiker dat mag, en het spoor."""
	if doctype not in SOORTEN:
		return {}
	doc = frappe.get_doc(doctype, naam)
	doc.check_permission("read")
	namen: dict[str, str] = {}

	def naam_van(u):
		if u and u not in namen:
			namen[u] = frappe.utils.get_fullname(u)
		return namen.get(u)

	regels = [{**s, "door_naam": naam_van(s.door), "namens_naam": naam_van(s.namens)} for s in spoor(doctype, naam)]
	r = regel(doc) if doc.docstatus == 0 else frappe._dict(stromen=True, nodig=False)
	if not r.stromen:
		uit = inkoop.stand(doctype, naam) if doctype in inkoop.SOORTEN else {"status": doc.get("xyz_akkoord_status"), "nodig": False}
		return {**uit, "mag_vragen": bool(uit.get("nodig")) and uit.get("status") in (NODIG, AF) and doc.has_permission("write"), "stappen": [], "spoor": regels}
	uit = {"status": doc.get("xyz_akkoord_status"), "nodig": r.nodig, "opmerking": doc.get("xyz_akkoord_opmerking"), "stappen": [], "spoor": regels, "mag_keuren": False, "mag_vragen": False, "van": None, "van_naam": None}
	if not r.nodig:
		return uit
	klaar = _klaar(doc, r)
	huidige = None if klaar else _huidige(doc, r)
	for s in r.stappen:
		wie = tekenaars(doc, r.stroom, s)
		uit["stappen"].append({"naam": _stapnaam(r, s), "wie": [naam_van(u) for u, namens in wie.items() if not namens][:6], "vervangers": [naam_van(u) for u, namens in wie.items() if namens][:6],
			"stand": "klaar" if klaar or (huidige and s.idx < huidige.idx and doc.xyz_akkoord_status in (WACHT, AF)) else "nu" if huidige and s.idx == huidige.idx else "later"})
		if huidige and s.idx == huidige.idx:
			uit.update({"van": doc.get("xyz_akkoord_van"), "van_naam": _namen(wie) if wie else None, "mag_keuren": frappe.session.user in wie and doc.xyz_akkoord_status in (NODIG, WACHT), "namens_naam": naam_van(wie.get(frappe.session.user))})
	uit["stroom"] = r.stroom.titel
	uit["vier_ogen"] = cint(r.stroom.vier_ogen)
	uit["mag_vragen"] = not klaar and doc.xyz_akkoord_status in (NODIG, AF) and doc.has_permission("write")
	return uit


# --- voor de lijst nog te doen ------------------------------------------------------------------------------------


def _wachtend(filters: dict) -> list[frappe._dict]:
	uit = []
	for doctype, soort in SOORTEN.items():
		if not frappe.db.exists("DocType", doctype) or not frappe.db.has_column(doctype, "xyz_akkoord_stroom"):
			continue
		for rij in frappe.get_all(
			doctype, filters={"docstatus": 0, **filters}, limit=200,
			fields=["name", "owner", f"{soort['partij']} as partij", f"{soort['bedrijf']} as bedrijf", f"{soort['datum']} as datum", "xyz_akkoord_bedrag", "xyz_akkoord_opmerking as opmerking", "xyz_akkoord_door as door",
				"xyz_akkoord_van", "xyz_akkoord_stroom", "xyz_akkoord_wacht_op as stap", "xyz_akkoord_gevraagd_door as gevraagd_door"] + ([soort["bedrag"][0] + " as totaal"] if "." not in soort["bedrag"][0] else []),
		):
			rij.doctype = doctype
			rij.bedrag = flt(rij.xyz_akkoord_bedrag) or flt(rij.get("totaal"))
			rij.namens = None
			uit.append(rij)
	return uit


def wacht_op(gebruiker: str) -> list[frappe._dict]:
	"""De documenten die op het akkoord van deze gebruiker wachten, ook die waar hij vandaag vervanger voor is. Bij een
	vervanging staat in `namens` voor wie."""
	voor = {gebruiker, *vervangt(gebruiker)}
	uit = []
	for rij in _wachtend({"xyz_akkoord_status": WACHT}):
		if not rij.xyz_akkoord_stroom:
			# Zonder stroom: de ene goedkeurder uit de grenzen van de Bedrijfsinstellingen.
			if rij.xyz_akkoord_van == gebruiker:
				uit.append(rij)
			continue
		if rij.xyz_akkoord_van and rij.xyz_akkoord_van not in voor:
			continue
		doc = frappe.get_doc(rij.doctype, rij.name)
		r = regel(doc)
		if not r.nodig:
			continue
		wie = tekenaars(doc, r.stroom, _huidige(doc, r))
		if gebruiker in wie:
			rij.namens = wie[gebruiker]
			uit.append(rij)
	return uit


def afgekeurd_van(gebruiker: str) -> list[frappe._dict]:
	"""De afgekeurde concepten die deze gebruiker maakte of waarvoor hij akkoord vroeg."""
	return [r for r in _wachtend({"xyz_akkoord_status": AF}) if gebruiker in (r.owner, r.gevraagd_door)]


# --- de herinnering -----------------------------------------------------------------------------------------------


def dagelijks() -> int:
	"""Dagelijks: een stap die langer wacht dan het aantal dagen van de stroom, krijgt opnieuw bericht. De herinnering
	staat in het spoor, zodat de volgende pas na weer zoveel dagen komt."""
	if not _er_is() or not frappe.db.table_exists("Goedkeuringsbesluit"):
		return 0
	aantal = 0
	for stroom in frappe.get_all("Goedkeuringsstroom", filters={"actief": 1, "herinnering_dagen": (">", 0)}, fields=["name", "soort", "herinnering_dagen"]):
		if stroom.soort not in SOORTEN or not frappe.db.has_column(stroom.soort, "xyz_akkoord_stroom"):
			continue
		grens = add_days(now_datetime(), -cint(stroom.herinnering_dagen))
		for naam in frappe.get_all(stroom.soort, filters={"docstatus": 0, "xyz_akkoord_status": WACHT, "xyz_akkoord_stroom": stroom.name}, pluck="name", limit=500):
			laatst = frappe.db.sql("select max(op) from `tabGoedkeuringsbesluit` where soort_document = %s and document = %s", (stroom.soort, naam))[0][0]
			if laatst and get_datetime(laatst) > grens:
				continue
			doc = frappe.get_doc(stroom.soort, naam)
			r = regel(doc)
			if not r.nodig or r.stroom.name != stroom.name:
				continue
			stap = _huidige(doc, r)
			wie = _stuur(doc, r, stap, _("Herinnering, wacht op je akkoord: {0}").format(_omschrijving(doc)))
			if wie:
				schrijf_spoor(doc, HERINNERD, stap.idx, _stapnaam(r, stap), stroom=stroom.name)
				aantal += 1
	return aantal
