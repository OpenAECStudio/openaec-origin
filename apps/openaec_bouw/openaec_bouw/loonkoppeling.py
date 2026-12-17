"""Loonkoppeling: uren, verlof, vergoedingen en mutaties naar het loonpakket, de loonjournaalpost terug.

De loonberekening, de cao en de loonaangifte blijven bij het loonpakket of de salarisadministrateur (weg A uit de
routekaart). Het ERP levert per periode aan wat daar niet bekend is, en boekt wat er terugkomt.

- **Aanleveren** (`maak`): een `Loonaanlevering` voor een bedrijf en een periode, met als bijlage één CSV-bestand.
  Per medewerker staat erin: de gewerkte uren, het verlof en de feestdagen uit de goedgekeurde weekstaten, de
  kilometers met hun vergoeding en de onkosten, en de mutaties van de periode: in dienst, uit dienst, een nieuw
  contract (uren per week, loon, functie). Het bestand is pakketneutraal: puntkomma's, één regel per gegeven.
  `let_op` zegt wat er ontbreekt, zoals weekstaten die nog niet zijn goedgekeurd.
- **Terug** (`lees_journaalpost`): de loonjournaalpost uit het pakket als CSV (`rekening;omschrijving;debet;credit`)
  wordt een concept-journaalpost op de laatste dag van de periode. De rekening is het rekeningnummer; debet en credit
  moeten gelijk zijn.

Een rechtstreekse stekker naar één pakket (Nmbrs, Loket, AFAS) vraagt een account bij dat pakket en is er nog niet;
elk van die pakketten leest een CSV als dit in.
"""

import csv
import io

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate

from openaec_bouw.bank import bestand as lees_bestand

LOON = ["HR Manager", "HR User", "System Manager"]
KOLOMMEN = ("personeelsnummer", "naam", "soort", "code", "omschrijving", "van", "tot", "aantal", "eenheid", "bedrag")


def reken(doc) -> None:
	if getdate(doc.van) > getdate(doc.tot):
		frappe.throw(_("De periode eindigt voor zij begint."))


def _medewerkers(bedrijf: str, van, tot) -> list[frappe._dict]:
	"""Wie in de periode in dienst was."""
	rijen = frappe.get_all("Employee", filters={"company": bedrijf}, fields=["name", "employee_name", "employee_number", "date_of_joining", "relieving_date", "status"], order_by="employee_name")
	return [m for m in rijen if (not m.date_of_joining or getdate(m.date_of_joining) <= getdate(tot)) and (not m.relieving_date or getdate(m.relieving_date) >= getdate(van))]


def gegevens(bedrijf: str, van, tot) -> frappe._dict:
	"""De regels van de aanlevering en wat er opviel. Een week telt mee als haar maandag in de periode valt."""
	van, tot = getdate(van), getdate(tot)
	regels, let_op = [], []
	mensen = _medewerkers(bedrijf, van, tot)

	def regel(m, soort, code, omschrijving, a=None, b=None, aantal=None, eenheid="", bedrag=None):
		regels.append({"personeelsnummer": m.employee_number or m.name, "naam": m.employee_name, "soort": soort, "code": code, "omschrijving": omschrijving, "van": a or "", "tot": b or "", "aantal": "" if aantal is None else flt(aantal, 2), "eenheid": eenheid, "bedrag": "" if bedrag is None else flt(bedrag, 2)})

	zonder_nummer = [m.employee_name for m in mensen if not m.employee_number]
	if zonder_nummer:
		let_op.append(_("Zonder personeelsnummer (het nummer van ERPNext is gebruikt): {0}").format(", ".join(zonder_nummer[:10])))
	for m in mensen:
		if m.date_of_joining and van <= getdate(m.date_of_joining) <= tot:
			regel(m, "mutatie", "IN", _("In dienst"), m.date_of_joining)
		if m.relieving_date and van <= getdate(m.relieving_date) <= tot:
			regel(m, "mutatie", "UIT", _("Uit dienst"), m.relieving_date)
		if frappe.db.exists("DocType", "Arbeidscontract"):
			for c in frappe.get_all("Arbeidscontract", filters={"medewerker": m.name, "van": ("between", (van, tot))}, fields=["soort", "van", "tot", "uren_per_week", "loon_per_maand", "uurloon", "functie", "schaal", "trede"], order_by="van"):
				regel(m, "mutatie", "CONTRACT", " ".join(str(x) for x in (c.soort, c.functie, c.schaal, c.trede) if x), c.van, c.tot, c.uren_per_week, _("uur per week"), c.loon_per_maand or c.uurloon)
		weken = frappe.get_all(
			"Weekstaat", filters={"medewerker": m.name, "week_van": ("between", (van, tot))}, fields=["name", "week", "week_van", "status", "uren", "verlof", "feestdagen", "kilometers", "kilometervergoeding", "onkosten"], order_by="week_van"
		)
		open_ = [w.week for w in weken if w.status != "Goedgekeurd"]
		if open_:
			let_op.append(_("{0}: nog niet goedgekeurd en niet meegenomen: week {1}").format(m.employee_name, ", ".join(open_)))
		for w in weken:
			if w.status != "Goedgekeurd":
				continue
			eind = add_days(w.week_van, 6)
			for code, omschrijving, aantal, eenheid, bedrag in (
				("UREN", _("Gewerkte uren"), w.uren, _("uur"), None),
				("VERLOF", _("Verlof"), w.verlof, _("uur"), None),
				("FEESTDAG", _("Feestdagen"), w.feestdagen, _("uur"), None),
				("KM", _("Kilometers"), w.kilometers, "km", w.kilometervergoeding),
				("ONKOSTEN", _("Onkosten"), None, "", w.onkosten),
			):
				if flt(aantal) or flt(bedrag):
					regel(m, "week", code, f"{omschrijving} {w.week}", w.week_van, eind, aantal, eenheid, bedrag)
		if frappe.db.exists("DocType", "Leave Application"):
			for v in frappe.get_all(
				"Leave Application",
				filters={"employee": m.name, "docstatus": 1, "status": "Approved", "from_date": ("<=", tot), "to_date": (">=", van)},
				fields=["leave_type", "from_date", "to_date", "total_leave_days"],
				order_by="from_date",
			):
				regel(m, "verlof", frappe.scrub(v.leave_type).upper()[:20], v.leave_type, v.from_date, v.to_date, v.total_leave_days, _("dagen"))
	return frappe._dict(regels=regels, let_op=let_op, medewerkers=len(mensen))


def als_csv(regels: list[dict]) -> bytes:
	uit = io.StringIO()
	schrijver = csv.DictWriter(uit, fieldnames=KOLOMMEN, delimiter=";", lineterminator="\r\n")
	schrijver.writeheader()
	schrijver.writerows(regels)
	# Met een BOM opent een spreadsheet het bestand met de goede tekens.
	return ("﻿" + uit.getvalue()).encode("utf-8")


@frappe.whitelist(methods=["POST"])
def maak(naam: str | None = None, bedrijf: str | None = None, van: str | None = None, tot: str | None = None) -> dict:
	"""Maak het bestand voor het loonpakket: bij een bestaande aanlevering opnieuw, of een nieuwe voor de periode."""
	frappe.only_for(LOON)
	if naam:
		doc = frappe.get_doc("Loonaanlevering", naam)
		if doc.status == "Verwerkt":
			frappe.throw(_("Deze aanlevering is al verwerkt."))
	else:
		doc = frappe.get_doc({"doctype": "Loonaanlevering", "bedrijf": bedrijf, "van": van, "tot": tot}).insert()
	g = gegevens(doc.bedrijf, doc.van, doc.tot)
	if doc.bestand:
		for oud in frappe.get_all("File", filters={"file_url": doc.bestand, "attached_to_doctype": "Loonaanlevering", "attached_to_name": doc.name}, pluck="name"):
			frappe.delete_doc("File", oud, ignore_permissions=True)
	bestand = frappe.get_doc(
		{"doctype": "File", "file_name": f"loon-{frappe.scrub(doc.bedrijf)}-{doc.van}-{doc.tot}.csv", "attached_to_doctype": "Loonaanlevering", "attached_to_name": doc.name, "content": als_csv(g.regels), "is_private": 1}
	).insert(ignore_permissions=True)
	doc.db_set({"bestand": bestand.file_url, "regels": len(g.regels), "medewerkers": g.medewerkers, "let_op": "\n".join(g.let_op)[:2000], "status": "Aangeleverd"})
	return {"naam": doc.name, "regels": len(g.regels), "medewerkers": g.medewerkers, "let_op": g.let_op}


def _getal(tekst) -> float:
	tekst = str(tekst or "").strip().replace("€", "").replace(" ", "")
	if "," in tekst:
		tekst = tekst.replace(".", "").replace(",", ".")
	try:
		return flt(tekst, 2)
	except ValueError:
		return 0.0


def lees_csv(inhoud: bytes | str) -> list[dict]:
	"""De regels van een loonjournaalpost: `rekening;omschrijving;debet;credit`, met of zonder kopregel."""
	tekst = inhoud.decode("utf-8-sig", errors="replace") if isinstance(inhoud, bytes) else inhoud
	scheiding = ";" if tekst.count(";") >= tekst.count(",") else ","
	regels = []
	for rij in csv.reader(io.StringIO(tekst), delimiter=scheiding):
		if len(rij) < 4 or not rij[0].strip() or not any(c.isdigit() for c in rij[0]):
			continue
		debet, credit = _getal(rij[2]), _getal(rij[3])
		if debet or credit:
			regels.append({"rekening": rij[0].strip(), "omschrijving": rij[1].strip(), "debet": debet, "credit": credit})
	return regels


@frappe.whitelist(methods=["POST"])
def lees_journaalpost(naam: str, file_url: str) -> dict:
	"""Maak van de loonjournaalpost uit het pakket een concept-journaalpost bij de aanlevering."""
	frappe.only_for([*LOON, "Accounts Manager", "Accounts User"])
	doc = frappe.get_doc("Loonaanlevering", naam)
	if doc.journaalpost and frappe.db.get_value("Journal Entry", doc.journaalpost, "docstatus") != 2:
		frappe.throw(_("Er is al een loonjournaalpost bij deze aanlevering: {0}.").format(doc.journaalpost))
	regels = lees_csv(lees_bestand(file_url))
	if not regels:
		frappe.throw(_("In het bestand staan geen regels. Verwacht: rekening;omschrijving;debet;credit."))
	verschil = flt(sum(r["debet"] for r in regels) - sum(r["credit"] for r in regels), 2)
	if verschil:
		frappe.throw(_("Debet en credit zijn niet gelijk; het verschil is {0}.").format(verschil))
	rekeningen, onbekend = {}, []
	for nummer in {r["rekening"] for r in regels}:
		rekening = frappe.db.get_value("Account", {"company": doc.bedrijf, "account_number": nummer, "is_group": 0}, "name")
		(rekeningen.__setitem__(nummer, rekening) if rekening else onbekend.append(nummer))
	if onbekend:
		frappe.throw(_("Deze rekeningnummers staan niet in het rekeningschema van {0}: {1}").format(doc.bedrijf, ", ".join(sorted(onbekend))))
	post = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"company": doc.bedrijf,
			"posting_date": doc.tot,
			"user_remark": _("Loonjournaalpost {0} tot en met {1}").format(frappe.utils.formatdate(doc.van), frappe.utils.formatdate(doc.tot)),
			"accounts": [{"account": rekeningen[r["rekening"]], "debit_in_account_currency": r["debet"], "credit_in_account_currency": r["credit"], "user_remark": r["omschrijving"]} for r in regels],
		}
	).insert()
	doc.db_set({"journaalpost": post.name, "status": "Verwerkt"})
	return {"journaalpost": post.name, "regels": len(regels)}
