"""Handel: verkopen over de balie, afhalen en bezorgen, zaagwerk op maat en prijslijsten per klantgroep.

Voor de houthandel en de bouwmaterialenhandel. De verkoop zelf is die van ERPNext (`Sales Order`, `Delivery Note`,
prijslijsten); deze module voegt toe wat de balie en de werkplaats nodig hebben:

- **Afhalen of bezorgen** op de verkooporder, met een dagdeel en een leverinstructie. `dagoverzicht` geeft per dag wat
  er klaar moet staan en wat er de deur uit moet; `zet_klaar` vinkt een order af als hij klaarstaat en `geef_mee`
  maakt de pakbon als de klant hem meeneemt of de wagen hem heeft afgeleverd.
- **Zaagwerk op maat**: op een orderregel de maat, het aantal stukken en het aantal zaagsneden. De zaagkosten komen
  vanzelf als regel op de order (per snede, uit de Bedrijfsinstellingen); `zaagstaat` is de lijst voor de zagerij.
- **Bezorgkosten** komen vanzelf op een order die bezorgd wordt, tot het bedrag waarboven bezorgen gratis is.
- **Prijslijsten per klantgroep** zijn van ERPNext zelf: een klantgroep heeft een standaardprijslijst. De module
  `handel` zet de gangbare klantgroepen en hun prijslijsten.

De kostenregels komen er alleen op als het artikel ervoor in de Bedrijfsinstellingen staat (tabblad Voorraad).
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, now_datetime, today

MODULE = "handel"
BALIE = {"Sales User", "Sales Manager", "Stock User", "Stock Manager", "Magazijnmedewerker", "System Manager"}

VELDEN = {
	"Sales Order": [
		{"fieldname": "xyz_levering", "fieldtype": "Select", "label": "Afhalen of bezorgen", "options": "\nAfhalen\nBezorgen", "insert_after": "delivery_date", "in_standard_filter": 1, "allow_on_submit": 1},
		{"fieldname": "xyz_dagdeel", "fieldtype": "Select", "label": "Dagdeel", "options": "\nOchtend\nMiddag", "insert_after": "xyz_levering", "depends_on": "xyz_levering", "allow_on_submit": 1},
		{"fieldname": "xyz_leverinstructie", "fieldtype": "Small Text", "label": "Leverinstructie", "insert_after": "xyz_dagdeel", "depends_on": "xyz_levering", "allow_on_submit": 1, "description": "Voor de chauffeur of de balie: waar het moet staan, wie het ophaalt."},
		{"fieldname": "xyz_klaargezet", "fieldtype": "Check", "label": "Staat klaar", "insert_after": "xyz_leverinstructie", "read_only": 1, "allow_on_submit": 1, "no_copy": 1, "depends_on": "xyz_levering"},
		{"fieldname": "xyz_klaargezet_op", "fieldtype": "Datetime", "label": "Klaargezet op", "insert_after": "xyz_klaargezet", "read_only": 1, "allow_on_submit": 1, "no_copy": 1, "depends_on": "xyz_klaargezet"},
	],
	"Sales Order Item": [
		{"fieldname": "xyz_sectie_zaagwerk", "fieldtype": "Section Break", "label": "Zaagwerk op maat", "insert_after": "description", "collapsible": 1},
		{"fieldname": "xyz_zaaglengte", "fieldtype": "Int", "label": "Lengte (mm)", "insert_after": "xyz_sectie_zaagwerk"},
		{"fieldname": "xyz_zaagbreedte", "fieldtype": "Int", "label": "Breedte (mm)", "insert_after": "xyz_zaaglengte", "description": "Leeg bij hout op lengte."},
		{"fieldname": "xyz_zaagstuks", "fieldtype": "Int", "label": "Aantal stukken", "insert_after": "xyz_zaagbreedte"},
		{"fieldname": "xyz_zaagsneden", "fieldtype": "Int", "label": "Zaagsneden", "insert_after": "xyz_zaagstuks", "description": "Leeg: één snede per stuk, twee als er ook een breedte is."},
	],
}


def na_migratie() -> None:
	if "erpnext" in frappe.get_installed_apps():
		from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

		create_custom_fields(VELDEN, update=True)


def _vereis_balie() -> None:
	if frappe.session.user == "Guest" or not BALIE & set(frappe.get_roles()):
		frappe.throw(_("Je mag dit niet aan de balie."), frappe.PermissionError)


# --- de order ---------------------------------------------------------------------------------------------------


def _kostenregel(doc, artikel: str | None, aantal: float, prijs: float) -> None:
	"""Zet, werk bij of verwijder de regel van een kostenartikel. Zonder artikel in de instellingen gebeurt er niets."""
	if not artikel:
		return
	bestaand = [i for i in doc.items if i.item_code == artikel]
	if aantal <= 0 or prijs <= 0:
		for regel in bestaand:
			doc.remove(regel)
		return
	if bestaand:
		bestaand[0].qty, bestaand[0].rate = aantal, prijs
		for regel in bestaand[1:]:
			doc.remove(regel)
	else:
		doc.append("items", {"item_code": artikel, "qty": aantal, "rate": prijs, "delivery_date": doc.delivery_date})


def order(doc, method=None) -> None:
	"""Vóór het opslaan van een verkooporder: de zaagsneden per regel, de zaagkosten en de bezorgkosten."""
	if doc.docstatus != 0 or not frappe.db.has_column("Sales Order Item", "xyz_zaagsneden"):
		return
	inst = frappe.db.get_value("Bedrijfsinstellingen", doc.company, ["zaagkosten_per_snede", "zaagkosten_artikel", "bezorgkosten", "bezorgkosten_artikel", "gratis_bezorgen_vanaf"], as_dict=True)
	if not inst:
		return
	kosten = {inst.zaagkosten_artikel, inst.bezorgkosten_artikel} - {None}
	sneden, netto = 0, 0.0
	for i in doc.items:
		if i.item_code in kosten:
			continue
		if cint(i.xyz_zaagstuks) and not cint(i.xyz_zaagsneden):
			i.xyz_zaagsneden = cint(i.xyz_zaagstuks) * (2 if cint(i.xyz_zaaglengte) and cint(i.xyz_zaagbreedte) else 1)
		sneden += cint(i.xyz_zaagsneden)
		netto += flt(i.qty) * flt(i.rate)
	_kostenregel(doc, inst.zaagkosten_artikel, sneden, flt(inst.zaagkosten_per_snede))
	bezorgen = doc.get("xyz_levering") == "Bezorgen" and (not flt(inst.gratis_bezorgen_vanaf) or netto < flt(inst.gratis_bezorgen_vanaf))
	_kostenregel(doc, inst.bezorgkosten_artikel, 1 if bezorgen else 0, flt(inst.bezorgkosten))
	for idx, regel in enumerate(doc.items, start=1):
		regel.idx = idx


# --- de balie ---------------------------------------------------------------------------------------------------


@frappe.whitelist()
def dagoverzicht(datum: str | None = None, bedrijf: str | None = None) -> dict:
	"""Wat er op een dag afgehaald of bezorgd wordt, en wat van eerder is blijven liggen."""
	_vereis_balie()
	dag = getdate(datum or today())
	filters = {"docstatus": 1, "xyz_levering": ("in", ("Afhalen", "Bezorgen")), "delivery_date": ("<=", dag), "status": ("not in", ("Completed", "Closed")), "per_delivered": ("<", 100)}
	if bedrijf:
		filters["company"] = bedrijf
	orders = frappe.get_list(
		"Sales Order",
		filters=filters,
		fields=["name", "customer_name", "company", "delivery_date", "xyz_levering", "xyz_dagdeel", "xyz_klaargezet", "xyz_leverinstructie", "grand_total", "address_display", "shipping_address"],
		order_by="delivery_date, xyz_dagdeel desc, name",
		limit_page_length=0,
	)
	namen = [o.name for o in orders]
	regels = dict(frappe.db.sql("select parent, count(*) from `tabSales Order Item` where parent in %s group by parent", [namen or [""]]))
	zaag = dict(frappe.db.sql("select parent, count(*) from `tabSales Order Item` where parent in %s and coalesce(xyz_zaagsneden, 0) > 0 group by parent", [namen or [""]]))
	uit = {"datum": str(dag), "afhalen": [], "bezorgen": []}
	for o in orders:
		o.regels, o.zaagregels, o.te_laat = regels.get(o.name, 0), zaag.get(o.name, 0), getdate(o.delivery_date) < dag
		o.adres = frappe.utils.strip_html((o.shipping_address or o.address_display or "").replace("<br>", ", ")).strip(", ")
		uit["afhalen" if o.xyz_levering == "Afhalen" else "bezorgen"].append(o)
	return uit


@frappe.whitelist(methods=["POST"])
def zet_klaar(order: str, klaar: int | str = 1) -> bool:
	"""De order staat klaar (of toch nog niet)."""
	_vereis_balie()
	if frappe.db.get_value("Sales Order", order, "docstatus") != 1:
		frappe.throw(_("Order {0} is niet bevestigd.").format(order))
	aan = cint(klaar) == 1
	frappe.db.set_value("Sales Order", order, {"xyz_klaargezet": 1 if aan else 0, "xyz_klaargezet_op": now_datetime() if aan else None})
	return aan


@frappe.whitelist(methods=["POST"])
def geef_mee(order: str) -> dict:
	"""De klant neemt het mee, of de wagen heeft het afgeleverd: de pakbon van wat nog niet geleverd was."""
	_vereis_balie()
	from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note

	if frappe.db.get_value("Sales Order", order, "docstatus") != 1:
		frappe.throw(_("Order {0} is niet bevestigd.").format(order))
	pakbon = make_delivery_note(order)
	if not pakbon.get("items"):
		frappe.throw(_("Van order {0} is alles al geleverd.").format(order))
	pakbon.flags.ignore_permissions = True
	pakbon.insert()
	melding = None
	frappe.db.savepoint("handel_pakbon")
	try:
		pakbon.submit()
	except Exception as fout:
		# De klant staat aan de balie: de pakbon blijft als concept staan en kantoor boekt hem.
		frappe.db.rollback(save_point="handel_pakbon")
		frappe.clear_messages()
		melding = _("De pakbon staat als concept: {0}").format(str(fout)[:140])
		frappe.db.set_value("Delivery Note", pakbon.name, "docstatus", 0, update_modified=False)
	return {"pakbon": pakbon.name, "geboekt": melding is None, "melding": melding}


@frappe.whitelist()
def zaagstaat(order: str | None = None, datum: str | None = None, bedrijf: str | None = None) -> list[dict]:
	"""De lijst voor de zagerij: van één order, of van alles wat tot en met een dag geleverd moet worden."""
	_vereis_balie()
	waar, waarden = "", []
	if order:
		waar += " and o.name = %s"
		waarden.append(order)
	else:
		waar += " and o.delivery_date <= %s and o.per_delivered < 100 and o.status not in ('Completed', 'Closed')"
		waarden.append(getdate(datum or today()))
	if bedrijf:
		waar += " and o.company = %s"
		waarden.append(bedrijf)
	return frappe.db.sql(
		f"""select o.name as `order`, o.customer_name as klant, o.delivery_date as datum, o.xyz_levering as levering, i.item_code as artikel, i.item_name as naam,
		i.qty as aantal, i.uom as eenheid, i.xyz_zaaglengte as lengte, i.xyz_zaagbreedte as breedte, i.xyz_zaagstuks as stuks, i.xyz_zaagsneden as sneden
		from `tabSales Order Item` i join `tabSales Order` o on o.name = i.parent
		where o.docstatus = 1 and coalesce(i.xyz_zaagsneden, 0) > 0{waar} order by o.delivery_date, o.name, i.idx""",
		waarden,
		as_dict=True,
	)
