"""Het demonstratiebedrijf, deel incasso, boekingsvoorstellen en nog te doen.

Wat dit laat zien:

- **incasso**: klanten met een onderhoudscontract hebben een machtiging; de termijn van deze maand is gefactureerd en
  staat in een conceptbatch, klaar om naar de bank te gaan;
- **boekingsvoorstellen**: een paar concept-inkoopfacturen van leveranciers die al vaker factureerden, met een voorstel
  uit hun eerdere boekingen dat nog nagekeken moet worden (alleen als er al geboekte inkoopfacturen zijn);
- **nog te doen**: een paar toewijzingen aan wie het script draait, zodat de lijst niet leeg is.

Het concern zit al in de demo zelf: de holding factureert de dochters elke maand een beheervergoeding.

Alles is verzonnen, net als de bedrijven.

    bench --site <site> execute openaec_bouw.demo_financien.maak
"""

import random

import frappe
from frappe.utils import add_days, today

from openaec_bouw import bedrijfsinstellingen, demo, incasso, voorboeken

IBANS = ("NL91ABNA0417164300", "NL20INGB0001234567", "NL44RABO0123456789", "NL69INGB0123456789", "NL11TRIO0338012345", "NL68SNSB0901234567", "NL52ASNB0708091011")


def _incasso(rng: random.Random) -> dict:
	"""Klanten met een onderhoudscontract betalen per incasso; hun termijn van deze maand staat open."""
	contracten = frappe.get_all("Onderhoudscontract", filters={"status": "Lopend"}, fields=["klant", "bedrijf", "prijs_per_jaar", "titel"], order_by="name", limit=200) if frappe.db.exists("DocType", "Onderhoudscontract") else []
	met_bank = {b.company: b.name for b in frappe.get_all("Bank Account", filters={"is_company_account": 1, "disabled": 0, "iban": ("is", "set")}, fields=["name", "company"], order_by="is_default")}
	contracten = [c for c in contracten if c.bedrijf in met_bank and c.prijs_per_jaar]
	if not contracten:
		return {"klanten": 0, "batch": None}
	bedrijf = contracten[0].bedrijf
	bedrijfsinstellingen.voor(bedrijf)
	frappe.db.set_value("Bedrijfsinstellingen", bedrijf, "incassant_id", "NL00ZZZ123456780000")
	per_klant = {}
	for c in contracten:
		if c.bedrijf == bedrijf:
			per_klant.setdefault(c.klant, c)
	klanten = list(per_klant)[:6]
	for n, naam in enumerate(klanten):
		klant = frappe.get_doc("Customer", naam)
		if not klant.get("xyz_incasso"):
			klant.update({"xyz_incasso": 1, "xyz_incasso_iban": IBANS[n % len(IBANS)], "xyz_mandaat_datum": add_days(today(), -rng.randint(40, 400))})
			klant.save()
		if not frappe.db.exists("Sales Invoice", {"company": bedrijf, "customer": naam, "remarks": demo.MERK + " (incasso)", "docstatus": ("<", 2)}):
			c = per_klant[naam]
			factuur = frappe.get_doc(
				{
					"doctype": "Sales Invoice",
					"company": bedrijf,
					"customer": naam,
					"posting_date": today(),
					"due_date": add_days(today(), 14),
					"currency": "EUR",
					"remarks": demo.MERK + " (incasso)",
					"items": [{"item_name": "Onderhoudscontract, termijn", "description": f"{c.titel}, termijn van deze maand", "qty": 1, "rate": round(c.prijs_per_jaar / 12, 2), "uom": demo_eenheid(), "income_account": frappe.db.get_value("Company", bedrijf, "default_income_account")}],
				}
			).insert()
			factuur.submit()
	batch = frappe.db.get_value("Incassobatch", {"bedrijf": bedrijf, "status": "Concept"}, "name")
	if not batch and incasso.te_innen(bedrijf):
		batch = incasso.maak_batch(bedrijf, met_bank[bedrijf], add_days(today(), 5))["naam"]
	return {"bedrijf": bedrijf, "klanten": len(klanten), "batch": batch}


def demo_eenheid() -> str | None:
	return next((e for e in ("Stuk", "Stuks", "Nos", "Unit") if frappe.db.exists("UOM", e)), None)


def _voorstellen(rng: random.Random) -> int:
	if frappe.db.count("Purchase Invoice", {"docstatus": 0, "xyz_voorstel_status": "Voorgesteld"}) >= 3:
		return 0
	aantal = 0
	vaste = frappe.db.sql(
		"""select supplier, company, count(*) n from `tabPurchase Invoice` where docstatus = 1
		and ifnull(inter_company_invoice_reference, '') = '' group by supplier, company order by n desc limit 40""",
		as_dict=True,
	)
	rng.shuffle(vaste)
	for v in vaste[:4]:
		vorige = frappe.get_all("Purchase Invoice", filters={"supplier": v.supplier, "company": v.company, "docstatus": 1}, pluck="name", order_by="posting_date desc", limit=1)[0]
		bron = frappe.get_doc("Purchase Invoice", vorige)
		kosten = frappe.db.get_value("Company", v.company, "default_expense_account")
		nieuw = frappe.get_doc(
			{
				"doctype": "Purchase Invoice",
				"company": v.company,
				"supplier": v.supplier,
				"posting_date": today(),
				"due_date": add_days(today(), 30),
				"bill_no": f"{today()[:4]}{rng.randint(10000, 99999)}",
				"bill_date": today(),
				"currency": bron.currency,
				"remarks": demo.MERK,
				"items": [{"item_name": r.item_name, "description": r.description, "qty": r.qty, "rate": round(r.rate * rng.uniform(0.8, 1.2), 2), "uom": r.uom, "stock_uom": r.stock_uom, "conversion_factor": 1, "expense_account": kosten} for r in bron.items[:3]],
			}
		).insert()
		aantal += not voorboeken._stel_voor(nieuw)["leeg"]
	return aantal


def _toewijzingen() -> int:
	gebruiker, aantal = frappe.session.user, 0
	for doctype, tekst, dagen in (("Project", "Opleverpunten nalopen met de uitvoerder", -1), ("Vergunning", "Aanvulling voor het bevoegd gezag klaarmaken", 0), ("Borgingsplan", "Dossier bevoegd gezag controleren", 6)):
		if not frappe.db.exists("DocType", doctype):
			continue
		naam = frappe.db.get_value(doctype, {}, "name", order_by="modified desc")
		if naam and not frappe.db.exists("ToDo", {"allocated_to": gebruiker, "reference_type": doctype, "reference_name": naam, "status": "Open"}):
			frappe.get_doc({"doctype": "ToDo", "description": tekst, "allocated_to": gebruiker, "reference_type": doctype, "reference_name": naam, "date": add_days(today(), dagen)}).insert(ignore_permissions=True)
			aantal += 1
	return aantal


def maak() -> dict:
	rng = random.Random("financien")
	incasso.na_migratie()
	voorboeken.na_migratie()
	uit = {"incasso": _incasso(rng), "voorstellen": _voorstellen(rng), "toewijzingen": _toewijzingen()}
	frappe.db.commit()
	return uit
