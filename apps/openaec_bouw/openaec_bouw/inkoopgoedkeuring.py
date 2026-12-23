"""Inkooporders en inkoopfacturen goedkeuren: boven een grens niet indienen zonder akkoord van de juiste persoon.

Per bedrijf staat in de Bedrijfsinstellingen (tab Inkoop en offertes) of inkooporders en inkoopfacturen langs een
goedkeurder gaan, en vanaf welk bedrag zonder btw:

- vanaf de eerste grens (leeg: elk bedrag) geeft de **projectleider** van het project akkoord (`xyz_projectleider` op
  het project, via de gebruiker van die medewerker);
- vanaf de tweede grens geeft de **budgethouder** akkoord in plaats van de projectleider. De budgethouder keurt ook
  alles waar geen projectleider met een account bij hoort, en mag altijd in plaats van de projectleider tekenen.

Er is één goedkeurder per document, geen keten van twee handtekeningen. Het is een bevoegdheidsgrens en geen
vier-ogenprincipe: een goedkeurder mag zijn eigen order goedkeuren, en als hij het document zelf indient, is dat zijn
akkoord.

Op de inkooporder en de inkoopfactuur staat de stand (`xyz_akkoord_status`): Niet nodig, Akkoord nodig, Wacht op
akkoord, Goedgekeurd of Afgekeurd, met wie moet tekenen, wie tekende, wanneer en voor welk bedrag. Die velden zet
alleen deze module: wat een formulier of de API meestuurt, wordt bij het opslaan teruggezet. Wordt het bedrag daarna
hoger dan waarvoor akkoord is gegeven, of krijgt het document een andere goedkeurder, dan vervalt het akkoord.
**Indienen zonder akkoord kan niet** (`voor_indienen`).

`vraag` zet het document bij de goedkeurder in Nog te doen, geeft hem een melding en deelt het document met hem om te
lezen (een projectleider heeft van zichzelf geen rechten op een inkoopfactuur). `keur` is zijn akkoord of zijn
afwijzing met een reden. Een factuur die helemaal binnen een goedgekeurde, ingediende inkooporder valt, hoeft niet
opnieuw langs als het bedrijf dat zo instelt.

Sinds 0.15.2 is dit de regel voor een bedrijf dat **geen goedkeuringsstroom** heeft ingesteld. Wie meer stappen, andere
soorten documenten, vier ogen of een vervanger wil, maakt een Goedkeuringsstroom (`goedkeuring.py`); die gaat dan voor
deze grenzen. `goedkeuring.py` hangt aan de documenten en roept deze module aan zolang er geen stroom is. Ook hier
komt elke vraag en elk besluit in het spoor (Goedkeuringsbesluit).
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, fmt_money, now_datetime

# Het doctype en de schakelaar in de Bedrijfsinstellingen.
SOORTEN = {"Purchase Order": "inkoop_akkoord_order", "Purchase Invoice": "inkoop_akkoord_factuur"}
NIET_NODIG, NODIG, WACHT, GOED, AF = "Niet nodig", "Akkoord nodig", "Wacht op akkoord", "Goedgekeurd", "Afgekeurd"
AKKOORD = ("xyz_akkoord_status", "xyz_akkoord_van", "xyz_akkoord_door", "xyz_akkoord_op", "xyz_akkoord_bedrag", "xyz_akkoord_opmerking")
INSTELLINGEN = ("inkoop_akkoord_order", "inkoop_akkoord_factuur", "inkoop_factuur_op_order_vrij", "inkoop_grens_projectleider", "inkoop_grens_budgethouder", "inkoop_budgethouder")


def _velden(na: str) -> list[dict]:
	return [
		{"fieldname": "xyz_sectie_akkoord", "fieldtype": "Section Break", "label": "Goedkeuring", "insert_after": na, "collapsible": 1, "depends_on": "xyz_akkoord_status"},
		{"fieldname": "xyz_akkoord_status", "fieldtype": "Select", "label": "Goedkeuring", "insert_after": "xyz_sectie_akkoord", "options": f"\n{NIET_NODIG}\n{NODIG}\n{WACHT}\n{GOED}\n{AF}", "read_only": 1, "no_copy": 1,
		 "in_standard_filter": 1, "description": "Volgt uit de goedkeuringsstroom van het bedrijf, of zonder stroom uit de grenzen in de Bedrijfsinstellingen. Zonder akkoord kan het document niet ingediend worden."},
		{"fieldname": "xyz_akkoord_van", "fieldtype": "Link", "label": "Akkoord van", "insert_after": "xyz_akkoord_status", "options": "User", "read_only": 1, "no_copy": 1, "ignore_user_permissions": 1},
		{"fieldname": "xyz_akkoord_opmerking", "fieldtype": "Small Text", "label": "Opmerking bij de goedkeuring", "insert_after": "xyz_akkoord_van", "read_only": 1, "no_copy": 1},
		{"fieldname": "xyz_kolom_akkoord", "fieldtype": "Column Break", "insert_after": "xyz_akkoord_opmerking"},
		{"fieldname": "xyz_akkoord_door", "fieldtype": "Link", "label": "Beoordeeld door", "insert_after": "xyz_kolom_akkoord", "options": "User", "read_only": 1, "no_copy": 1, "ignore_user_permissions": 1},
		{"fieldname": "xyz_akkoord_op", "fieldtype": "Datetime", "label": "Beoordeeld op", "insert_after": "xyz_akkoord_door", "read_only": 1, "no_copy": 1},
		{"fieldname": "xyz_akkoord_bedrag", "fieldtype": "Currency", "label": "Akkoord voor (zonder btw)", "insert_after": "xyz_akkoord_op", "options": "Company:company:default_currency", "read_only": 1, "no_copy": 1},
	]


VELDEN = {
	"Purchase Order": _velden("base_rounded_total"),
	"Purchase Invoice": _velden("xyz_inhouding_vrijgegeven_op"),
}


def na_migratie() -> None:
	if "erpnext" in frappe.get_installed_apps():
		from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

		create_custom_fields(VELDEN, update=True)


# --- wie keurt --------------------------------------------------------------------------------------------------


def instellingen(bedrijf: str | None) -> frappe._dict:
	if not bedrijf or not frappe.db.has_column("Bedrijfsinstellingen", "inkoop_akkoord_order"):
		return frappe._dict()
	return frappe.db.get_value("Bedrijfsinstellingen", bedrijf, INSTELLINGEN, as_dict=True) or frappe._dict()


def bedrag(doc) -> float:
	"""Het bedrag waar de grens over gaat: zonder btw, in de valuta van het bedrijf."""
	return flt(doc.get("base_net_total") or doc.get("net_total"), 2)


def _project(doc) -> str | None:
	return doc.get("project") or next((r.get("project") for r in doc.get("items") or [] if r.get("project")), None)


def _actief(gebruiker: str | None) -> str | None:
	return gebruiker if gebruiker and frappe.db.get_value("User", gebruiker, "enabled") else None


def projectleider(project: str | None) -> str | None:
	"""De gebruiker van de projectleider van het project, als die er is en kan inloggen."""
	if not project or not frappe.db.has_column("Project", "xyz_projectleider"):
		return None
	medewerker = frappe.db.get_value("Project", project, "xyz_projectleider")
	return _actief(frappe.db.get_value("Employee", medewerker, "user_id")) if medewerker else None


def _binnen_order(doc) -> bool:
	"""Een factuur waarvan elke regel op een ingediende inkooporder staat die is goedgekeurd (of geen akkoord nodig
	had), en die met de eerdere facturen op die orders samen niet boven het bedrag van de order komt."""
	per_order: dict[str, float] = {}
	for r in doc.get("items") or []:
		if not r.get("purchase_order"):
			return False
		per_order[r.purchase_order] = per_order.get(r.purchase_order, 0) + flt(r.get("base_net_amount") or r.get("net_amount") or r.get("amount"))
	for order, som in per_order.items():
		o = frappe.db.get_value("Purchase Order", order, ["docstatus", "base_net_total", "xyz_akkoord_status"], as_dict=True)
		if not o or o.docstatus != 1 or o.xyz_akkoord_status not in (GOED, NIET_NODIG):
			return False
		eerder = frappe.db.sql(
			"""select coalesce(sum(i.base_net_amount), 0) from `tabPurchase Invoice Item` i join `tabPurchase Invoice` p on p.name = i.parent
			where i.purchase_order = %s and p.docstatus < 2 and p.name != %s""",
			(order, doc.name or ""),
		)[0][0]
		if som + flt(eerder) > flt(o.base_net_total) + 0.005:
			return False
	return bool(per_order)


def regel(doc) -> frappe._dict:
	"""Of dit document akkoord nodig heeft (`nodig`), van wie (`van`, kan leeg zijn als niemand is ingesteld) en wie
	er verder mag tekenen (`budgethouder`)."""
	inst = instellingen(doc.get("company"))
	uit = frappe._dict(nodig=False, van=None, budgethouder=_actief(inst.get("inkoop_budgethouder")))
	b = bedrag(doc)
	if not cint(inst.get(SOORTEN[doc.doctype])) or doc.get("is_return") or b <= 0 or b < flt(inst.inkoop_grens_projectleider):
		return uit
	if doc.doctype == "Purchase Invoice" and cint(inst.inkoop_factuur_op_order_vrij) and _binnen_order(doc):
		return uit
	uit.nodig = True
	boven = flt(inst.inkoop_grens_budgethouder) > 0 and b >= flt(inst.inkoop_grens_budgethouder)
	uit.van = uit.budgethouder if boven else (projectleider(_project(doc)) or uit.budgethouder)
	return uit


def _bevoegd(r: frappe._dict) -> set[str]:
	return {r.van, r.budgethouder} - {None}


def _leeg(doc, status: str, van: str | None = None, opmerking: str | None = None) -> None:
	doc.xyz_akkoord_status, doc.xyz_akkoord_van, doc.xyz_akkoord_opmerking = status, van, opmerking
	doc.xyz_akkoord_door = doc.xyz_akkoord_op = None
	doc.xyz_akkoord_bedrag = 0


# --- bij het opslaan en het indienen ----------------------------------------------------------------------------


def beoordeel(doc, method=None) -> None:
	"""Purchase Order en Purchase Invoice (validate): de stand volgt de grenzen. De velden van het akkoord komen
	alleen van `vraag` en `keur`: wat het formulier of de API meestuurt, wordt teruggezet naar wat er stond."""
	if doc.doctype not in SOORTEN or not doc.meta.has_field("xyz_akkoord_status"):
		return
	if not doc.flags.xyz_akkoord:
		oud = (frappe.db.get_value(doc.doctype, doc.name, AKKOORD, as_dict=True) if not doc.is_new() else None) or {}
		for veld in AKKOORD:
			doc.set(veld, oud.get(veld))
	r = regel(doc)
	if not r.nodig:
		_leeg(doc, NIET_NODIG)
		return
	if doc.xyz_akkoord_status == GOED:
		if bedrag(doc) > flt(doc.xyz_akkoord_bedrag) + 0.005:
			_leeg(doc, NODIG, r.van, _("Het bedrag is hoger dan waarvoor akkoord was gegeven; vraag opnieuw akkoord."))
		elif doc.xyz_akkoord_door not in _bevoegd(r):
			_leeg(doc, NODIG, r.van, _("Het document heeft een andere goedkeurder gekregen; vraag opnieuw akkoord."))
	elif doc.xyz_akkoord_status == WACHT and doc.xyz_akkoord_van != r.van:
		_leeg(doc, NODIG, r.van, _("Het document heeft een andere goedkeurder gekregen; vraag opnieuw akkoord."))
	elif doc.xyz_akkoord_status not in (NODIG, WACHT, AF):
		_leeg(doc, NODIG, r.van)
	doc.xyz_akkoord_van = r.van


def voor_indienen(doc, method=None) -> None:
	"""Purchase Order en Purchase Invoice (before_submit): boven de grens niet zonder akkoord. Dient de goedkeurder
	zelf in, dan is dat zijn akkoord."""
	if doc.doctype not in SOORTEN or not doc.meta.has_field("xyz_akkoord_status"):
		return
	r = regel(doc)
	if not r.nodig or (doc.xyz_akkoord_status == GOED and bedrag(doc) <= flt(doc.xyz_akkoord_bedrag) + 0.005):
		return
	if frappe.session.user in _bevoegd(r):
		_teken(doc, True, None)
		return
	if not r.van:
		frappe.throw(_("Dit document heeft akkoord nodig, maar het project heeft geen projectleider met een account en er is geen budgethouder ingesteld (Bedrijfsinstellingen, tab Inkoop en offertes)."))
	frappe.throw(
		_("{0} heeft akkoord nodig van {1} voordat het ingediend kan worden ({2} zonder btw).").format(
			doc.name, frappe.utils.get_fullname(r.van), fmt_money(bedrag(doc), currency=frappe.get_cached_value("Company", doc.company, "default_currency"))
		),
		title=_("Nog geen akkoord"),
	)


def _teken(doc, akkoord: bool, opmerking: str | None) -> None:
	doc.xyz_akkoord_status = GOED if akkoord else AF
	doc.xyz_akkoord_door, doc.xyz_akkoord_op = frappe.session.user, now_datetime()
	doc.xyz_akkoord_bedrag = bedrag(doc) if akkoord else 0
	doc.xyz_akkoord_opmerking = (opmerking or "").strip()[:500] or None
	_spoor(doc, "Goedgekeurd" if akkoord else "Afgewezen", doc.xyz_akkoord_opmerking)


def _spoor(doc, besluit: str, opmerking: str | None = None) -> None:
	from openaec_bouw import goedkeuring

	goedkeuring.schrijf_spoor(doc, besluit, opmerking=opmerking)


# --- vragen en geven --------------------------------------------------------------------------------------------


def _concept(doctype: str, naam: str):
	if doctype not in SOORTEN:
		frappe.throw(_("Goedkeuren kan alleen bij een inkooporder of een inkoopfactuur."))
	doc = frappe.get_doc(doctype, naam)
	if doc.docstatus != 0:
		frappe.throw(_("Dit document is al ingediend of geannuleerd."))
	return doc


def _meld(gebruiker: str | None, doc, tekst: str) -> None:
	if not gebruiker or gebruiker == frappe.session.user or not _actief(gebruiker):
		return
	frappe.get_doc({"doctype": "Notification Log", "for_user": gebruiker, "type": "Alert", "document_type": doc.doctype, "document_name": doc.name, "subject": tekst[:250]}).insert(ignore_permissions=True)


def _omschrijving(doc) -> str:
	valuta = frappe.get_cached_value("Company", doc.company, "default_currency")
	return _("{0} {1} van {2}, {3} zonder btw").format(_(doc.doctype), doc.name, doc.get("supplier_name") or doc.get("supplier") or "?", fmt_money(bedrag(doc), currency=valuta))


@frappe.whitelist(methods=["POST"])
def vraag(doctype: str, naam: str) -> dict:
	"""Vraag akkoord: het document komt bij de goedkeurder in Nog te doen, hij krijgt een melding en mag het lezen."""
	doc = _concept(doctype, naam)
	doc.check_permission("write")
	r = regel(doc)
	if not r.nodig:
		frappe.throw(_("Dit document heeft geen akkoord nodig."))
	if not r.van:
		frappe.throw(_("Dit document heeft akkoord nodig, maar het project heeft geen projectleider met een account en er is geen budgethouder ingesteld (Bedrijfsinstellingen, tab Inkoop en offertes)."))
	if doc.xyz_akkoord_status == GOED and bedrag(doc) <= flt(doc.xyz_akkoord_bedrag) + 0.005:
		frappe.throw(_("Dit document is al goedgekeurd."))
	doc.db_set({"xyz_akkoord_status": WACHT, "xyz_akkoord_van": r.van, "xyz_akkoord_door": None, "xyz_akkoord_op": None, "xyz_akkoord_bedrag": 0, "xyz_akkoord_opmerking": None})
	if not frappe.has_permission(doctype, "read", doc=doc, user=r.van):
		frappe.share.add_docshare(doctype, naam, user=r.van, read=1, flags={"ignore_share_permission": True})
	_spoor(doc, "Gevraagd")
	_meld(r.van, doc, _("Akkoord gevraagd: {0}").format(_omschrijving(doc)))
	doc.add_comment("Info", _("Akkoord gevraagd aan {0}").format(frappe.utils.get_fullname(r.van)))
	return {"status": WACHT, "van": r.van}


@frappe.whitelist(methods=["POST"])
def keur(doctype: str, naam: str, akkoord: int | str = 1, opmerking: str | None = None) -> dict:
	"""Het akkoord of de afwijzing van de goedkeurder (of van de budgethouder in zijn plaats). Afwijzen vraagt een reden."""
	doc = _concept(doctype, naam)
	r = regel(doc)
	if not r.nodig:
		frappe.throw(_("Dit document heeft geen akkoord nodig."))
	if frappe.session.user not in _bevoegd(r):
		frappe.throw(_("Alleen de aangewezen goedkeurder of de budgethouder kan dit document beoordelen."), frappe.PermissionError)
	ja = bool(cint(akkoord))
	if not ja and not (opmerking or "").strip():
		frappe.throw(_("Zeg waarom je het document afkeurt."))
	_teken(doc, ja, opmerking)
	doc.db_set({veld: doc.get(veld) for veld in AKKOORD if veld != "xyz_akkoord_van"})
	door = frappe.utils.get_fullname(frappe.session.user)
	doc.add_comment("Info", (_("Goedgekeurd door {0}") if ja else _("Afgekeurd door {0}")).format(door) + (f": {doc.xyz_akkoord_opmerking}" if doc.xyz_akkoord_opmerking else ""))
	_meld(doc.owner, doc, (_("Goedgekeurd door {0}: {1}") if ja else _("Afgekeurd door {0}: {1}")).format(door, _omschrijving(doc)))
	return {"status": doc.xyz_akkoord_status, "door": frappe.session.user}


@frappe.whitelist()
def stand(doctype: str, naam: str) -> dict:
	"""Voor het formulier: de stand, wie moet tekenen en of de gebruiker dat mag."""
	if doctype not in SOORTEN:
		return {}
	doc = frappe.get_doc(doctype, naam)
	doc.check_permission("read")
	r = regel(doc) if doc.docstatus == 0 else frappe._dict(nodig=False, van=None, budgethouder=None)
	return {
		"status": doc.get("xyz_akkoord_status"),
		"nodig": r.nodig,
		"van": r.van,
		"van_naam": frappe.utils.get_fullname(r.van) if r.van else None,
		"mag_keuren": r.nodig and frappe.session.user in _bevoegd(r),
		"opmerking": doc.get("xyz_akkoord_opmerking"),
	}


# --- voor de lijst nog te doen ----------------------------------------------------------------------------------


def _rijen(filters: dict) -> list:
	uit = []
	for doctype in SOORTEN:
		if not frappe.db.has_column(doctype, "xyz_akkoord_status"):
			continue
		datum = "transaction_date" if doctype == "Purchase Order" else "posting_date"
		for r in frappe.get_all(doctype, filters={"docstatus": 0, **filters}, fields=["name", "supplier_name", "base_net_total", "company", f"{datum} as datum", "xyz_akkoord_opmerking as opmerking", "xyz_akkoord_door as door"], limit=100):
			r.doctype = doctype
			uit.append(r)
	return uit


def wacht_op(gebruiker: str) -> list:
	"""De inkooporders en inkoopfacturen die op het akkoord van deze gebruiker wachten."""
	return _rijen({"xyz_akkoord_status": WACHT, "xyz_akkoord_van": gebruiker})


def afgekeurd_van(gebruiker: str) -> list:
	"""De afgekeurde concepten van deze gebruiker: aanpassen en opnieuw vragen, of weggooien."""
	return _rijen({"xyz_akkoord_status": AF, "owner": gebruiker})
