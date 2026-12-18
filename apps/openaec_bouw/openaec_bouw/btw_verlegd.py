"""Btw verlegd volgens de Nederlandse regels (Wet OB art. 12 en 35a; Uitvoeringsbeschikking art. 24b voor
onderaanneming in de bouw).

- **Vinkje op klant en leverancier.** `xyz_btw_verlegd` op de klant of leverancier betekent: facturen met deze partij
  zijn verlegd. Een nieuwe factuur neemt het over en krijgt het btw-sjabloon met de code `VVERL` (verkoop) of
  `IVERL` (inkoop) van het bedrijf; het vinkje op de factuur zelf doet hetzelfde. Andersom zet een factuur met zo'n
  sjabloon het vinkje aan. (Op een omgeving die van Z kwam, bestonden deze vinkjes al maar deden ze niets.)
- **Wat er op de verkoopfactuur moet staan.** De vermelding "btw verlegd" en het btw-nummer van de afnemer. Zonder
  btw-nummer boekt de factuur niet. De vermelding komt in de voorwaarden van de factuur, want een btw-regel van 0
  wordt standaard niet afgedrukt. Hetzelfde geldt voor een levering binnen de EU (`VEU`): daar staat
  "intracommunautaire levering" en ook het btw-nummer van de afnemer.
- **Het tarief van verlegde inkoop.** Op de inkoopfactuur staat geen btw; de afnemer rekent hem zelf uit en geeft hem
  aan in rubriek 2a (en trekt hem af in 5b). Dat is meestal 21%, maar bij werk tegen het lage tarief (bijvoorbeeld
  isolatie of schilderwerk aan een woning) 9%: `xyz_verlegd_tarief` op de inkoopfactuur.

De aangifte (`report/btw_aangifte`) en de ICP-opgaaf (`report/icp_opgaaf`) lezen dit.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt

VERKOOP, INKOOP = "VVERL", "IVERL"
EU = "VEU"
TARIEVEN = ("21", "9")
STANDAARD_TARIEF = "21"

_VINKJE = {"fieldname": "xyz_btw_verlegd", "fieldtype": "Check", "default": "0", "label": "BTW verlegd"}
VELDEN = {
	"Customer": [{**_VINKJE, "insert_after": "tax_id", "description": "Facturen aan deze klant zijn verlegd: de klant geeft de btw aan."}],
	"Supplier": [{**_VINKJE, "insert_after": "tax_id", "description": "Facturen van deze leverancier zijn verlegd: wij geven de btw aan."}],
	"Sales Invoice": [{**_VINKJE, "insert_after": "taxes_and_charges", "description": "Zet het btw-sjabloon op btw verlegd."}],
	"Purchase Invoice": [
		{**_VINKJE, "insert_after": "taxes_and_charges", "description": "Zet het btw-sjabloon op btw verlegd."},
		{
			"fieldname": "xyz_verlegd_tarief",
			"fieldtype": "Select",
			"options": "\n".join(TARIEVEN),
			"default": STANDAARD_TARIEF,
			"label": "Tarief van de verlegde btw (%)",
			"insert_after": "xyz_btw_verlegd",
			"depends_on": "eval:doc.xyz_btw_verlegd",
			"description": "Het tarief waartegen je de naar jou verlegde btw aangeeft (rubriek 2a): 21%, of 9% bij werk tegen het lage tarief.",
		},
	],
}


def na_migratie() -> None:
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(VELDEN, update=True)


def _sjabloon_doctype(doc) -> str:
	return f"{doc.doctype.split()[0]} Taxes and Charges Template"


def code_van(doc) -> str | None:
	"""De btw-code van het sjabloon op de factuur."""
	if not doc.get("taxes_and_charges"):
		return None
	sjabloon = _sjabloon_doctype(doc)
	if not frappe.db.has_column(sjabloon, "xyz_btw_code"):
		return None
	return frappe.db.get_value(sjabloon, doc.taxes_and_charges, "xyz_btw_code")


def sjabloon_met_code(doc, code: str) -> str | None:
	sjabloon = _sjabloon_doctype(doc)
	if not frappe.db.has_column(sjabloon, "xyz_btw_code"):
		return None
	return frappe.db.get_value(sjabloon, {"company": doc.company, "xyz_btw_code": code, "disabled": 0}, "name")


def _partij_verlegd(doc) -> bool:
	if doc.doctype == "Sales Invoice":
		doctype, naam = "Customer", doc.get("customer")
	else:
		doctype, naam = "Supplier", doc.get("supplier")
	if not naam or not frappe.get_meta(doctype).has_field("xyz_btw_verlegd"):
		return False
	return bool(cint(frappe.db.get_value(doctype, naam, "xyz_btw_verlegd")))


def _zet_sjabloon(doc, sjabloon: str) -> None:
	"""Het btw-sjabloon op de factuur en de btw-regels die erbij horen, en de bedragen opnieuw."""
	doc.taxes_and_charges = sjabloon
	doc.set("taxes", [])
	for regel in frappe.get_doc(_sjabloon_doctype(doc), sjabloon).taxes:
		rij = regel.as_dict()
		for veld in ("name", "parent", "parentfield", "parenttype", "idx", "creation", "modified", "owner", "modified_by", "docstatus"):
			rij.pop(veld, None)
		doc.append("taxes", rij)
	doc.calculate_taxes_and_totals()


def factuur(doc, method=None) -> None:
	"""Verkoop- en inkoopfactuur (validate): het vinkje van de partij en het sjabloon in de pas."""
	if doc.docstatus != 0:
		return
	verkoop = doc.doctype == "Sales Invoice"
	gewenst = VERKOOP if verkoop else INKOOP
	code = code_van(doc)
	heeft_veld = doc.meta.has_field("xyz_btw_verlegd")
	# Verlegd als de partij verlegd is (bij een nieuwe factuur) of als iemand het vinkje op de factuur zet.
	aangevinkt = heeft_veld and doc.xyz_btw_verlegd and (doc.is_new() or doc.has_value_changed("xyz_btw_verlegd"))
	if code != gewenst and (aangevinkt or (doc.is_new() and _partij_verlegd(doc))):
		sjabloon = sjabloon_met_code(doc, gewenst)
		if sjabloon:
			_zet_sjabloon(doc, sjabloon)
			code = gewenst
	if heeft_veld:
		doc.xyz_btw_verlegd = int(code == gewenst)
	if not verkoop and doc.meta.has_field("xyz_verlegd_tarief"):
		if code == INKOOP and doc.xyz_verlegd_tarief not in TARIEVEN:
			doc.xyz_verlegd_tarief = STANDAARD_TARIEF
	if not verkoop and code == INKOOP:
		_verlegde_regels(doc)
	if verkoop and code in (VERKOOP, EU):
		_vermelding(doc, code)


# De naar ons verlegde btw: te vorderen en af te dragen tegen hetzelfde tarief, samen nul op de factuur.
VERLEGD_REKENINGEN = (("1580", "Add"), ("1540", "Deduct"))


def _verlegde_regels(doc) -> None:
	"""Inkoopfactuur met btw naar ons verlegd: boek de btw op 1580 (te vorderen) en 1540 (af te dragen) tegen het
	tarief van de factuur. Het factuurtotaal verandert niet; de aangifte telt de regels samen als nul en rekent de
	verlegde btw zelf (2a en 5b)."""
	rekeningen = {nummer: frappe.db.get_value("Account", {"company": doc.company, "account_number": nummer, "is_group": 0}, "name") for nummer, _r in VERLEGD_REKENINGEN}
	if not all(rekeningen.values()):
		return
	tarief = verlegd_tarief(doc)
	eigen = set(rekeningen.values())
	bestaand = {r.account_head: r for r in doc.get("taxes") or [] if r.account_head in eigen}
	if len(bestaand) == 2 and all(flt(r.rate) == tarief and r.charge_type == "On Net Total" for r in bestaand.values()):
		return
	doc.set("taxes", [r for r in doc.get("taxes") or [] if r.account_head not in eigen])
	for nummer, richting in VERLEGD_REKENINGEN:
		doc.append("taxes", {
			"category": "Total",
			"add_deduct_tax": richting,
			"charge_type": "On Net Total",
			"account_head": rekeningen[nummer],
			"rate": tarief,
			"description": _("Btw verlegd {0}%").format(int(tarief)),
		})
	doc.calculate_taxes_and_totals()


def _regels(code: str, btw_nummer: str | None) -> tuple[str, str]:
	"""De vermelding zonder en met het btw-nummer van de afnemer."""
	tekst = _("Btw verlegd") if code == VERKOOP else _("Intracommunautaire levering")
	return _("{0}.").format(tekst), _("{0}. Btw-nummer van de afnemer: {1}.").format(tekst, btw_nummer or "")


def _vermelding(doc, code: str) -> None:
	"""De verplichte vermelding vooraan in de voorwaarden van de factuur, met het btw-nummer van de afnemer zodra
	dat er is. Een eerdere vermelding zonder nummer wordt vervangen."""
	kaal, met = (f"<p>{frappe.utils.escape_html(r)}</p>" for r in _regels(code, doc.get("tax_id")))
	huidig = doc.get("terms") or ""
	if doc.get("tax_id"):
		if met in huidig:
			return
		huidig = huidig.replace(kaal, "")
		doc.terms = met + huidig
	elif kaal not in huidig:
		doc.terms = kaal + huidig


def voor_boeken(doc, method=None) -> None:
	"""Verkoopfactuur (before_submit): verlegd of binnen de EU vraagt het btw-nummer van de afnemer."""
	code = code_van(doc)
	if code not in (VERKOOP, EU):
		return
	if not (doc.get("tax_id") or "").strip():
		frappe.throw(
			_("Bij btw verlegd en bij een levering binnen de EU staat het btw-nummer van de afnemer op de factuur. Vul het in bij klant {0}.").format(
				doc.customer
			)
		)
	_vermelding(doc, code)


def verlegd_tarief(factuur) -> float:
	"""Het tarief van de naar ons verlegde btw op een inkoopfactuur (21 als niets is ingevuld)."""
	return flt(factuur.get("xyz_verlegd_tarief") or STANDAARD_TARIEF)
