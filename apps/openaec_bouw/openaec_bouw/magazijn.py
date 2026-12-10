"""Het magazijn, vervolg: bestellen, leveren, tellen, verplaatsen, verbruik en prijslijsten.

`voorraad.py` is de basis (artikel en product, de scanner met pakken en terugleggen, een magazijn bij een project).
Dit bouwt daarop verder, weer zonder een tweede voorraad naast die van ERPNext:

- **Aanvragen** (`vraag_aan`): vanuit de scanner een `Material Request` van ERPNext.
- **Besteladvies** (`besteladvies`): per artikel en magazijn wat er ligt, wat onderweg is, wat er per week uit gaat en
  wat er dus bij moet, afgerond op hele verpakkingen van het product dat het laatst is gekocht.
- **Bestellijst**: een `Bestelregel` spaart op wat er besteld moet worden; `verstuur` maakt er per leverancier één
  `Purchase Order` van. Een open aanvraag van de bouw wordt daarbij aan de bestelling gekoppeld.
- **Levering** (`levering_zoek`, `levering_boek`): scan één product en de open bestelling komt vanzelf; afvinken maakt
  een `Purchase Receipt`.
- **Telronde**: een `Telronde` met een regel per artikel dat er ligt; meerdere mensen tellen tegelijk (`tel`), kantoor
  keurt goed (`tel_keur_goed`) en dat boekt de verschillen als `Stock Reconciliation`. `teladvies` zegt wat aan de
  beurt is; `ongewaardeerd` wat er ligt zonder prijs, en `geef_prijs` geeft die partij een prijs.
- **Verplaatsen** (`verplaats`): van de werf naar een container of tussen containers.
- **Verbruik tegen budget** (`verbruik`): wat er per project uit het magazijn is gepakt, per artikelgroep, naast het
  materiaalbudget van de projectbewaking.
- **Prijslijst van een leverancier** (`lees_prijslijst`): een csv- of Excel-bestand werkt de prijzen van de bekende
  producten bij en zegt wat het niet kent.
"""

import csv
import io
import json
import math
import re

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, now_datetime, today

from openaec_bouw import voorraad

# Wie bestelt en wie een telling goedkeurt.
BESTELLEN = {"Purchase User", "Purchase Manager", "Stock Manager", "System Manager"}
WEKEN_VERBRUIK = 8  # over zoveel weken wordt het verbruik gemeten
WEKEN_VOORRAAD = 4  # zoveel weken verbruik hoort er te liggen


def _magazijnen(bedrijf: str | None = None, onder: str | None = None) -> list[str]:
	"""De magazijnen die meedoen: van bedrijven die voorraad bijhouden; eventueel van één bedrijf of onder één groep."""
	filters = {"is_group": 0, "disabled": 0, "company": ("in", [bedrijf] if bedrijf else (voorraad.bedrijven() or [""]))}
	if onder:
		grenzen = frappe.db.get_value("Warehouse", onder, ["lft", "rgt"])
		if not grenzen:
			return []
		filters.update({"lft": (">=", grenzen[0]), "rgt": ("<=", grenzen[1])})
	return frappe.get_all("Warehouse", filters=filters, pluck="name", limit_page_length=0)


def _wat(code: str, magazijn: str | None) -> dict:
	"""Wat bij een code hoort, of een fout als de code niet bekend is."""
	code = voorraad.schoon(code)
	wat = voorraad._beschrijf(code, *voorraad._vind(code), magazijn)
	if not wat["gevonden"]:
		frappe.throw(_("Code {0} is niet bekend").format(code))
	return wat


def _bedrijf_van(magazijn: str | None) -> str:
	bedrijf = frappe.db.get_value("Warehouse", {"name": magazijn, "is_group": 0, "disabled": 0}, "company") if magazijn else None
	if not bedrijf:
		frappe.throw(_("Kies eerst een magazijn"))
	voorraad._vereis_bedrijf(bedrijf)
	return bedrijf


def _hoeveel(wat: dict, aantal, los) -> float:
	aantal = flt(aantal)
	if aantal <= 0:
		frappe.throw(_("Het aantal hoort groter dan nul te zijn"))
	return aantal if cint(los) == 1 else aantal * wat["per_verpakking"]


def _naam(wat: dict) -> str:
	return (wat.get("product") or {}).get("productnaam") or wat["artikel"]["naam"]


# --- aanvragen --------------------------------------------------------------------------------------------------


@frappe.whitelist(methods=["POST"])
def vraag_aan(code: str, aantal: float | str = 1, magazijn: str | None = None, project: str | None = None, los: int | str = 0) -> dict:
	"""Vraag een artikel aan voor een magazijn. Het wordt een aanvraag van ERPNext, die het besteladvies meetelt."""
	voorraad._vereis(voorraad.SCANNEN)
	wat = _wat(code, magazijn)
	bedrijf = _bedrijf_van(magazijn)
	hoeveel = _hoeveel(wat, aantal, los)
	artikel = wat["artikel"]["code"]
	nodig_op = add_days(today(), 7)
	doc = frappe.get_doc(
		{
			"doctype": "Material Request",
			"material_request_type": "Purchase",
			"company": bedrijf,
			"schedule_date": nodig_op,
			"set_warehouse": magazijn,
			"items": [{"item_code": artikel, "qty": hoeveel, "warehouse": magazijn, "project": project or None, "schedule_date": nodig_op}],
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	doc.submit()
	b = frappe.db.get_value("Bin", {"item_code": artikel, "warehouse": magazijn}, ["actual_qty", "ordered_qty", "indented_qty"], as_dict=True) or frappe._dict()
	return {"aanvraag": doc.name, "naam": _naam(wat), "aantal": hoeveel, "eenheid": wat["artikel"]["eenheid"], "ligt": flt(b.actual_qty), "onderweg": flt(b.ordered_qty), "aangevraagd": flt(b.indented_qty)}


# --- besteladvies en bestellijst --------------------------------------------------------------------------------


def _producten(artikelen: list[str]) -> dict[str, list]:
	"""Per artikel de producten waarin het te koop is; het laatst gekochte eerst."""
	uit: dict[str, list] = {}
	for p in frappe.get_all(
		"Voorraadproduct",
		filters={"artikel": ("in", artikelen or [""]), "actief": 1},
		fields=["name", "productnaam", "artikel", "merk", "verpakking", "aantal_per_verpakking", "leverancier", "laatste_prijs", "laatste_prijs_op"],
		order_by="laatste_prijs_op desc, modified desc",
		limit_page_length=0,
	):
		per = flt(p.aantal_per_verpakking) or 1
		p.prijs_per_eenheid = flt(p.laatste_prijs) / per
		uit.setdefault(p.artikel, []).append(p)
	return uit


def besteladvies_regels(bedrijf: str | None = None, magazijn: str | None = None) -> list[dict]:
	magazijnen = [magazijn] if magazijn else _magazijnen(bedrijf)
	if not magazijnen:
		return []
	plek = ", ".join(["%s"] * len(magazijnen))
	rijen: dict[tuple, frappe._dict] = {}

	def rij(artikel, mag):
		return rijen.setdefault((artikel, mag), frappe._dict(artikel=artikel, magazijn=mag, ligt=0.0, onderweg=0.0, aangevraagd=0.0, per_week=0.0, minimum=0.0, op_lijst=0.0))

	for b in frappe.db.sql(f"select item_code, warehouse, actual_qty, ordered_qty, indented_qty from `tabBin` where warehouse in ({plek})", magazijnen, as_dict=True):
		rij(b.item_code, b.warehouse).update(ligt=flt(b.actual_qty), onderweg=flt(b.ordered_qty), aangevraagd=flt(b.indented_qty))
	for v in frappe.db.sql(
		f"""select item_code, warehouse, -sum(actual_qty) as uit from `tabStock Ledger Entry`
		where is_cancelled = 0 and actual_qty < 0 and voucher_type = 'Stock Entry' and posting_date >= %s and warehouse in ({plek}) group by item_code, warehouse""",
		[add_days(today(), -7 * WEKEN_VERBRUIK), *magazijnen],
		as_dict=True,
	):
		rij(v.item_code, v.warehouse).per_week = flt(v.uit) / WEKEN_VERBRUIK
	for m in frappe.db.sql(f"select parent, warehouse, warehouse_reorder_level from `tabItem Reorder` where parenttype = 'Item' and warehouse in ({plek})", magazijnen, as_dict=True):
		rij(m.parent, m.warehouse).minimum = flt(m.warehouse_reorder_level)
	for o in frappe.db.sql(f"select artikel, magazijn, sum(aantal) as aantal from `tabBestelregel` where status = 'Open' and magazijn in ({plek}) group by artikel, magazijn", magazijnen, as_dict=True):
		rij(o.artikel, o.magazijn).op_lijst = flt(o.aantal)

	producten = _producten(list({r.artikel for r in rijen.values()}))
	artikelen = {
		a.name: a for a in frappe.get_all("Item", filters={"name": ("in", list({r.artikel for r in rijen.values()}) or [""]), "disabled": 0, "is_stock_item": 1}, fields=["name", "item_name", "stock_uom"], limit_page_length=0)
	}
	uit = []
	for r in rijen.values():
		if r.artikel not in artikelen:
			continue
		# Er hoort te liggen: het minimum, of een paar weken verbruik. Een aanvraag van de bouw telt altijd.
		nodig = max(r.minimum, r.per_week * WEKEN_VOORRAAD)
		voorstel = max(nodig - r.ligt - r.onderweg, r.aangevraagd - r.onderweg) - r.op_lijst
		if voorstel <= 0.0001:
			continue
		keuzes = producten.get(r.artikel, [])
		product = keuzes[0] if keuzes else None
		per = flt(product.aantal_per_verpakking) or 1 if product else 1
		r.update(
			naam=artikelen[r.artikel].item_name,
			eenheid=artikelen[r.artikel].stock_uom,
			per_week=flt(r.per_week, 2),
			verpakkingen=math.ceil(voorstel / per - 1e-9),
			voorstel=math.ceil(voorstel / per - 1e-9) * per,
			product=product,
			producten=keuzes,
		)
		uit.append(r)
	return sorted(uit, key=lambda r: (r.magazijn, r.naam.lower()))


@frappe.whitelist()
def besteladvies(bedrijf: str | None = None, magazijn: str | None = None) -> list[dict]:
	voorraad._vereis(voorraad.KANTOOR)
	return besteladvies_regels(bedrijf, magazijn)


def reken_bestelregel(doc) -> None:
	if flt(doc.aantal) <= 0:
		frappe.throw(_("Het aantal hoort groter dan nul te zijn"))
	per = 1.0
	if doc.product:
		p = frappe.db.get_value("Voorraadproduct", doc.product, ["artikel", "aantal_per_verpakking", "leverancier", "laatste_prijs"], as_dict=True)
		if p.artikel != doc.artikel:
			frappe.throw(_("Product {0} hoort niet bij dit artikel.").format(doc.product))
		per = flt(p.aantal_per_verpakking) or 1
		doc.leverancier = doc.leverancier or p.leverancier
		if not flt(doc.prijs):
			doc.prijs = flt(p.laatste_prijs) / per
	doc.verpakkingen = flt(doc.aantal) / per
	doc.bedrag = flt(doc.aantal) * flt(doc.prijs)


@frappe.whitelist(methods=["POST"])
def zet_op_lijst(artikel: str, magazijn: str, aantal: float | str, product: str | None = None, leverancier: str | None = None, prijs: float | str | None = None, project: str | None = None) -> str:
	"""Zet een regel op de bestellijst. Staat hetzelfde artikel voor hetzelfde magazijn en dezelfde leverancier er al
	open op, dan komt het aantal erbij."""
	voorraad._vereis(BESTELLEN)
	if product and not leverancier:
		leverancier = frappe.db.get_value("Voorraadproduct", product, "leverancier")
	bestaand = frappe.db.get_value("Bestelregel", {"artikel": artikel, "magazijn": magazijn, "status": "Open", "product": product or ("is", "not set"), "leverancier": leverancier or ("is", "not set")}, "name")
	if bestaand:
		doc = frappe.get_doc("Bestelregel", bestaand)
		doc.aantal = flt(doc.aantal) + flt(aantal)
	else:
		doc = frappe.get_doc({"doctype": "Bestelregel", "artikel": artikel, "magazijn": magazijn, "aantal": flt(aantal), "product": product, "leverancier": leverancier, "prijs": flt(prijs), "project": project})
	doc.flags.ignore_permissions = True
	doc.save()
	return doc.name


@frappe.whitelist(methods=["POST"])
def advies_op_lijst(bedrijf: str | None = None, magazijn: str | None = None) -> int:
	"""Het hele besteladvies in één keer op de bestellijst."""
	voorraad._vereis(BESTELLEN)
	aantal = 0
	for r in besteladvies_regels(bedrijf, magazijn):
		p = r.product
		zet_op_lijst(r.artikel, r.magazijn, r.voorstel, p.name if p else None, p.leverancier if p else None, p.prijs_per_eenheid if p else None)
		aantal += 1
	return aantal


@frappe.whitelist()
def bestellijst(bedrijf: str | None = None) -> list[dict]:
	"""De open regels, per bedrijf en leverancier. Zonder leverancier is een regel nog niet te versturen."""
	voorraad._vereis(voorraad.KANTOOR)
	filters = {"status": "Open", **({"bedrijf": bedrijf} if bedrijf else {})}
	groepen: dict[tuple, dict] = {}
	for r in frappe.get_all(
		"Bestelregel", filters=filters, fields=["name", "artikel", "artikelnaam", "product", "leverancier", "magazijn", "bedrijf", "aantal", "eenheid", "verpakkingen", "prijs", "bedrag", "project"], order_by="artikelnaam", limit_page_length=0
	):
		g = groepen.setdefault((r.bedrijf, r.leverancier or ""), {"bedrijf": r.bedrijf, "leverancier": r.leverancier, "regels": [], "bedrag": 0.0})
		g["regels"].append(r)
		g["bedrag"] += flt(r.bedrag)
	return sorted(groepen.values(), key=lambda g: (g["bedrijf"] or "", not g["leverancier"], g["leverancier"] or ""))


def _open_aanvragen(artikel: str, magazijn: str) -> list:
	return frappe.db.sql(
		"""select i.name, i.parent, i.project, i.stock_qty - i.ordered_qty as open from `tabMaterial Request Item` i join `tabMaterial Request` m on m.name = i.parent
		where m.docstatus = 1 and m.material_request_type = 'Purchase' and m.status not in ('Stopped', 'Cancelled') and i.item_code = %s and i.warehouse = %s
		and i.ordered_qty < i.stock_qty order by m.transaction_date, i.idx""",
		(artikel, magazijn),
		as_dict=True,
	)


@frappe.whitelist(methods=["POST"])
def verstuur(leverancier: str, bedrijf: str, boek: int | str = 0) -> dict:
	"""Maak van de open regels van één leverancier één inkooporder. Zonder `boek` blijft die een concept, zodat
	inkoop hem nog kan nalopen en mailen."""
	voorraad._vereis(BESTELLEN)
	regels = frappe.get_all("Bestelregel", filters={"status": "Open", "leverancier": leverancier, "bedrijf": bedrijf}, fields=["name", "artikel", "magazijn", "aantal", "prijs", "project"], order_by="creation", limit_page_length=0)
	if not regels:
		frappe.throw(_("Voor {0} staat er niets open op de bestellijst.").format(leverancier))
	nodig_op = add_days(today(), 7)
	items = []
	for r in regels:
		over = flt(r.aantal)
		basis = {"item_code": r.artikel, "rate": flt(r.prijs), "warehouse": r.magazijn, "project": r.project, "schedule_date": nodig_op}
		# Wat de bouw heeft aangevraagd, hangt aan de bestelling: de aanvrager ziet dat het besteld is.
		for a in _open_aanvragen(r.artikel, r.magazijn):
			if over <= 0:
				break
			deel = min(over, flt(a.open))
			# ERPNext eist dat het project van de bestelregel dat van de aanvraag is.
			items.append({**basis, "qty": deel, "project": a.project, "material_request": a.parent, "material_request_item": a.name})
			over -= deel
		if over > 0:
			items.append({**basis, "qty": over})
	order = frappe.get_doc({"doctype": "Purchase Order", "supplier": leverancier, "company": bedrijf, "schedule_date": nodig_op, "items": items})
	order.flags.ignore_permissions = True
	order.insert()
	if cint(boek) == 1:
		order.submit()
	for r in regels:
		frappe.db.set_value("Bestelregel", r.name, {"status": "Besteld", "inkooporder": order.name})
	return {"inkooporder": order.name, "regels": len(regels), "bedrag": flt(order.grand_total), "geboekt": order.docstatus == 1}


# --- levering ---------------------------------------------------------------------------------------------------


@frappe.whitelist()
def levering_zoek(code: str, magazijn: str | None = None) -> dict:
	"""Bij welke open bestelling hoort wat er net gescand is. Geeft de bestellingen met al hun open regels."""
	voorraad._vereis(voorraad.SCANNEN)
	wat = _wat(code, magazijn)
	artikel = wat["artikel"]["code"]
	magazijnen = _magazijnen()
	plek = ", ".join(["%s"] * len(magazijnen)) or "''"
	orders = [
		r[0]
		for r in frappe.db.sql(
			f"""select distinct p.name from `tabPurchase Order Item` i join `tabPurchase Order` p on p.name = i.parent
			where p.docstatus = 1 and p.status not in ('Closed', 'Completed', 'On Hold') and i.item_code = %s and i.received_qty < i.qty and i.warehouse in ({plek})
			order by (i.warehouse = %s) desc, p.transaction_date""",
			[artikel, *magazijnen, magazijn or ""],
		)
	]
	uit = []
	for naam in orders[:5]:
		order = frappe.db.get_value("Purchase Order", naam, ["name", "supplier_name", "transaction_date"], as_dict=True)
		regels = frappe.db.sql(
			"""select i.name as regel, i.item_code as artikel, i.item_name as naam, i.qty as besteld, i.received_qty as ontvangen, i.qty - i.received_qty as open, i.stock_uom as eenheid, i.warehouse as magazijn
			from `tabPurchase Order Item` i where i.parent = %s and i.received_qty < i.qty order by i.idx""",
			naam,
			as_dict=True,
		)
		uit.append({"inkooporder": order.name, "leverancier": order.supplier_name, "datum": order.transaction_date, "regels": regels})
	return {"naam": _naam(wat), "artikel": artikel, "bestellingen": uit}


@frappe.whitelist(methods=["POST"])
def levering_boek(inkooporder: str, regels: str | list) -> dict:
	"""Neem een levering aan: per regel van de bestelling het ontvangen aantal. Wat niet is afgevinkt, blijft open."""
	voorraad._vereis(voorraad.SCANNEN)
	from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_receipt

	gekregen = {r["regel"]: flt(r.get("aantal")) for r in (json.loads(regels) if isinstance(regels, str) else regels)}
	if not any(v > 0 for v in gekregen.values()):
		frappe.throw(_("Vink aan wat er is binnengekomen."))
	if frappe.db.get_value("Purchase Order", inkooporder, "docstatus") != 1:
		frappe.throw(_("Bestelling {0} staat niet open.").format(inkooporder))
	ontvangst = make_purchase_receipt(inkooporder)
	verschil = []
	houd = []
	for item in ontvangst.items:
		aantal = gekregen.get(item.purchase_order_item, 0)
		if flt(aantal) != flt(item.qty):
			verschil.append({"naam": item.item_name, "besteld": flt(item.qty), "ontvangen": flt(aantal)})
		if aantal > 0:
			item.qty = item.received_qty = aantal
			item.stock_qty = aantal * (flt(item.conversion_factor) or 1)
			houd.append(item)
	ontvangst.set("items", houd)
	ontvangst.flags.ignore_permissions = True
	ontvangst.insert()
	melding = None
	frappe.db.savepoint("levering_boeken")
	try:
		ontvangst.submit()
	except Exception as fout:
		# De pallet staat er: de ontvangst blijft als concept staan en kantoor boekt hem.
		frappe.db.rollback(save_point="levering_boeken")
		frappe.clear_messages()
		melding = _("Niet geboekt: {0} Kantoor kijkt ernaar.").format(str(fout)[:140])
		frappe.db.set_value("Purchase Receipt", ontvangst.name, "docstatus", 0, update_modified=False)
	return {"ontvangst": ontvangst.name, "geboekt": melding is None, "melding": melding, "verschil": verschil, "regels": len(houd)}


# --- telronde ---------------------------------------------------------------------------------------------------


def reken_telronde(doc) -> None:
	if doc.is_new() and frappe.db.exists("Telronde", {"magazijn": doc.magazijn, "status": "Open"}):
		frappe.throw(_("Van magazijn {0} loopt al een telronde.").format(doc.magazijn))
	if not doc.is_new() and not doc.flags.stap and frappe.db.get_value("Telronde", doc.name, "status") != "Open":
		frappe.throw(_("Deze telronde is afgesloten."))
	gezien = set()
	for r in doc.get("regels") or []:
		if (r.artikel, r.magazijn) in gezien:
			frappe.throw(_("Regel {0}: dit artikel staat voor dit magazijn al in de telronde.").format(r.idx))
		gezien.add((r.artikel, r.magazijn))
		if flt(r.geteld) and not r.is_geteld:
			r.is_geteld = 1
		if not flt(r.prijs):
			r.prijs = voorraad._prijs(r.artikel, r.magazijn)
		r.verschil = flt(r.geteld) - flt(r.verwacht) if r.is_geteld else 0
		r.verschil_waarde = r.verschil * flt(r.prijs)
	regels = doc.get("regels") or []
	doc.te_tellen = len(regels)
	doc.aantal_geteld = sum(1 for r in regels if r.is_geteld)
	doc.verschillen = sum(1 for r in regels if r.is_geteld and r.verschil)
	doc.verschil_waarde = sum(r.verschil_waarde for r in regels)


@frappe.whitelist(methods=["POST"])
def tel_start(magazijn: str, omschrijving: str | None = None) -> str:
	"""Begin een telronde: een regel voor alles wat er volgens de voorraad ligt. Wat er ligt en niet in de voorraad
	staat, komt erbij zodra iemand het telt."""
	voorraad._vereis(voorraad.KANTOOR)
	bedrijf = frappe.db.get_value("Warehouse", magazijn, "company")
	if not bedrijf:
		frappe.throw(_("Kies eerst een magazijn"))
	voorraad._vereis_bedrijf(bedrijf)
	magazijnen = _magazijnen(bedrijf, onder=magazijn)
	doc = frappe.get_doc({"doctype": "Telronde", "magazijn": magazijn, "omschrijving": omschrijving})
	for b in frappe.get_all("Bin", filters={"warehouse": ("in", magazijnen or [""]), "actual_qty": ("!=", 0)}, fields=["item_code", "warehouse", "actual_qty", "valuation_rate"], order_by="warehouse, item_code", limit_page_length=0):
		doc.append("regels", {"artikel": b.item_code, "magazijn": b.warehouse, "verwacht": flt(b.actual_qty), "prijs": flt(b.valuation_rate)})
	doc.flags.ignore_permissions = True
	doc.insert()
	return doc.name


def open_telrondes() -> list[dict]:
	"""De lopende telrondes met de magazijnen waar ze over gaan, voor de scanner."""
	uit = []
	for t in frappe.get_all("Telronde", filters={"status": "Open"}, fields=["name", "magazijn", "bedrijf", "omschrijving", "te_tellen", "aantal_geteld"]):
		t.magazijnen = _magazijnen(t.bedrijf, onder=t.magazijn)
		uit.append(t)
	return uit


def _stand(doc) -> dict:
	return {"telronde": doc.name, "te_tellen": doc.te_tellen, "geteld": doc.aantal_geteld, "verschillen": doc.verschillen}


@frappe.whitelist(methods=["POST"])
def tel(telronde: str, code: str, aantal: float | str, magazijn: str, los: int | str = 0, erbij: int | str = 0) -> dict:
	"""Tel een artikel in een magazijn. Met `erbij` komt het aantal bij wat een collega al telde (een tweede schap)."""
	voorraad._vereis(voorraad.SCANNEN)
	doc = frappe.get_doc("Telronde", telronde)
	if doc.status != "Open":
		frappe.throw(_("Deze telronde is afgesloten."))
	if magazijn not in _magazijnen(doc.bedrijf, onder=doc.magazijn):
		frappe.throw(_("Magazijn {0} hoort niet bij deze telronde.").format(magazijn))
	wat = _wat(code, magazijn)
	artikel = wat["artikel"]["code"]
	aantal = flt(aantal)
	if aantal < 0:
		frappe.throw(_("Het aantal kan niet negatief zijn"))
	hoeveel = aantal if cint(los) == 1 else aantal * wat["per_verpakking"]
	regel = next((r for r in doc.regels if r.artikel == artikel and r.magazijn == magazijn), None)
	if not regel:
		regel = doc.append("regels", {"artikel": artikel, "magazijn": magazijn, "verwacht": flt(wat["ligt"])})
	al = flt(regel.geteld) if regel.is_geteld else 0
	regel.geteld = al + hoeveel if cint(erbij) == 1 else hoeveel
	regel.is_geteld = 1
	regel.geteld_door, regel.geteld_op = frappe.session.user, now_datetime()
	doc.flags.ignore_permissions = True
	doc.save()
	return {**_stand(doc), "naam": _naam(wat), "geteld_nu": regel.geteld, "eenheid": wat["artikel"]["eenheid"], "al_geteld": al, "verwacht": flt(regel.verwacht)}


@frappe.whitelist()
def tel_stand(telronde: str) -> dict:
	voorraad._vereis(voorraad.SCANNEN | voorraad.KANTOOR)
	doc = frappe.get_doc("Telronde", telronde)
	return {**_stand(doc), "status": doc.status, "regels": [{k: r.get(k) for k in ("artikel", "artikelnaam", "magazijn", "verwacht", "geteld", "is_geteld", "verschil", "geteld_door")} for r in doc.regels]}


def _voorraadtelling(bedrijf: str, regels: list[dict]) -> str | None:
	"""Boek aantallen (en prijzen) als voorraadtelling van ERPNext. Regels die niets veranderen, blijven eruit."""
	if not regels:
		return None
	b = frappe.get_cached_value("Company", bedrijf, ["stock_adjustment_account", "cost_center"], as_dict=True)
	doc = frappe.get_doc({"doctype": "Stock Reconciliation", "purpose": "Stock Reconciliation", "company": bedrijf, "expense_account": b.stock_adjustment_account, "cost_center": b.cost_center, "items": regels})
	doc.flags.ignore_permissions = True
	doc.insert()
	doc.submit()
	return doc.name


@frappe.whitelist(methods=["POST"])
def tel_keur_goed(telronde: str) -> dict:
	"""Keur de telling goed: wat geteld is en afwijkt van de voorraad van nu, wordt geboekt. Wat niet geteld is,
	blijft zoals het was."""
	voorraad._vereis(voorraad.BEHEREN)
	doc = frappe.get_doc("Telronde", telronde)
	if doc.status != "Open":
		frappe.throw(_("Deze telronde is afgesloten."))
	regels = []
	for r in doc.regels:
		if not r.is_geteld:
			continue
		nu = frappe.db.get_value("Bin", {"item_code": r.artikel, "warehouse": r.magazijn}, ["actual_qty", "valuation_rate"], as_dict=True) or frappe._dict()
		if flt(nu.actual_qty) == flt(r.geteld):
			continue
		prijs = flt(nu.valuation_rate) or voorraad._prijs(r.artikel, r.magazijn)
		# Zonder prijs: een ongewaardeerde partij. Die wordt geboekt en meldt zich bij de beheerder.
		regels.append({"item_code": r.artikel, "warehouse": r.magazijn, "qty": flt(r.geteld), "valuation_rate": prijs, "allow_zero_valuation_rate": 0 if prijs else 1})
	telling = _voorraadtelling(doc.bedrijf, regels)
	doc.update({"status": "Goedgekeurd", "goedgekeurd_door": frappe.session.user, "goedgekeurd_op": now_datetime(), "voorraadtelling": telling})
	doc.flags.stap = doc.flags.ignore_permissions = True
	doc.save()
	return {"telronde": doc.name, "geboekt": len(regels), "voorraadtelling": telling, "verschil_waarde": doc.verschil_waarde}


@frappe.whitelist(methods=["POST"])
def tel_vervalt(telronde: str) -> str:
	voorraad._vereis(voorraad.BEHEREN)
	doc = frappe.get_doc("Telronde", telronde)
	if doc.status != "Open":
		frappe.throw(_("Deze telronde is afgesloten."))
	doc.status = "Vervallen"
	doc.flags.stap = doc.flags.ignore_permissions = True
	doc.save()
	return doc.status


@frappe.whitelist()
def teladvies(bedrijf: str | None = None, aantal: int | str = 40) -> list[dict]:
	"""Wat aan de beurt is om te tellen: eerst wat nog nooit geteld is en veel beweegt, dan wat het langst geleden is."""
	voorraad._vereis(voorraad.KANTOOR)
	magazijnen = _magazijnen(bedrijf)
	if not magazijnen:
		return []
	plek = ", ".join(["%s"] * len(magazijnen))
	rijen = frappe.db.sql(
		f"""select b.item_code as artikel, i.item_name as naam, b.warehouse as magazijn, b.actual_qty as ligt, b.stock_value as waarde,
		(select max(r.geteld_op) from `tabTelregel` r join `tabTelronde` t on t.name = r.parent
			where r.artikel = b.item_code and r.magazijn = b.warehouse and r.is_geteld = 1 and t.status = 'Goedgekeurd') as laatst_geteld
		from `tabBin` b join `tabItem` i on i.name = b.item_code where b.actual_qty != 0 and b.warehouse in ({plek})""",
		magazijnen,
		as_dict=True,
	)
	beweegt = {
		(r[0], r[1]): r[2]
		for r in frappe.db.sql(
			f"select item_code, warehouse, count(*) from `tabStock Ledger Entry` where is_cancelled = 0 and posting_date >= %s and warehouse in ({plek}) group by item_code, warehouse",
			[add_days(today(), -30), *magazijnen],
		)
	}
	for r in rijen:
		r.mutaties = beweegt.get((r.artikel, r.magazijn), 0)
		r.waarom = _("Nog nooit geteld") if not r.laatst_geteld else _("Laatst geteld op {0}").format(frappe.utils.formatdate(r.laatst_geteld))
	rijen.sort(key=lambda r: (bool(r.laatst_geteld), str(r.laatst_geteld or ""), -r.mutaties, -flt(r.waarde)))
	return rijen[: cint(aantal) or 40]


@frappe.whitelist()
def ongewaardeerd(bedrijf: str | None = None) -> list[dict]:
	"""Wat er ligt zonder prijs: het telt niet mee in de waarde van de voorraad tot de beheerder een prijs geeft."""
	voorraad._vereis(voorraad.KANTOOR)
	rijen = frappe.get_all(
		"Bin", filters={"warehouse": ("in", _magazijnen(bedrijf) or [""]), "actual_qty": (">", 0), "valuation_rate": 0}, fields=["item_code as artikel", "warehouse as magazijn", "actual_qty as ligt", "stock_uom as eenheid"], limit_page_length=0
	)
	namen = dict(frappe.get_all("Item", filters={"name": ("in", [r.artikel for r in rijen] or [""])}, fields=["name", "item_name"], as_list=True))
	for r in rijen:
		r.naam = namen.get(r.artikel)
	return rijen


@frappe.whitelist(methods=["POST"])
def geef_prijs(artikel: str, magazijn: str, prijs: float | str) -> str:
	"""Geef een partij zonder prijs een prijs per eenheid; het aantal blijft gelijk."""
	voorraad._vereis(voorraad.BEHEREN)
	if flt(prijs) <= 0:
		frappe.throw(_("Geef een prijs groter dan nul."))
	ligt = flt(frappe.db.get_value("Bin", {"item_code": artikel, "warehouse": magazijn}, "actual_qty"))
	if ligt <= 0:
		frappe.throw(_("Van dit artikel ligt er niets in dit magazijn."))
	return _voorraadtelling(frappe.db.get_value("Warehouse", magazijn, "company"), [{"item_code": artikel, "warehouse": magazijn, "qty": ligt, "valuation_rate": flt(prijs)}])


# --- verplaatsen ------------------------------------------------------------------------------------------------


@frappe.whitelist(methods=["POST"])
def verplaats(code: str, aantal: float | str = 1, van: str | None = None, naar: str | None = None, los: int | str = 0) -> dict:
	"""Verplaats van het ene magazijn naar het andere, binnen één bedrijf."""
	voorraad._vereis(voorraad.SCANNEN)
	wat = _wat(code, van)
	bedrijf = _bedrijf_van(van)
	if not naar or naar == van or frappe.db.get_value("Warehouse", {"name": naar, "is_group": 0, "disabled": 0}, "company") != bedrijf:
		frappe.throw(_("Kies een ander magazijn van hetzelfde bedrijf om naartoe te verplaatsen."))
	hoeveel = _hoeveel(wat, aantal, los)
	se = frappe.get_doc(
		{
			"doctype": "Stock Entry",
			"stock_entry_type": "Material Transfer",
			"purpose": "Material Transfer",
			"company": bedrijf,
			"xyz_uit_scanner": 1,
			"remarks": _("Verplaatst met de scanner: {0}").format(_naam(wat)),
			"items": [{"item_code": wat["artikel"]["code"], "qty": hoeveel, "s_warehouse": van, "t_warehouse": naar}],
		}
	)
	se.flags.ignore_permissions = True
	se.insert()
	melding = voorraad._boek(se)
	return {"geboekt": melding is None, "melding": melding, "boeking": se.name, "naam": _naam(wat), "aantal": hoeveel, "eenheid": wat["artikel"]["eenheid"], "ligt": voorraad._ligt(wat["artikel"]["code"], van)}


# --- verbruik tegen budget --------------------------------------------------------------------------------------


def verbruik_regels(project: str | None = None, bedrijf: str | None = None, tot=None) -> list[frappe._dict]:
	"""Wat er uit het magazijn op een project is geboekt, per project en artikelgroep. Teruggelegd gaat eraf."""
	waar, waarden = "", []
	if project:
		waar += " and coalesce(nullif(d.project, ''), se.project) = %s"
		waarden.append(project)
	if bedrijf:
		waar += " and se.company = %s"
		waarden.append(bedrijf)
	if tot:
		waar += " and se.posting_date <= %s"
		waarden.append(getdate(tot))
	return frappe.db.sql(
		f"""select coalesce(nullif(d.project, ''), se.project) as project, i.item_group as groep,
		sum(case when se.purpose = 'Material Issue' then d.amount else -d.amount end) as bedrag
		from `tabStock Entry Detail` d join `tabStock Entry` se on se.name = d.parent join `tabItem` i on i.name = d.item_code
		where se.docstatus = 1 and se.purpose in ('Material Issue', 'Material Receipt') and coalesce(nullif(d.project, ''), se.project) is not null{waar}
		group by 1, 2""",
		waarden,
		as_dict=True,
	)


@frappe.whitelist()
def verbruik(project: str | None = None, bedrijf: str | None = None) -> list[dict]:
	"""Per project het verbruik uit het magazijn naast het materiaalbudget van de laatste stand van de projectbewaking."""
	voorraad._vereis(voorraad.KANTOOR)
	projecten: dict[str, dict] = {}
	for r in verbruik_regels(project, bedrijf):
		p = projecten.setdefault(r.project, {"project": r.project, "verbruik": 0.0, "groepen": []})
		p["verbruik"] += flt(r.bedrag)
		p["groepen"].append({"groep": r.groep, "bedrag": flt(r.bedrag)})
	namen = dict(frappe.get_all("Project", filters={"name": ("in", list(projecten) or [""])}, fields=["name", "project_name"], as_list=True))
	for naam, p in projecten.items():
		p["naam"] = namen.get(naam)
		stand = frappe.get_all("Projectbewaking", filters={"project": naam}, pluck="name", order_by="peildatum desc, creation desc", limit=1)
		budget = frappe.db.get_value("Projectbewaking Regel", {"parent": stand[0], "kostensoort": "Materiaal"}, "budget") if stand else None
		p["budget"] = flt(budget) if budget is not None else None
		p["over"] = p["budget"] - p["verbruik"] if p["budget"] else None
		p["groepen"].sort(key=lambda g: -g["bedrag"])
	return sorted(projecten.values(), key=lambda p: -p["verbruik"])


# --- prijslijst van een leverancier -----------------------------------------------------------------------------

# Hoe een kolom in het bestand van een groothandel kan heten.
KOLOMMEN = {
	"artikelnummer": ("artikelnummer", "artikelnr", "artikel", "art.nr", "art.nr.", "artnr", "sku", "bestelnummer", "item", "leveranciersartikelnummer"),
	"omschrijving": ("omschrijving", "naam", "productnaam", "description", "artikelomschrijving"),
	"ean": ("ean", "ean-code", "eancode", "gtin", "barcode", "streepjescode"),
	"prijs": ("prijs", "nettoprijs", "netto", "inkoopprijs", "price", "prijs per verpakking", "brutoprijs"),
	"per": ("aantal per verpakking", "inhoud", "verpakkingseenheid", "ve", "aantal", "per"),
	"verpakking": ("verpakking", "eenheid", "unit"),
	"merk": ("merk", "brand", "fabrikant"),
}


def _bedrag(tekst) -> float:
	"""Een prijs uit een bestand: 12,50 of 12.50 of 1.234,56."""
	tekst = re.sub(r"[^0-9,.\-]", "", str(tekst or ""))
	if "," in tekst and "." in tekst:
		tekst = tekst.replace(".", "").replace(",", ".") if tekst.rfind(",") > tekst.rfind(".") else tekst.replace(",", "")
	else:
		tekst = tekst.replace(",", ".")
	try:
		return float(tekst)
	except ValueError:
		return 0.0


def _rijen(naam: str, inhoud: bytes) -> list[list]:
	if naam.lower().endswith((".xlsx", ".xlsm")):
		from frappe.utils.xlsxutils import read_xlsx_file_from_attached_file

		return [list(r) for r in read_xlsx_file_from_attached_file(fcontent=inhoud)]
	try:
		tekst = inhoud.decode("utf-8-sig")
	except UnicodeDecodeError:
		tekst = inhoud.decode("latin-1")
	eerste = tekst.splitlines()[0] if tekst.strip() else ""
	scheiding = max(";\t,", key=eerste.count)
	return [r for r in csv.reader(io.StringIO(tekst), delimiter=scheiding) if any(c.strip() for c in r)]


def lees_rijen(leverancier: str, rijen: list[list], proef: bool = True, nieuwe_artikelen: bool = False) -> dict:
	"""Werk de producten van een leverancier bij uit de rijen van zijn prijslijst. De eerste rij is de kop. De prijs
	is die van een verpakking. Een regel die bij geen product hoort, wordt gemeld; alleen met `nieuwe_artikelen`
	wordt er een artikel en een product voor gemaakt."""
	if not rijen:
		frappe.throw(_("Het bestand is leeg."))
	kop = [str(c or "").strip().lower() for c in rijen[0]]
	kolom = {veld: next((kop.index(n) for n in namen if n in kop), None) for veld, namen in KOLOMMEN.items()}
	if kolom["prijs"] is None or (kolom["ean"] is None and kolom["artikelnummer"] is None):
		frappe.throw(_("In het bestand ontbreekt een kolom met de prijs, of een kolom met de EAN-code of het artikelnummer. De eerste regel hoort de kolomnamen te bevatten."))

	def cel(rij, veld):
		n = kolom[veld]
		return str(rij[n]).strip() if n is not None and n < len(rij) and rij[n] is not None else ""

	uit = {"regels": 0, "bijgewerkt": 0, "ongewijzigd": 0, "nieuw": 0, "onbekend": 0, "zonder_prijs": 0, "voorbeeld": [], "onbekende": []}
	for rij in rijen[1:]:
		uit["regels"] += 1
		ean, nummer, prijs = voorraad.schoon(cel(rij, "ean")), cel(rij, "artikelnummer"), _bedrag(cel(rij, "prijs"))
		if prijs <= 0:
			uit["zonder_prijs"] += 1
			continue
		product = (ean and frappe.db.get_value("Voorraadproduct", {"ean": ean}, "name")) or (nummer and frappe.db.get_value("Voorraadproduct", {"leverancier": leverancier, "artikelnummer_leverancier": nummer}, "name"))
		naam = cel(rij, "omschrijving") or nummer or ean
		if not product:
			if not nieuwe_artikelen:
				uit["onbekend"] += 1
				if len(uit["onbekende"]) < 20:
					uit["onbekende"].append({"naam": naam, "ean": ean, "artikelnummer": nummer, "prijs": prijs})
				continue
			uit["nieuw"] += 1
			if not proef:
				per = _bedrag(cel(rij, "per")) or 1
				artikel = voorraad._nieuw_artikel(naam, None)
				frappe.get_doc(
					{"doctype": "Voorraadproduct", "productnaam": naam, "artikel": artikel, "ean": ean if voorraad.ean_klopt(ean) else None, "merk": cel(rij, "merk"), "verpakking": cel(rij, "verpakking"), "aantal_per_verpakking": per, "leverancier": leverancier, "artikelnummer_leverancier": nummer, "laatste_prijs": prijs, "laatste_prijs_op": today()}
				).insert(ignore_permissions=True)
			continue
		oud = frappe.db.get_value("Voorraadproduct", product, ["productnaam", "laatste_prijs", "leverancier", "artikelnummer_leverancier"], as_dict=True)
		if flt(oud.laatste_prijs, 4) == flt(prijs, 4) and oud.leverancier:
			uit["ongewijzigd"] += 1
			continue
		uit["bijgewerkt"] += 1
		if len(uit["voorbeeld"]) < 20:
			uit["voorbeeld"].append({"naam": oud.productnaam, "was": flt(oud.laatste_prijs), "wordt": prijs})
		if not proef:
			frappe.db.set_value("Voorraadproduct", product, {"laatste_prijs": prijs, "laatste_prijs_op": today(), "leverancier": oud.leverancier or leverancier, "artikelnummer_leverancier": oud.artikelnummer_leverancier or nummer})
	uit["proef"] = proef
	return uit


@frappe.whitelist(methods=["POST"])
def lees_prijslijst(leverancier: str, bestand: str, proef: int | str = 1, nieuwe_artikelen: int | str = 0) -> dict:
	"""Lees de prijslijst (csv of Excel) die als bestand bij de leverancier hangt. Eerst op proef: dan verandert er
	niets en zie je wat er zou gebeuren."""
	voorraad._vereis(BESTELLEN)
	if not frappe.db.exists("Supplier", leverancier):
		frappe.throw(_("Leverancier {0} bestaat niet").format(leverancier))
	doc = frappe.get_doc("File", {"file_url": bestand})
	doc.check_permission("read")
	inhoud = doc.get_content()
	return lees_rijen(leverancier, _rijen(doc.file_name or bestand, inhoud if isinstance(inhoud, bytes) else inhoud.encode()), proef=cint(proef) == 1, nieuwe_artikelen=cint(nieuwe_artikelen) == 1)
