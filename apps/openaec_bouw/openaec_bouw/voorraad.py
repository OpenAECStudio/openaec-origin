"""Voorraad en magazijn (module `voorraad`): het magazijn op de werf en de container op de bouwplaats.

Het ontwerp staat in `docs/voorraad-en-magazijn.md`. Deze module bouwt geen tweede voorraad: magazijnen, mutaties en
waarde zijn die van ERPNext (`Warehouse`, `Stock Entry`, `Bin`). Wat erbij komt:

- **artikel en product**: op het artikel (`Item`) staat de voorraad; een `Voorraadproduct` is wat je koopt en scant
  (merk, verpakking, EAN-code). Scannen vindt het product en daarmee het artikel;
- **de scanner** (`/magazijn`): `start`, `zoek`, `pak` (pakken en terugleggen) en `nieuw_product`;
- **een magazijn bij een project** (`projectmagazijn`), in één keer gevuld uit een `Standaardvoorraad`;
- **het overzicht** per magazijn (`overzicht`), voor het werkscherm in ERPNext.

Twee schakelaars. De **module** staat per omgeving aan of uit; uit doet niets hiervan iets. En per **bedrijf** staat
in de Bedrijfsinstellingen of het voorraad bijhoudt: een aannemer met een werf en containers wel, het ingenieursbureau
of de holding in dezelfde groep niet. Alleen de magazijnen van bedrijven die voorraad bijhouden doen mee.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt

from openaec_bouw import profiel

MODULE = "voorraad"
ROL = "Magazijnmedewerker"
# Wie mag scannen, en wie het overzicht ziet en een magazijn bij een project maakt.
SCANNEN = {ROL, "Stock User", "Stock Manager", "System Manager"}
KANTOOR = {"Stock User", "Stock Manager", "Purchase User", "Purchase Manager", "Projects Manager", "Accounts User", "Accounts Manager", "System Manager"}
INRICHTEN = {"Stock Manager", "Projects Manager", "System Manager"}
BEHEREN = {"Stock Manager", "Accounts Manager", "System Manager"}

VELDEN = {
	"Warehouse": [
		{
			"fieldname": "xyz_project",
			"fieldtype": "Link",
			"label": "Project",
			"options": "Project",
			"insert_after": "company",
			"description": "Het project waar dit magazijn bij hoort, bijvoorbeeld een container op de bouwplaats.",
		},
		{
			"fieldname": "xyz_standaardvoorraad",
			"fieldtype": "Link",
			"label": "Gevuld uit standaardvoorraad",
			"options": "Standaardvoorraad",
			"insert_after": "xyz_project",
			"read_only": 1,
		},
	],
	"Stock Entry": [
		{
			"fieldname": "xyz_uit_scanner",
			"fieldtype": "Check",
			"label": "Uit de scanner",
			"insert_after": "remarks",
			"read_only": 1,
			"no_copy": 1,
		},
		{
			"fieldname": "xyz_scanner_melding",
			"fieldtype": "Small Text",
			"label": "Melding van de scanner",
			"insert_after": "xyz_uit_scanner",
			"read_only": 1,
			"no_copy": 1,
			"depends_on": "xyz_scanner_melding",
		},
	],
}


def na_migratie():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(VELDEN, update=True)
	if not frappe.db.exists("Role", ROL):
		# Geen bureaublad: wie alleen scant, ziet alleen /magazijn.
		frappe.get_doc({"doctype": "Role", "role_name": ROL, "desk_access": 0}).insert(ignore_permissions=True)


# --- aan of uit, en wie -------------------------------------------------------------------------------------------


def aan() -> bool:
	return MODULE in (profiel.ingeschakeld() or [])


def _vereis(rollen: set[str]) -> None:
	if not aan():
		frappe.throw(_("De module Voorraad en magazijn staat uit"), frappe.ValidationError)
	if frappe.session.user == "Guest" or not rollen & set(frappe.get_roles()):
		frappe.throw(_("Je mag dit niet in het magazijn"), frappe.PermissionError)


def bedrijven() -> list[str]:
	"""De bedrijven die voorraad bijhouden (Bedrijfsinstellingen → Voorraad)."""
	return frappe.get_all("Bedrijfsinstellingen", filters={"voorraadbeheer": 1}, pluck="name", order_by="name")


def _vereis_bedrijf(bedrijf: str) -> None:
	if bedrijf not in bedrijven():
		frappe.throw(_("Bedrijf {0} houdt geen voorraad bij. Dat staat in de Bedrijfsinstellingen, tabblad Voorraad.").format(bedrijf))
	_vereis_ingericht(bedrijf)


@frappe.whitelist(methods=["POST"])
def zet_bedrijf(bedrijf: str, aan: int | str = 1) -> dict:
	"""Zet voor een bedrijf aan of uit dat het voorraad bijhoudt. Uitzetten haalt niets weg: magazijnen en mutaties
	blijven, ze doen alleen niet meer mee in de scanner en het werkscherm."""
	_vereis(BEHEREN)
	if not frappe.db.exists("Company", bedrijf):
		frappe.throw(_("Bedrijf {0} bestaat niet").format(bedrijf))
	from openaec_bouw import bedrijfsinstellingen

	bedrijfsinstellingen.voor(bedrijf)
	frappe.db.set_value("Bedrijfsinstellingen", bedrijf, "voorraadbeheer", 1 if cint(aan) == 1 else 0)
	return {"bedrijf": bedrijf, "aan": cint(aan) == 1}


def niet_ingericht() -> list[str]:
	"""Bedrijven die voorraad bijhouden, ook in het grootboek, maar geen voorraadrekening hebben: daar is niets te boeken."""
	doen_mee = set(bedrijven())
	return [
		b.name
		for b in frappe.get_all("Company", fields=["name", "enable_perpetual_inventory", "default_inventory_account"])
		if b.name in doen_mee and b.enable_perpetual_inventory and not b.default_inventory_account and not frappe.db.exists("Account", {"company": b.name, "account_type": "Stock", "is_group": 0})
	]


def _vereis_ingericht(bedrijf: str) -> None:
	if bedrijf in niet_ingericht():
		frappe.throw(_("Bedrijf {0} heeft nog geen voorraadrekening. Zet die bij het bedrijf (Standaard voorraadrekening) voordat er geboekt wordt.").format(bedrijf))


# --- streepjescodes -----------------------------------------------------------------------------------------------


def schoon(code) -> str:
	return "".join(str(code or "").split())


def ean_klopt(code: str) -> bool:
	"""EAN-8, UPC-A, EAN-13 of GTIN-14 met een juist controlecijfer."""
	if not code.isdigit() or len(code) not in (8, 12, 13, 14):
		return False
	som = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(code[:-1])))
	return (10 - som % 10) % 10 == int(code[-1])


def zet_streepjescode(artikel: str, ean: str | None) -> None:
	"""De code ook op het artikel, zodat de schermen van ERPNext hem herkennen. Een code die al ergens staat, blijft."""
	if not ean or frappe.db.exists("Item Barcode", {"barcode": ean}):
		return
	rij = frappe.db.count("Item Barcode", {"parent": artikel, "parenttype": "Item"})
	frappe.get_doc(
		{"doctype": "Item Barcode", "parent": artikel, "parenttype": "Item", "parentfield": "barcodes", "barcode": ean, "idx": rij + 1}
	).db_insert()


# --- zoeken -------------------------------------------------------------------------------------------------------

_PRODUCT = ["name", "productnaam", "artikel", "ean", "merk", "verpakking", "aantal_per_verpakking", "leverancier"]


def _ligt(artikel: str, magazijn: str | None) -> float | None:
	if not magazijn:
		return None
	return flt(frappe.db.get_value("Bin", {"item_code": artikel, "warehouse": magazijn}, "actual_qty"))


def _vind(code: str) -> tuple[dict | None, str | None]:
	"""Het product en het artikel bij een code: eerst een product, dan een streepjescode op een artikel, dan de artikelcode."""
	product = frappe.db.get_value("Voorraadproduct", {"ean": code, "actief": 1}, _PRODUCT, as_dict=True)
	if product:
		return product, product.artikel
	artikel = frappe.db.get_value("Item Barcode", {"barcode": code, "parenttype": "Item"}, "parent")
	if not artikel and frappe.db.exists("Item", code):
		artikel = code
	return None, artikel


def _beschrijf(code: str, product: dict | None, artikel: str | None, magazijn: str | None) -> dict:
	if not artikel:
		return {"gevonden": False, "code": code}
	item = frappe.db.get_value("Item", artikel, ["name", "item_name", "stock_uom", "image", "disabled", "is_stock_item"], as_dict=True)
	if not item or item.disabled or not item.is_stock_item:
		return {"gevonden": False, "code": code}
	return {
		"gevonden": True,
		"code": code,
		"product": product,
		"artikel": {"code": item.name, "naam": item.item_name, "eenheid": item.stock_uom, "beeld": item.image},
		"per_verpakking": flt(product.aantal_per_verpakking) if product else 1.0,
		"ligt": _ligt(artikel, magazijn),
	}


@frappe.whitelist()
def zoek(code: str, magazijn: str | None = None) -> dict:
	"""Wat hoort bij deze code, en hoeveel ligt er in dit magazijn."""
	_vereis(SCANNEN)
	code = schoon(code)
	if not code:
		frappe.throw(_("Geen code"))
	return _beschrijf(code, *_vind(code), magazijn)


@frappe.whitelist()
def zoek_artikel(tekst: str) -> list[dict]:
	"""Voorraadartikelen op naam of code, om een onbekend product aan te hangen."""
	_vereis(SCANNEN)
	tekst = (tekst or "").strip()
	if len(tekst) < 2:
		return []
	return frappe.get_all(
		"Item",
		filters={"is_stock_item": 1, "disabled": 0, "has_variants": 0},
		or_filters={"item_name": ("like", f"%{tekst}%"), "name": ("like", f"%{tekst}%")},
		fields=["name as code", "item_name as naam", "stock_uom as eenheid"],
		order_by="item_name",
		limit_page_length=20,
	)


# --- de scanner ---------------------------------------------------------------------------------------------------


def _magazijnen() -> list[dict]:
	rijen = frappe.get_all(
		"Warehouse",
		filters={"is_group": 0, "disabled": 0, "company": ("in", bedrijven() or [""])},
		fields=["name", "warehouse_name as naam", "company as bedrijf", "xyz_project as project"],
		order_by="warehouse_name",
		limit_page_length=0,
	)
	namen = dict(frappe.get_all("Project", filters={"name": ("in", [r.project for r in rijen if r.project] or [""])}, fields=["name", "project_name"], as_list=True))
	for r in rijen:
		r.projectnaam = namen.get(r.project)
	# Een magazijn bij een project eerst: daar staat de scanner meestal.
	return sorted(rijen, key=lambda r: (not r.project, r.naam.lower()))


@frappe.whitelist()
def start() -> dict:
	"""Alles wat de scanner bij het openen nodig heeft. Staat de module uit of mag je niet, dan zegt hij dat."""
	mag = frappe.session.user != "Guest" and bool(SCANNEN & set(frappe.get_roles()))
	if not aan() or not mag:
		return {"aan": aan(), "mag": mag}
	return {
		"aan": True,
		"mag": True,
		"gebruiker": frappe.utils.get_fullname(frappe.session.user),
		"magazijnen": _magazijnen(),
		"projecten": frappe.get_all("Project", filters={"status": "Open"}, fields=["name", "project_name as naam"], order_by="modified desc", limit_page_length=500),
		# De lopende telrondes: in een magazijn waar geteld wordt, kan de scanner meetellen.
		"telrondes": _telrondes(),
	}


def _telrondes() -> list[dict]:
	from openaec_bouw import magazijn

	return magazijn.open_telrondes()


def _prijs(artikel: str, magazijn: str) -> float:
	"""Wat een teruggelegd artikel waard is: de waarde in dit magazijn, anders die van het artikel."""
	prijs = flt(frappe.db.get_value("Bin", {"item_code": artikel, "warehouse": magazijn}, "valuation_rate"))
	if not prijs:
		prijs = flt(frappe.db.get_value("Item", artikel, "valuation_rate")) or flt(frappe.db.get_value("Item", artikel, "last_purchase_rate"))
	return prijs


def _boek(se) -> str | None:
	"""Boek de mutatie. Ligt er te weinig, dan blijft zij als concept staan met een melding: wie scant wordt niet
	tegengehouden, kantoor ziet dat de voorraad niet klopt."""
	from erpnext.stock.stock_ledger import NegativeStockError

	frappe.db.savepoint("magazijn_boeken")
	try:
		se.submit()
		return None
	except NegativeStockError:
		frappe.db.rollback(save_point="magazijn_boeken")
		frappe.clear_messages()
		melding = _("Niet geboekt: volgens de voorraad ligt er te weinig. Kantoor kijkt ernaar.")
		frappe.db.set_value("Stock Entry", se.name, {"docstatus": 0, "xyz_scanner_melding": melding}, update_modified=False)
		return melding


@frappe.whitelist(methods=["POST"])
def pak(code: str, aantal: float | str = 1, magazijn: str | None = None, project: str | None = None, terug: int | str = 0, los: int | str = 0) -> dict:
	"""Pak (of leg terug) een aantal verpakkingen van wat bij deze code hoort. Met `los` telt het aantal in de eenheid
	van het artikel in plaats van in verpakkingen."""
	_vereis(SCANNEN)
	code, terug = schoon(code), cint(terug) == 1
	product, artikel = _vind(code)
	wat = _beschrijf(code, product, artikel, magazijn)
	if not wat["gevonden"]:
		frappe.throw(_("Code {0} is niet bekend").format(code))
	aantal = flt(aantal)
	if aantal <= 0:
		frappe.throw(_("Het aantal hoort groter dan nul te zijn"))
	bedrijf = frappe.db.get_value("Warehouse", {"name": magazijn, "is_group": 0, "disabled": 0}, "company") if magazijn else None
	if not bedrijf:
		frappe.throw(_("Kies eerst een magazijn"))
	if project and not frappe.db.exists("Project", project):
		frappe.throw(_("Project {0} bestaat niet").format(project))
	_vereis_bedrijf(bedrijf)
	hoeveel = aantal if cint(los) == 1 else aantal * wat["per_verpakking"]
	soort = "Material Receipt" if terug else "Material Issue"
	regel = {"item_code": artikel, "qty": hoeveel, "project": project, ("t_warehouse" if terug else "s_warehouse"): magazijn}
	if terug:
		regel["basic_rate"] = _prijs(artikel, magazijn)
		regel["allow_zero_valuation_rate"] = 0 if regel["basic_rate"] else 1
	naam = (product or {}).get("productnaam") or wat["artikel"]["naam"]
	se = frappe.get_doc(
		{
			"doctype": "Stock Entry",
			"stock_entry_type": soort,
			"purpose": soort,
			"company": bedrijf,
			"project": project,
			"xyz_uit_scanner": 1,
			"remarks": (_("Teruggelegd met de scanner: {0}") if terug else _("Gepakt met de scanner: {0}")).format(naam),
			"items": [regel],
		}
	)
	se.flags.ignore_permissions = True
	se.insert()
	melding = _boek(se)
	return {
		"geboekt": melding is None,
		"melding": melding,
		"boeking": se.name,
		"terug": terug,
		"naam": naam,
		"aantal": hoeveel,
		"eenheid": wat["artikel"]["eenheid"],
		"ligt": _ligt(artikel, magazijn),
	}


def _nieuw_artikel(naam: str, eenheid: str | None) -> str:
	instellingen = frappe.get_cached_doc("Stock Settings")
	groep = instellingen.item_group if instellingen.item_group and not frappe.db.get_value("Item Group", instellingen.item_group, "is_group") else None
	groep = groep or frappe.db.get_value("Item Group", {"is_group": 0}, "name", order_by="lft")
	item = frappe.get_doc(
		{
			"doctype": "Item",
			"item_code": frappe.model.naming.make_autoname("ART-.#####"),
			"item_name": naam,
			"item_group": groep,
			"stock_uom": eenheid or instellingen.stock_uom or "Nos",
			"is_stock_item": 1,
			"include_item_in_manufacturing": 0,
			"description": naam,
		}
	)
	item.flags.ignore_permissions = True
	item.insert()
	return item.name


@frappe.whitelist(methods=["POST"])
def nieuw_product(
	ean: str,
	productnaam: str,
	artikel: str | None = None,
	nieuw_artikel: str | None = None,
	eenheid: str | None = None,
	aantal_per_verpakking: float | str = 1,
	merk: str | None = None,
	verpakking: str | None = None,
) -> dict:
	"""De nooduitgang van de scanner: een code die niet bekend is, wordt een product bij een bestaand of een nieuw
	artikel. Normaal ligt er niets in een magazijn dat niet is ingeboekt."""
	_vereis(SCANNEN)
	ean, productnaam = schoon(ean), (productnaam or "").strip()
	if not ean or not productnaam:
		frappe.throw(_("Een product heeft een code en een naam nodig"))
	if _vind(ean) != (None, None):
		frappe.throw(_("Code {0} is al bekend").format(ean))
	if eenheid and not frappe.db.exists("UOM", eenheid):
		frappe.throw(_("Eenheid {0} bestaat niet").format(eenheid))
	if not artikel:
		if not (nieuw_artikel or "").strip():
			frappe.throw(_("Kies een artikel of geef het nieuwe artikel een naam"))
		artikel = _nieuw_artikel(nieuw_artikel.strip(), eenheid)
	product = frappe.get_doc(
		{
			"doctype": "Voorraadproduct",
			"productnaam": productnaam,
			"artikel": artikel,
			"ean": ean,
			"merk": merk,
			"verpakking": verpakking,
			"aantal_per_verpakking": flt(aantal_per_verpakking) or 1,
			"opmerking": _("Aangemaakt met de scanner door {0}").format(frappe.utils.get_fullname(frappe.session.user)),
		}
	)
	product.flags.ignore_permissions = True
	product.insert()
	frappe.clear_messages()
	return {"product": product.name, "artikel": artikel}


# --- een magazijn bij een project ---------------------------------------------------------------------------------


def _wortelmagazijn(bedrijf: str) -> str | None:
	return frappe.db.get_value("Warehouse", {"company": bedrijf, "is_group": 1, "parent_warehouse": ("in", ["", None])}, "name")


@frappe.whitelist(methods=["POST"])
def projectmagazijn(project: str, naam: str | None = None, standaardvoorraad: str | None = None, uit_magazijn: str | None = None, boek: int | str = 0) -> dict:
	"""Maak een magazijn bij een project (de container op de bouwplaats). Met een standaardvoorraad en een magazijn
	om uit te vullen komt er een verplaatsing klaar te staan; met `boek` wordt die meteen geboekt."""
	_vereis(INRICHTEN)
	p = frappe.db.get_value("Project", project, ["name", "project_name", "company"], as_dict=True)
	if not p:
		frappe.throw(_("Project {0} bestaat niet").format(project))
	bedrijf = p.company or frappe.defaults.get_global_default("company")
	_vereis_bedrijf(bedrijf)
	naam = (naam or "").strip() or _("Bouwplaats {0}").format(p.project_name or p.name)
	magazijn = frappe.db.get_value("Warehouse", {"warehouse_name": naam, "company": bedrijf}, "name")
	if magazijn and frappe.db.get_value("Warehouse", magazijn, "xyz_project") not in (project, None, ""):
		frappe.throw(_("Magazijn {0} hoort al bij een ander project").format(naam))
	if not magazijn:
		doc = frappe.get_doc(
			{"doctype": "Warehouse", "warehouse_name": naam, "company": bedrijf, "parent_warehouse": _wortelmagazijn(bedrijf), "xyz_project": project}
		)
		doc.flags.ignore_permissions = True
		doc.insert()
		magazijn = doc.name
	else:
		frappe.db.set_value("Warehouse", magazijn, "xyz_project", project)
	uit = {"magazijn": magazijn, "boeking": None, "geboekt": False, "tekort": []}
	if not standaardvoorraad:
		return uit
	if not uit_magazijn or uit_magazijn == magazijn:
		frappe.throw(_("Kies het magazijn waaruit de standaardvoorraad komt"))
	regels = frappe.get_all("Standaardvoorraad Regel", filters={"parent": standaardvoorraad, "parenttype": "Standaardvoorraad"}, fields=["artikel", "aantal"], order_by="idx")
	if not regels:
		frappe.throw(_("Standaardvoorraad {0} heeft geen regels").format(standaardvoorraad))
	uit["tekort"] = [
		{"artikel": r.artikel, "nodig": flt(r.aantal), "ligt": _ligt(r.artikel, uit_magazijn)} for r in regels if _ligt(r.artikel, uit_magazijn) < flt(r.aantal)
	]
	se = frappe.get_doc(
		{
			"doctype": "Stock Entry",
			"stock_entry_type": "Material Transfer",
			"purpose": "Material Transfer",
			"company": bedrijf,
			"project": project,
			"from_warehouse": uit_magazijn,
			"to_warehouse": magazijn,
			"remarks": _("Standaardvoorraad {0} voor {1}").format(standaardvoorraad, naam),
			"items": [{"item_code": r.artikel, "qty": flt(r.aantal), "s_warehouse": uit_magazijn, "t_warehouse": magazijn, "project": project} for r in regels],
		}
	)
	se.flags.ignore_permissions = True
	se.insert()
	frappe.db.set_value("Warehouse", magazijn, "xyz_standaardvoorraad", standaardvoorraad)
	uit["boeking"] = se.name
	if cint(boek) == 1 and not uit["tekort"]:
		se.submit()
		uit["geboekt"] = True
	return uit


@frappe.whitelist()
def bij_project(project: str) -> dict:
	"""Voor het projectformulier: staat de module aan, en welke magazijnen horen bij dit project."""
	if not aan() or not KANTOOR & set(frappe.get_roles()):
		return {"aan": False}
	frappe.has_permission("Project", "read", project, throw=True)
	if (frappe.db.get_value("Project", project, "company") or frappe.defaults.get_global_default("company")) not in bedrijven():
		return {"aan": False}
	return {
		"aan": True,
		"mag_inrichten": bool(INRICHTEN & set(frappe.get_roles())),
		"magazijnen": [r for r in _overzicht() if r["project"] == project],
	}


# --- overzicht ----------------------------------------------------------------------------------------------------


def _overzicht() -> list[dict]:
	"""Per magazijn: hoeveel artikelen er liggen en wat het waard is."""
	totalen: dict[str, dict] = {}
	for b in frappe.get_all("Bin", filters={"actual_qty": ("!=", 0)}, fields=["warehouse", "actual_qty", "stock_value"], limit_page_length=0):
		t = totalen.setdefault(b.warehouse, {"artikelen": 0, "waarde": 0.0, "negatief": 0})
		t["artikelen"] += 1
		t["waarde"] += flt(b.stock_value)
		t["negatief"] += 1 if flt(b.actual_qty) < 0 else 0
	rijen = [dict(m, **totalen.get(m.name, {"artikelen": 0, "waarde": 0.0, "negatief": 0})) for m in _magazijnen()]
	# Bovenaan wat bij een project hoort, dan waar iets ligt; de lege standaardmagazijnen van ERPNext onderaan.
	return sorted(rijen, key=lambda r: (not r["project"], not r["artikelen"], r["naam"].lower(), r["bedrijf"]))


@frappe.whitelist()
def overzicht(magazijn: str | None = None) -> dict:
	"""Het werkscherm: de magazijnen met hun waarde, wat de scanner niet kon boeken, en van één magazijn wat er ligt."""
	if not aan():
		return {"aan": False, "mag_aanzetten": "System Manager" in frappe.get_roles()}
	_vereis(KANTOOR)
	doen_mee = set(bedrijven())
	uit = {
		"aan": True,
		"mag_inrichten": bool(INRICHTEN & set(frappe.get_roles())),
		"valuta": frappe.defaults.get_global_default("currency"),
		"magazijnen": _overzicht(),
		"wacht": frappe.get_all(
			"Stock Entry",
			filters={"xyz_uit_scanner": 1, "docstatus": 0},
			fields=["name", "posting_date as datum", "owner as door", "project", "remarks as wat", "xyz_scanner_melding as melding"],
			order_by="creation desc",
			limit_page_length=50,
		),
		"producten": frappe.db.count("Voorraadproduct", {"actief": 1}),
		"niet_ingericht": niet_ingericht(),
		"mag_beheren": bool(BEHEREN & set(frappe.get_roles())),
		"bedrijven": [{"naam": b, "aan": b in doen_mee} for b in frappe.get_all("Company", pluck="name", order_by="name")],
	}
	if magazijn:
		regels = frappe.get_all(
			"Bin",
			filters={"warehouse": magazijn, "actual_qty": ("!=", 0)},
			fields=["item_code as artikel", "actual_qty as aantal", "stock_uom as eenheid", "valuation_rate as prijs", "stock_value as waarde"],
			order_by="item_code",
			limit_page_length=0,
		)
		namen = dict(frappe.get_all("Item", filters={"name": ("in", [r.artikel for r in regels] or [""])}, fields=["name", "item_name"], as_list=True))
		for r in regels:
			r.naam = namen.get(r.artikel)
		uit["magazijn"] = magazijn
		uit["regels"] = regels
	return uit
