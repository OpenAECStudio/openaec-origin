"""Liquiditeitsprognose: per week wat er op de bank staat, binnenkomt en uitgaat.

Het rekenwerk is `prognose`: een gewone functie die posten (datum, bedrag, soort) over weken verdeelt en het saldo
doorrekent; ze leest niets uit de database. `verzamel` haalt de posten van één bedrijf op:

- **beginsaldo**: de som van de saldi van de bankrekeningen in het grootboek (rekeningen van het type Bank). Is daar
  niets op geboekt, dan is het 0, met een opmerking;
- **te ontvangen**: de openstaande verkoopfacturen op hun vervaldatum, en de termijnen van verkooporders (het
  betalingsschema) voor het deel dat nog niet gefactureerd is;
- **te betalen**: de openstaande inkoopfacturen op hun vervaldatum, en het nog niet gefactureerde deel van inkooporders
  op de verwachte datum;
- **lonen en vaste lasten**: het gemiddelde per maand van wat in de laatste drie volle maanden met journaalposten op
  kostenrekeningen is geboekt (de lonen komen daar met de loonjournaalpost; afschrijvingen tellen niet mee), op de
  `LOONDAG` van elke maand. Is er niets geboekt, dan staat de kolom op 0;
- **btw**: het bedrag van de laatste Btw-aangifte per kwartaal als benadering, op de laatste dag van de maand na elk
  kwartaal; alleen voor een Nederlands bedrijf. Een aangifte met een teruggave telt als ontvangst.

Wat over de vervaldatum is, komt in de eerste week. Conceptfacturen tellen alleen mee met `concepten`; een concept dat
uit een order is gemaakt, telt dan naast de order (de order weet pas van de factuur als die geboekt is). Een factuur
staat op haar vervaldatum met het hele openstaande bedrag, ook als ze een betalingsschema in delen heeft. Een
benadering om op te sturen, geen bankstand: de prognose boekt en bewaart niets.
"""

import datetime

import frappe
from frappe import _
from frappe.utils import add_days, add_months, cint, flt, get_first_day, get_last_day, getdate, today

SOORTEN = ("ontvangen", "betalen", "lonen", "btw")
WEKEN = 13
LOONDAG = 25  # de dag van de maand waarop lonen en vaste lasten in de prognose staan
KWARTAALEINDEN = ((3, 31), (6, 30), (9, 30), (12, 31))


def maandag(datum=None) -> datetime.date:
	d = getdate(datum or today())
	return d - datetime.timedelta(days=d.weekday())


def prognose(posten: list[dict], beginsaldo: float = 0, start=None, weken: int = WEKEN) -> list[dict]:
	"""Verdeelt `posten` (`{"datum", "bedrag", "soort"}`, soort uit `SOORTEN`) over `weken` weken vanaf de maandag van
	de week van `start`, en rekent het saldo door: eind = begin + ontvangen - betalen - lonen - btw. Een post van voor
	de eerste week komt in de eerste week; een post na de laatste week telt niet mee. Een negatief bedrag draait de
	richting om (een creditnota, een teruggave van btw)."""
	begin = maandag(start)
	weken = max(cint(weken), 1)
	rijen = []
	for i in range(weken):
		van = begin + datetime.timedelta(weeks=i)
		jaar, week, _dag = van.isocalendar()
		rijen.append({"week": f"{jaar}-{week:02d}", "van": van, "tot": van + datetime.timedelta(days=6), **dict.fromkeys(SOORTEN, 0.0)})
	for post in posten:
		if post["soort"] not in SOORTEN:
			raise ValueError(f"onbekende soort {post['soort']}")
		i = max((getdate(post["datum"]) - begin).days // 7, 0)
		if i < weken:
			rijen[i][post["soort"]] += flt(post["bedrag"])
	saldo = flt(beginsaldo)
	for rij in rijen:
		for soort in SOORTEN:
			rij[soort] = flt(rij[soort], 2)
		rij["begin"] = flt(saldo, 2)
		saldo = flt(saldo + rij["ontvangen"] - rij["betalen"] - rij["lonen"] - rij["btw"], 2)
		rij["eind"] = saldo
	return rijen


# --- de posten van een bedrijf ----------------------------------------------------------------------------------


def beginsaldo(bedrijf: str, op=None) -> tuple[float, bool]:
	"""Het saldo van de bankrekeningen in het grootboek tot en met `op`, en of er iets op geboekt is."""
	rij = frappe.db.sql(
		"""select count(*), coalesce(sum(g.debit - g.credit), 0) from `tabGL Entry` g join `tabAccount` a on a.name = g.account
		where g.company = %s and g.is_cancelled = 0 and a.account_type = 'Bank' and g.posting_date <= %s""",
		(bedrijf, getdate(op or today())),
	)[0]
	return flt(rij[1], 2), bool(rij[0])


def _facturen(doctype: str, soort: str, bedrijf: str, valuta: str, concepten: bool) -> list[dict]:
	"""De openstaande facturen op hun vervaldatum, in de valuta van het bedrijf; met `concepten` ook de concepten, voor
	het hele bedrag."""
	rijen = frappe.db.sql(
		f"""select coalesce(due_date, posting_date) as datum,
			case when docstatus = 0 then base_grand_total when party_account_currency = %s then outstanding_amount else outstanding_amount * conversion_rate end as bedrag
		from `tab{doctype}` where company = %s and ((docstatus = 1 and outstanding_amount != 0){' or docstatus = 0' if concepten else ''})""",
		(valuta, bedrijf),
		as_dict=True,
	)
	return [{"datum": r.datum, "bedrag": flt(r.bedrag), "soort": soort} for r in rijen if flt(r.bedrag)]


def _termijnen(bedrijf: str) -> list[dict]:
	"""De termijnen uit het betalingsschema van verkooporders, zonder het deel dat al gefactureerd is (de vroegste
	termijnen eerst). Een order zonder betalingsschema staat er niet in."""
	orders = frappe.get_all("Sales Order", filters={"company": bedrijf, "docstatus": 1, "status": ("not in", ("Closed", "Completed")), "per_billed": ("<", 100)}, fields=["name", "base_grand_total", "per_billed", "conversion_rate"])
	if not orders:
		return []
	schema: dict[str, list] = {}
	for t in frappe.get_all("Payment Schedule", filters={"parenttype": "Sales Order", "parent": ("in", [o.name for o in orders])}, fields=["parent", "due_date", "payment_amount", "base_payment_amount"], order_by="due_date asc, idx asc"):
		schema.setdefault(t.parent, []).append(t)
	uit = []
	for o in orders:
		gefactureerd = flt(o.base_grand_total) * flt(o.per_billed) / 100
		for t in schema.get(o.name, []):
			bedrag = flt(t.base_payment_amount) or flt(t.payment_amount) * (flt(o.conversion_rate) or 1)
			af = min(bedrag, gefactureerd)
			gefactureerd -= af
			if bedrag - af > 0.005:
				uit.append({"datum": t.due_date, "bedrag": bedrag - af, "soort": "ontvangen"})
	return uit


def _besteld(bedrijf: str) -> list[dict]:
	"""Inkooporders: wat besteld en nog niet gefactureerd is, op de verwachte datum."""
	orders = frappe.get_all("Purchase Order", filters={"company": bedrijf, "docstatus": 1, "status": ("not in", ("Closed", "Completed")), "per_billed": ("<", 100)}, fields=["schedule_date", "transaction_date", "base_grand_total", "per_billed"])
	uit = [{"datum": o.schedule_date or o.transaction_date, "bedrag": flt(o.base_grand_total) * (100 - flt(o.per_billed)) / 100, "soort": "betalen"} for o in orders]
	return [p for p in uit if p["bedrag"] > 0.005]


def per_maand(bedrijf: str, start) -> float:
	"""Lonen en vaste lasten per maand: het gemiddelde van de drie volle maanden voor `start`, uit de journaalposten
	op kostenrekeningen (zonder afschrijvingen)."""
	eerste = get_first_day(start)
	rij = frappe.db.sql(
		"""select coalesce(sum(g.debit - g.credit), 0) from `tabGL Entry` g join `tabAccount` a on a.name = g.account
		where g.company = %s and g.is_cancelled = 0 and g.voucher_type = 'Journal Entry' and a.root_type = 'Expense'
			and coalesce(a.account_type, '') not in ('Depreciation', 'Round Off') and g.posting_date >= %s and g.posting_date < %s""",
		(bedrijf, add_months(eerste, -3), eerste),
	)
	return max(flt(flt(rij[0][0]) / 3, 2), 0)


def loondagen(start, eind) -> list[datetime.date]:
	"""De `LOONDAG` van elke maand die tussen `start` en `eind` valt."""
	start, eind = getdate(start), getdate(eind)
	uit, maand = [], getdate(get_first_day(start))
	while maand <= eind:
		dag = maand.replace(day=LOONDAG)
		if start <= dag <= eind:
			uit.append(dag)
		maand = getdate(add_months(maand, 1))
	return uit


def btw_dagen(start, eind) -> list[datetime.date]:
	"""De dagen waarop de btw van een kwartaal betaald moet zijn (de laatste dag van de maand erna), tussen `start` en
	`eind`."""
	start, eind = getdate(start), getdate(eind)
	uit = []
	for jaar in range(start.year - 1, eind.year + 1):
		for maand, dag in KWARTAALEINDEN:
			betaaldag = getdate(get_last_day(add_months(datetime.date(jaar, maand, dag), 1)))
			if start <= betaaldag <= eind:
				uit.append(betaaldag)
	return uit


def _btw(bedrijf: str, start, eind) -> list[dict]:
	if frappe.db.get_value("Company", bedrijf, "country") != "Netherlands" or not frappe.db.exists("DocType", "Btw-aangifte"):
		return []
	laatste = frappe.get_all("Btw-aangifte", filters={"bedrijf": bedrijf, "tijdvak": "Kwartaal", "docstatus": ("<", 2)}, fields=["te_betalen"], order_by="tot desc", limit=1)
	if not laatste or not flt(laatste[0].te_betalen):
		return []
	return [{"datum": dag, "bedrag": flt(laatste[0].te_betalen), "soort": "btw"} for dag in btw_dagen(start, eind)]


def verzamel(bedrijf: str, start=None, weken: int = WEKEN, concepten: bool = False) -> frappe._dict:
	"""De posten, het beginsaldo en de opmerkingen van één bedrijf, klaar voor `prognose`."""
	start = maandag(start)
	eind = add_days(start, 7 * max(cint(weken), 1) - 1)
	valuta = frappe.get_cached_value("Company", bedrijf, "default_currency")
	saldo, geboekt = beginsaldo(bedrijf)
	opmerkingen = []
	if not geboekt:
		opmerkingen.append(_("Er is nog niets op een bankrekening geboekt: het beginsaldo is 0."))
	posten = [
		*_facturen("Sales Invoice", "ontvangen", bedrijf, valuta, concepten),
		*_termijnen(bedrijf),
		*_facturen("Purchase Invoice", "betalen", bedrijf, valuta, concepten),
		*_besteld(bedrijf),
	]
	maandbedrag = per_maand(bedrijf, start)
	if maandbedrag:
		posten += [{"datum": dag, "bedrag": maandbedrag, "soort": "lonen"} for dag in loondagen(start, eind)]
	else:
		opmerkingen.append(_("Er zijn de laatste drie maanden geen lonen of vaste lasten met journaalposten geboekt: die kolom is leeg."))
	posten += _btw(bedrijf, start, eind)
	if concepten:
		opmerkingen.append(_("Conceptfacturen tellen mee voor het hele bedrag."))
	return frappe._dict(posten=posten, beginsaldo=saldo, opmerkingen=opmerkingen, start=start, valuta=valuta)


@frappe.whitelist()
def voor_bedrijf(bedrijf: str, weken: int = WEKEN, met_concepten: int = 0, start: str | None = None) -> dict:
	"""De prognose van één bedrijf: per week begin, te ontvangen, te betalen, lonen en vaste lasten, btw en eind."""
	frappe.has_permission("Sales Invoice", "read", throw=True)
	frappe.has_permission("Purchase Invoice", "read", throw=True)
	frappe.has_permission("Company", "read", doc=bedrijf, throw=True)
	weken = min(max(cint(weken) or WEKEN, 1), 104)
	v = verzamel(bedrijf, start, weken, bool(cint(met_concepten)))
	rijen = prognose(v.posten, v.beginsaldo, v.start, weken)
	return {"bedrijf": bedrijf, "valuta": v.valuta, "beginsaldo": v.beginsaldo, "weken": rijen, "laagste": min(r["eind"] for r in rijen), "opmerkingen": v.opmerkingen}
