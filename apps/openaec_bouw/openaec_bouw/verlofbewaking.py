"""Verlofbewaking: gaat het verlof in uren goed? Eén plek voor personeelszaken.

`personeel.py` boekt de opbouw en het verval elke dag vanzelf. Deze module kijkt of dat ook gebeurd is en of de
gegevens eronder kloppen, per bedrijf, en geeft per controle een signaal met een ernst (`fout`, `let op` of `in orde`),
een aantal en de records waar het om gaat:

- opbouw: afgelopen maanden waarin iemand met een contract geen opbouw kreeg, en opbouw die afwijkt van wat er nu
  uit contract en cao volgt (opnieuw gerekend, zonder te boeken);
- stamgegevens: actieve medewerkers zonder lopend contract, zonder cao-periode met verlofrechten (die bouwen alleen
  het wettelijke minimum op) of zonder feestdagenlijst (Frappe HR weigert dan een aanvraag);
- saldo: negatief, hoger dan anderhalf keer het jaarrecht, uren die binnen negentig dagen vervallen, en een restsaldo
  van wie uit dienst is;
- aanvragen: langer dan een week open, goedgekeurd zonder verlofboeking, en een opname zonder goedgekeurde aanvraag.

`stand()` geeft dat als gegevens; het rapport **Verlofbewaking** toont het. De knop *Opbouw inhalen* daar boekt de
opbouw die in het venster van de inhaalslag ontbreekt (`personeel.opbouw_inhalen`).
"""

import calendar
from datetime import date

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate, today

from openaec_bouw import personeel

FOUT, LET_OP, IN_ORDE = "fout", "let op", "in orde"
ERNST = (FOUT, LET_OP, IN_ORDE)
HOOG_SALDO = 1.5  # keer het jaarrecht
VERVALT_BINNEN = 90  # dagen
OPEN_DAGEN = 7


def ernst_tekst(ernst: str) -> str:
	"""De ernst in de taal van de gebruiker."""
	return {FOUT: _("fout"), LET_OP: _("let op"), IN_ORDE: _("in orde")}[ernst]


def stand(bedrijf: str | None = None, vandaag=None) -> dict:
	"""De signalen per bedrijf en een samenvatting. Zonder `bedrijf`: elk bedrijf dat medewerkers heeft."""
	vandaag = getdate(vandaag or today())
	bedrijven = [bedrijf] if bedrijf else frappe.get_all("Employee", pluck="company", distinct=True, order_by="company")
	geheugen, signalen = {}, []
	for b in bedrijven:
		signalen += _bedrijf(b, vandaag, geheugen)

	def laatste(soort):
		rijen = frappe.get_all("Verlofboeking", filters={"soort": soort, "datum": ("<=", vandaag), **({"bedrijf": bedrijf} if bedrijf else {})}, pluck="datum", order_by="datum desc", limit=1)
		return rijen[0] if rijen else None

	return {
		"signalen": signalen,
		"samenvatting": {
			**{ernst: sum(1 for s in signalen if s.ernst == ernst) for ernst in ERNST},
			"laatste_opbouw": laatste("Opbouw"),
			"laatste_verval": laatste("Verval"),
		},
	}


def _bedrijf(bedrijf: str, vandaag: date, geheugen: dict) -> list[frappe._dict]:
	uit = []

	def signaal(code, titel, ernst, namen, toelichting="", doctype="Employee"):
		namen = sorted(set(namen))
		uit.append(frappe._dict(bedrijf=bedrijf, code=code, signaal=titel, ernst=ernst if namen else IN_ORDE, aantal=len(namen), toelichting=toelichting if namen else "", doctype=doctype, namen=namen))

	mensen = frappe.get_all("Employee", filters={"company": bedrijf}, fields=["name", "status"], order_by="name")
	actief = [m.name for m in mensen if m.status == "Active"]
	weg = [m.name for m in mensen if m.status == "Left"]
	boekingen = frappe.get_all(
		"Verlofboeking", filters={"medewerker": ("in", [m.name for m in mensen] or [""])},
		fields=["name", "medewerker", "verlofsoort", "soort", "datum", "uren", "bron_soort", "bron"],
	)
	minimum = personeel.wettelijk_minimum(bedrijf, geheugen)

	# --- opbouw: ontbreekt, of wijkt af van de herberekening ---------------------------------------------------
	geboekt = {}
	for b in boekingen:
		if b.soort == "Opbouw":
			per_soort = geboekt.setdefault((b.medewerker, getdate(b.datum)), {})
			per_soort[b.verlofsoort] = per_soort.get(b.verlofsoort, 0) + b.uren
	maanden = personeel.maanden_in_te_halen(vandaag)
	mist, wijkt_af = {}, {}
	for jaar, maand in maanden:
		eind = date(jaar, maand, calendar.monthrange(jaar, maand)[1])
		for m in mensen:
			verwacht = {}
			for (soort, _contract, _periode), uren in personeel.bereken_maand(m.name, jaar, maand, geheugen).items():
				verwacht[soort] = verwacht.get(soort, 0) + uren
			is_geboekt = geboekt.get((m.name, eind))
			if verwacht and is_geboekt is None:
				mist.setdefault(f"{jaar}-{maand:02d}", []).append(m.name)
			elif any(abs(flt(verwacht.get(s)) - flt((is_geboekt or {}).get(s))) > 0.01 for s in {*verwacht, *(is_geboekt or {})}):
				wijkt_af.setdefault(f"{jaar}-{maand:02d}", []).append(m.name)
	per_maand = lambda d: ", ".join(f"{maand}: {len(namen)}" for maand, namen in sorted(d.items()))  # noqa: E731
	signaal("opbouw_mist", _("Opbouw van een afgelopen maand ontbreekt"), FOUT, [n for namen in mist.values() for n in namen],
		_("Medewerkers zonder opbouw per maand: {0}. De knop Opbouw inhalen boekt ze alsnog.").format(per_maand(mist)))
	signaal("opbouw_wijkt_af", _("Opbouw wijkt af van de herberekening"), FOUT, [n for namen in wijkt_af.values() for n in namen],
		_("Geboekt is iets anders dan nu uit contract, cao en uren volgt, per maand: {0}. Is een contract, cao-periode of urenstaat achteraf gewijzigd?").format(per_maand(wijkt_af)))
	if not maanden:
		uit[0].toelichting = _("Er is nog geen opbouw geboekt: de eerste volgt op de laatste dag van deze maand.")

	# --- stamgegevens ------------------------------------------------------------------------------------------
	zonder_contract, zonder_cao, zonder_lijst, jaarrecht = [], [], [], {}
	for mw in actief:
		stuk = next(iter(personeel._stukken(mw, vandaag, vandaag, geheugen)), None)
		if not stuk:
			zonder_contract.append(mw)
			continue
		contract = stuk["contract"]
		periode = frappe.get_cached_doc("Cao Periode", stuk["periode"]) if stuk["periode"] else None
		if periode and periode.verlofrechten:
			factor = personeel.contractfactor(contract, periode.name)
			for recht in periode.verlofrechten:
				jaarrecht[mw, recht.verlofsoort] = flt(recht.uren_per_jaar) * factor
		elif contract.soort not in personeel.GEEN_MINIMUM:
			zonder_cao.append(mw)
			if minimum:
				jaarrecht[mw, minimum.soort] = personeel.WETTELIJKE_WEKEN * flt(contract.uren_per_week)
	if frappe.db.exists("DocType", "Holiday List Assignment"):
		from hrms.utils.holiday_list import get_holiday_list_for_employee

		zonder_lijst = [mw for mw in actief if not get_holiday_list_for_employee(mw, raise_exception=False, as_on=vandaag)]
	signaal("zonder_contract", _("Actieve medewerker zonder lopend contract"), FOUT, zonder_contract, _("Zonder arbeidscontract is er geen rooster en geen opbouw."))
	signaal("zonder_cao", _("Contract zonder cao-periode met verlofrechten"), LET_OP if minimum else FOUT, zonder_cao,
		_("Bouwt alleen het wettelijke minimum op: vier keer de uren per week per jaar.") if minimum else _("Bouwt niets op: het wettelijke minimum staat uit in de Bedrijfsinstellingen."))
	signaal("geen_feestdagenlijst", _("Geen feestdagenlijst"), FOUT, zonder_lijst, _("Frappe HR weigert een verlofaanvraag zolang de medewerker of het bedrijf geen feestdagenlijst heeft."))

	# --- saldo -------------------------------------------------------------------------------------------------
	saldo = {}
	for b in boekingen:
		if getdate(b.datum) <= vandaag:
			saldo[b.medewerker, b.verlofsoort] = saldo.get((b.medewerker, b.verlofsoort), 0) + b.uren
	saldo = {sleutel: flt(uren, 4) for sleutel, uren in saldo.items()}
	mag_negatief = set(frappe.get_all("Leave Type", filters={"xyz_negatief_in_uren": 1}, pluck="name"))
	negatief = [mw for (mw, soort), uren in saldo.items() if uren < -0.005 and mw in actief and soort not in mag_negatief]
	hoog = [mw for (mw, soort), uren in saldo.items() if jaarrecht.get((mw, soort)) and uren > HOOG_SALDO * jaarrecht[mw, soort]]
	vervalt, vervalt_uren, grens = [], 0.0, getdate(add_days(vandaag, VERVALT_BINNEN))
	for (mw, soort), uren in saldo.items():
		if uren <= 0 or mw not in actief:
			continue
		per_jaar = personeel.per_opbouwjaar(mw, soort, vandaag)
		for jaar, rest in per_jaar["jaren"].items():
			op = personeel.verval_op(mw, soort, per_jaar, jaar) if rest > 0 else None
			if op and vandaag < op <= grens:
				vervalt.append(mw)
				vervalt_uren += rest
	rest_weg = {}
	for (mw, _soort), uren in saldo.items():
		if mw in weg and abs(uren) > 0.005:
			rest_weg[mw] = rest_weg.get(mw, 0) + uren
	signaal("negatief_saldo", _("Negatief saldo"), FOUT, negatief, _("Meer opgenomen dan opgebouwd, bij een verlofsoort die niet onder nul mag."))
	signaal("hoog_saldo", _("Saldo hoger dan anderhalf keer het jaarrecht"), LET_OP, hoog, _("Een stuwmeer: spreek af wanneer het wordt opgenomen."))
	signaal("vervalt_binnenkort", _("Uren vervallen binnen negentig dagen"), LET_OP, vervalt, _("Samen {0} uur vervalt vóór {1}.").format(flt(vervalt_uren, 2), frappe.format(grens, "Date")))
	signaal("uit_dienst_restsaldo", _("Uit dienst met een restsaldo"), LET_OP, rest_weg, _("Nog uit te betalen of te verrekenen: samen {0} uur.").format(flt(sum(rest_weg.values()), 2)))

	# --- aanvragen ---------------------------------------------------------------------------------------------
	lang_open = frappe.get_all("Leave Application", filters={"company": bedrijf, "docstatus": 0, "status": "Open", "posting_date": ("<", add_days(vandaag, -OPEN_DAGEN))}, pluck="name")
	signaal("aanvraag_lang_open", _("Aanvraag langer dan een week open"), LET_OP, lang_open, _("Wacht op goedkeuren of afwijzen."), doctype="Leave Application")
	soorten_in_uren = frappe.get_all("Leave Type", filters={"xyz_in_uren": 1}, pluck="name")
	goedgekeurd = set(frappe.get_all("Leave Application", filters={"company": bedrijf, "docstatus": 1, "status": "Approved", "leave_type": ("in", soorten_in_uren or [""])}, pluck="name"))
	opnames = [b for b in boekingen if b.soort == "Opname"]
	signaal("aanvraag_zonder_boeking", _("Goedgekeurde aanvraag zonder verlofboeking"), FOUT, goedgekeurd - {b.bron for b in opnames if b.bron_soort == "Leave Application"},
		_("De uren zijn niet van het saldo af. Annuleer de aanvraag en keur haar opnieuw goed."), doctype="Leave Application")
	signaal("boeking_zonder_aanvraag", _("Opname zonder goedgekeurde aanvraag"), FOUT, [b.name for b in opnames if b.bron_soort != "Leave Application" or b.bron not in goedgekeurd],
		_("De uren zijn van het saldo af, maar er hoort geen goedgekeurde verlofaanvraag bij."), doctype="Verlofboeking")
	return uit


@frappe.whitelist(methods=["POST"])
def opbouw_inhalen() -> dict:
	"""De knop in het rapport: boekt in het venster van de inhaalslag de opbouw van wie die in een maand mist."""
	frappe.only_for(("HR Manager", "System Manager"))
	maanden = personeel.opbouw_inhalen(alleen_ontbrekend=True)
	return {"maanden": maanden, "boekingen": sum(maanden.values())}
