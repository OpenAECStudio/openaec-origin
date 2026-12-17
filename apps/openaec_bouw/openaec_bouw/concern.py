"""Concern: onderlinge facturen tussen de bedrijven van een groep, en de cijfers van de groep als geheel.

Een groep is de boom van bedrijven in ERPNext (`Company.parent_company`). Wat ERPNext daar zelf voor heeft, blijft
de basis: de interne klant en de interne leverancier die een bedrijf uit de groep voorstellen, de verwijzing tussen
een verkoopfactuur en haar tegenfactuur (`inter_company_invoice_reference`), en het rapport Consolidated Financial
Statement. Deze module voegt toe wat daartussen ontbreekt:

- `richt_in` maakt voor elk bedrijf van de groep de interne klant en leverancier, toegestaan bij de andere bedrijven.
- **De tegenfactuur.** Een geboekte verkoopfactuur aan een bedrijf uit de groep zet bij dat bedrijf de inkoopfactuur
  klaar als concept (`tegenfactuur`), met dezelfde regels en bedragen. Boeken doet de administratie van dat bedrijf
  zelf. Per bedrijf uit te zetten in de Bedrijfsinstellingen.
- **Onderlinge posities** (`onderling`): per paar bedrijven wat het ene heeft gefactureerd en het andere heeft
  geboekt, wat er nog openstaat, en welke tegenfacturen ontbreken of nog concept zijn. Een verschil betekent dat de
  twee administraties niet op elkaar aansluiten.
- **Consolidatie** (`consolidatie`): omzet, kosten, resultaat en balanstotalen per bedrijf, opgeteld, met de
  onderlinge omzet en kosten en de onderlinge vorderingen en schulden eruit. Het is een overzicht voor de directie; de
  jaarrekening van de groep maakt de accountant, met het rapport van ERPNext als onderlegger.

Alles rekent in de valuta van het bedrijf; een groep met meerdere valuta's telt hier niet op.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, today

from openaec_bouw import bedrijfsinstellingen, ubl

LEZEN = ["Accounts Manager", "Accounts User", "Auditor", "System Manager"]
BOEKEN = ["Accounts Manager", "Accounts User", "System Manager"]


# --- de groep ---------------------------------------------------------------------------------------------------


def moeder(bedrijf: str) -> str:
	"""Het bovenste bedrijf van de groep waar `bedrijf` in zit."""
	gezien = set()
	while (ouder := frappe.db.get_value("Company", bedrijf, "parent_company")) and ouder not in gezien:
		gezien.add(bedrijf)
		bedrijf = ouder
	return bedrijf


def groep(bedrijf: str) -> list[str]:
	"""Alle bedrijven van de groep, de moeder eerst."""
	top = moeder(bedrijf)
	uit, rij = [top], [top]
	while rij:
		kinderen = frappe.get_all("Company", filters={"parent_company": rij.pop(0)}, pluck="name", order_by="name")
		kinderen = [k for k in kinderen if k not in uit]
		uit += kinderen
		rij += kinderen
	return uit


def groepen() -> list[dict]:
	"""De groepen op deze omgeving: elk bedrijf zonder moeder dat dochters heeft."""
	uit = []
	for top in frappe.get_all("Company", filters={"parent_company": ("is", "not set")}, pluck="name", order_by="name"):
		leden = groep(top)
		if len(leden) > 1:
			uit.append({"moeder": top, "bedrijven": leden})
	return uit


def _interne(doctype: str, bedrijf: str) -> str | None:
	vlag = "is_internal_customer" if doctype == "Customer" else "is_internal_supplier"
	return frappe.db.get_value(doctype, {vlag: 1, "represents_company": bedrijf, "disabled": 0}, "name")


def _eerste(doctype: str) -> str | None:
	return frappe.db.get_value(doctype, {"is_group": 0}, "name") or frappe.db.get_value(doctype, {}, "name")


@frappe.whitelist(methods=["POST"])
def richt_in(bedrijf: str) -> dict:
	"""Maak voor elk bedrijf van de groep de interne klant en leverancier, toegestaan bij de andere bedrijven."""
	frappe.only_for(["Accounts Manager", "System Manager"])
	leden = groep(bedrijf)
	if len(leden) < 2:
		frappe.throw(_("{0} hoort niet bij een groep met meerdere bedrijven.").format(bedrijf))
	gemaakt = 0
	for lid in leden:
		anderen = [a for a in leden if a != lid]
		for doctype, velden in (
			("Customer", {"customer_name": lid, "customer_type": "Company", "customer_group": _eerste("Customer Group"), "territory": _eerste("Territory"), "is_internal_customer": 1}),
			("Supplier", {"supplier_name": lid, "supplier_group": _eerste("Supplier Group"), "is_internal_supplier": 1}),
		):
			naam = _interne(doctype, lid)
			if not naam:
				frappe.get_doc({"doctype": doctype, **velden, "represents_company": lid, "companies": [{"company": a} for a in anderen]}).insert(ignore_permissions=True)
				gemaakt += 1
				continue
			doc = frappe.get_doc(doctype, naam)
			ontbreekt = [a for a in anderen if a not in {r.company for r in doc.companies}]
			if ontbreekt:
				for a in ontbreekt:
					doc.append("companies", {"company": a})
				doc.save(ignore_permissions=True)
	return {"bedrijven": len(leden), "gemaakt": gemaakt}


# --- de tegenfactuur --------------------------------------------------------------------------------------------


def _tegen(verkoopfactuur: str) -> frappe._dict | None:
	rijen = frappe.get_all("Purchase Invoice", filters={"inter_company_invoice_reference": verkoopfactuur, "docstatus": ("<", 2)}, fields=["name", "docstatus", "base_net_total", "outstanding_amount"], limit=1)
	return rijen[0] if rijen else None


def maak_tegenfactuur(verkoop) -> str | None:
	"""De concept-inkoopfactuur bij een verkoopfactuur aan een bedrijf uit de groep. Niets als de klant geen bedrijf
	uit de groep is; de bestaande als zij er al is."""
	from erpnext.controllers.accounts_controller import get_taxes_and_charges

	koper = frappe.db.get_value("Customer", verkoop.customer, ["is_internal_customer", "represents_company"], as_dict=True)
	if not koper or not koper.is_internal_customer or not koper.represents_company or koper.represents_company == verkoop.company:
		return None
	if bestaand := _tegen(verkoop.name):
		return bestaand.name
	leverancier = _interne("Supplier", verkoop.company)
	if not leverancier:
		frappe.throw(_("Er is geen interne leverancier voor {0}. Richt eerst het concern in.").format(verkoop.company))
	bedrijf = koper.represents_company
	kosten = frappe.db.get_value("Company", bedrijf, "default_expense_account")
	tarief = round(100 * flt(verkoop.total_taxes_and_charges) / flt(verkoop.net_total)) if flt(verkoop.net_total) else 0
	sjabloon = ubl._inkoopsjabloon(bedrijf, "", tarief)
	teken = -1 if verkoop.is_return else 1
	doc = frappe.get_doc(
		{
			"doctype": "Purchase Invoice",
			"company": bedrijf,
			"supplier": leverancier,
			"is_return": cint(verkoop.is_return),
			"posting_date": verkoop.posting_date,
			"set_posting_time": 1,
			"bill_no": verkoop.name,
			"bill_date": verkoop.posting_date,
			"due_date": max(getdate(verkoop.due_date or verkoop.posting_date), getdate(verkoop.posting_date)),
			"currency": verkoop.currency,
			"inter_company_invoice_reference": verkoop.name,
			"taxes_and_charges": sjabloon,
			"taxes": get_taxes_and_charges("Purchase Taxes and Charges Template", sjabloon) if sjabloon else [],
			"items": [
				{
					"item_code": r.item_code if r.item_code and not frappe.db.get_value("Item", r.item_code, "is_stock_item") else None,
					"item_name": r.item_name,
					"description": r.description or r.item_name,
					"qty": teken * abs(flt(r.qty)),
					"rate": r.rate,
					"uom": r.uom,
					"stock_uom": r.stock_uom or r.uom,
					"conversion_factor": 1,
					"expense_account": kosten,
				}
				for r in verkoop.items
			],
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	if not sjabloon:
		doc.add_comment("Comment", _("Er is geen btw-sjabloon gevonden bij deze factuur; kies het zelf."))
	return doc.name


def verkoopfactuur_geboekt(doc, method=None) -> None:
	"""Bij het boeken van een verkoopfactuur aan een bedrijf uit de groep: zet de tegenfactuur klaar. Lukt dat niet,
	dan gaat het boeken gewoon door en staat de reden bij de factuur."""
	if not frappe.db.get_value("Customer", doc.customer, "is_internal_customer"):
		return
	if not cint(bedrijfsinstellingen.voor(doc.company).get("concern_tegenfactuur")):
		return
	try:
		naam = maak_tegenfactuur(doc)
	except Exception as fout:
		frappe.clear_messages()
		frappe.log_error(title=f"Concern: tegenfactuur bij {doc.name} is niet gemaakt")
		doc.add_comment("Comment", _("De tegenfactuur bij het andere bedrijf is niet klaargezet: {0}").format(str(fout)[:300]))
		return
	if naam:
		doc.add_comment("Comment", _("De tegenfactuur {0} staat klaar als concept bij het andere bedrijf.").format(naam))


@frappe.whitelist(methods=["POST"])
def tegenfactuur(verkoopfactuur: str) -> str | None:
	"""Zet de tegenfactuur van een geboekte verkoopfactuur alsnog klaar."""
	frappe.only_for(BOEKEN)
	doc = frappe.get_doc("Sales Invoice", verkoopfactuur)
	doc.check_permission("read")
	if doc.docstatus != 1:
		frappe.throw(_("Boek eerst de verkoopfactuur."))
	naam = maak_tegenfactuur(doc)
	if not naam:
		frappe.throw(_("De klant van deze factuur is geen bedrijf uit de eigen groep."))
	return naam


# --- onderlinge posities ----------------------------------------------------------------------------------------


def _onderling(leden: list[str], van=None, tot=None) -> list[frappe._dict]:
	"""Alle geboekte verkoopfacturen tussen bedrijven van de groep, met hun tegenfactuur."""
	klanten = {k.name: k.represents_company for k in frappe.get_all("Customer", filters={"is_internal_customer": 1, "represents_company": ("in", leden)}, fields=["name", "represents_company"])}
	if not klanten:
		return []
	filters = {"company": ("in", leden), "customer": ("in", list(klanten)), "docstatus": 1}
	if van and tot:
		filters["posting_date"] = ("between", (getdate(van), getdate(tot)))
	elif tot:
		filters["posting_date"] = ("<=", getdate(tot))
	facturen = frappe.get_all("Sales Invoice", filters=filters, fields=["name", "company", "customer", "posting_date", "base_net_total", "base_grand_total", "outstanding_amount"], order_by="posting_date")
	tegen = {
		t.inter_company_invoice_reference: t
		for t in frappe.get_all(
			"Purchase Invoice",
			filters={"inter_company_invoice_reference": ("in", [f.name for f in facturen] or [""]), "docstatus": ("<", 2)},
			fields=["name", "docstatus", "inter_company_invoice_reference", "base_net_total", "outstanding_amount"],
		)
	}
	for f in facturen:
		f.aan = klanten[f.customer]
		f.tegen = tegen.get(f.name)
	return facturen


@frappe.whitelist()
def onderling(bedrijf: str, tot: str | None = None) -> dict:
	"""Per paar bedrijven: gefactureerd tegenover geboekt, wat openstaat, en welke tegenfacturen ontbreken."""
	frappe.only_for(LEZEN)
	leden = groep(bedrijf)
	paren: dict[tuple, frappe._dict] = {}
	ontbreekt = []
	for f in _onderling(leden, tot=tot or today()):
		p = paren.setdefault((f.company, f.aan), frappe._dict(van=f.company, aan=f.aan, facturen=0, gefactureerd=0.0, geboekt=0.0, vordering=0.0, schuld=0.0))
		p.facturen += 1
		p.gefactureerd += flt(f.base_net_total)
		p.vordering += flt(f.outstanding_amount)
		if f.tegen and f.tegen.docstatus == 1:
			p.geboekt += flt(f.tegen.base_net_total)
			p.schuld += flt(f.tegen.outstanding_amount)
		else:
			ontbreekt.append({"factuur": f.name, "van": f.company, "aan": f.aan, "datum": f.posting_date, "bedrag": flt(f.base_net_total, 2), "tegenfactuur": f.tegen.name if f.tegen else None})
	rijen = []
	for p in sorted(paren.values(), key=lambda p: (p.van, p.aan)):
		for k in ("gefactureerd", "geboekt", "vordering", "schuld"):
			p[k] = flt(p[k], 2)
		p.verschil = flt(p.gefactureerd - p.geboekt, 2)
		p.verschil_open = flt(p.vordering - p.schuld, 2)
		rijen.append(p)
	return {"paren": rijen, "ontbreekt": ontbreekt}


# --- consolidatie -----------------------------------------------------------------------------------------------


def _cijfers(bedrijf: str, van, tot) -> frappe._dict:
	"""Omzet en kosten over de periode en de balanstotalen op de einddatum, uit het grootboek."""
	gl, rek = frappe.qb.DocType("GL Entry"), frappe.qb.DocType("Account")
	from frappe.query_builder.functions import Sum

	def som(soorten: tuple, vanaf=None):
		q = (
			frappe.qb.from_(gl)
			.join(rek)
			.on(rek.name == gl.account)
			.select(rek.root_type, Sum(gl.debit).as_("debet"), Sum(gl.credit).as_("credit"))
			.where((gl.company == bedrijf) & (gl.is_cancelled == 0) & (gl.posting_date <= tot) & rek.root_type.isin(soorten))
			.groupby(rek.root_type)
		)
		if vanaf:
			q = q.where((gl.posting_date >= vanaf) & (gl.voucher_type != "Period Closing Voucher"))
		return {r.root_type: (flt(r.debet), flt(r.credit)) for r in q.run(as_dict=True)}

	res = som(("Income", "Expense"), van)
	bal = som(("Asset", "Liability"))
	saldo = lambda d, soort, teken: flt(teken * (d.get(soort, (0, 0))[0] - d.get(soort, (0, 0))[1]), 2)  # noqa: E731
	omzet, kosten = saldo(res, "Income", -1), saldo(res, "Expense", 1)
	activa, schulden = saldo(bal, "Asset", 1), saldo(bal, "Liability", -1)
	# Het eigen vermogen is wat overblijft: zo telt het resultaat dat nog niet naar het vermogen is geboekt ook mee.
	return frappe._dict(omzet=omzet, kosten=kosten, resultaat=flt(omzet - kosten, 2), activa=activa, schulden=schulden, vermogen=flt(activa - schulden, 2))


@frappe.whitelist()
def consolidatie(bedrijf: str, van: str | None = None, tot: str | None = None) -> dict:
	"""De cijfers per bedrijf van de groep, opgeteld, met wat onderling is eruit."""
	frappe.only_for(LEZEN)
	tot = getdate(tot or today())
	van = getdate(van or f"{tot.year}-01-01")
	leden = groep(bedrijf)
	valuta = {frappe.db.get_value("Company", lid, "default_currency") for lid in leden}
	if len(valuta) > 1:
		frappe.throw(_("De bedrijven van deze groep hebben niet dezelfde valuta; gebruik het rapport Consolidated Financial Statement."))
	sleutels = ("omzet", "kosten", "resultaat", "activa", "schulden", "vermogen")
	rijen = [{"bedrijf": lid, **_cijfers(lid, van, tot)} for lid in leden]
	som = {k: flt(sum(r[k] for r in rijen), 2) for k in sleutels}

	# Wat onderling is: de omzet van het ene bedrijf is de kosten van het andere, de vordering de schuld.
	periode = _onderling(leden, van, tot)
	omzet = flt(sum(flt(f.base_net_total) for f in periode), 2)
	geboekt = flt(sum(flt(f.tegen.base_net_total) for f in periode if f.tegen and f.tegen.docstatus == 1), 2)
	alles = _onderling(leden, tot=tot)
	vordering = flt(sum(flt(f.outstanding_amount) for f in alles), 2)
	schuld = flt(sum(flt(f.tegen.outstanding_amount) for f in alles if f.tegen and f.tegen.docstatus == 1), 2)
	eliminatie = {"omzet": -omzet, "kosten": -geboekt, "resultaat": flt(geboekt - omzet, 2), "activa": -vordering, "schulden": -schuld, "vermogen": flt(schuld - vordering, 2)}
	return {
		"moeder": leden[0],
		"van": van,
		"tot": tot,
		"valuta": valuta.pop(),
		"bedrijven": rijen,
		"som": som,
		"eliminatie": eliminatie,
		"geconsolideerd": {k: flt(som[k] + eliminatie[k], 2) for k in sleutels},
		# Niet nul: er is onderling gefactureerd wat het andere bedrijf nog niet als kosten heeft geboekt.
		"aansluitverschil": flt(omzet - geboekt, 2),
	}


@frappe.whitelist()
def scherm(bedrijf: str | None = None, van: str | None = None, tot: str | None = None) -> dict:
	"""Alles voor het scherm Concern: de groepen, de consolidatie en de onderlinge posities."""
	frappe.only_for(LEZEN)
	alle = groepen()
	if not alle:
		return {"groepen": []}
	bedrijf = moeder(bedrijf) if bedrijf and frappe.db.exists("Company", bedrijf) else alle[0]["moeder"]
	if bedrijf not in {g["moeder"] for g in alle}:
		bedrijf = alle[0]["moeder"]
	return {"groepen": alle, "consolidatie": consolidatie(bedrijf, van, tot), "onderling": onderling(bedrijf, tot)}
