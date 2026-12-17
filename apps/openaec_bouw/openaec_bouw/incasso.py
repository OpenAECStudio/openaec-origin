"""SEPA-incasso: openstaande verkoopfacturen innen bij klanten die daarvoor getekend hebben.

- **De machtiging** staat bij de klant: het kenmerk, de datum van tekenen, doorlopend of eenmalig, particulier (CORE)
  of zakelijk (B2B), en het IBAN waarvan geïnd wordt. De incassant-ID van het eigen bedrijf staat in de
  Bedrijfsinstellingen.
- **Een incassobatch** is één bestand voor de bank (pain.008.001.02): de openstaande facturen van klanten met een
  machtiging van die soort, op één incassodatum naar één eigen bankrekening. Een factuur zit in hoogstens één lopende
  batch (`xyz_incassobatch`).
- **Het verloop**: Concept (regels kunnen er nog uit) → `bestand` maakt het bestand en zet de batch op Aangeboden →
  als de bank heeft geïnd, boekt `verwerk` per factuur de betaling en is de batch Verwerkt. De bank schrijft een batch
  in één bedrag bij; dat ene bedrag op het afschrift hoort bij de betalingen van de batch.
- **Een storno** (de klant of zijn bank draait de incasso terug): `storneer` trekt de betaling van die ene factuur in.
  De factuur staat dan weer open en kan in een volgende batch.

De eerste incasso op een doorlopende machtiging gaat als eerste (FRST), de volgende als vervolg (RCUR), een eenmalige
als eenmalig (OOFF); `xyz_mandaat_gebruikt` bij de klant houdt dat bij.
"""

from xml.etree import ElementTree as ET

import frappe
from frappe import _
from frappe.utils import flt, getdate, now_datetime, today

from openaec_bouw import bedrijfsinstellingen
from openaec_bouw.bank import iban_klopt, schoon_iban
from openaec_bouw.sepa import _bedrag, _el, _veilig

NS = "urn:iso:std:iso:20022:tech:xsd:pain.008.001.02"
BOEKEN = ["Accounts Manager", "Accounts User", "System Manager"]
CODE = {"Particulier (CORE)": "CORE", "Zakelijk (B2B)": "B2B"}
VOLGORDE = {"Eerste": "FRST", "Vervolg": "RCUR", "Eenmalig": "OOFF"}
LOPEND = ("Concept", "Aangeboden", "Verwerkt")

VELDEN = {
	"Customer": [
		{"fieldname": "xyz_sectie_incasso", "fieldtype": "Section Break", "label": "Incasso", "insert_after": "payment_terms", "collapsible": 1, "collapsible_depends_on": "xyz_incasso"},
		{"fieldname": "xyz_incasso", "fieldtype": "Check", "label": "Betaalt per incasso", "insert_after": "xyz_sectie_incasso", "description": "De klant heeft een machtiging getekend; zijn facturen komen in de incassobatch."},
		{"fieldname": "xyz_incasso_iban", "fieldtype": "Data", "label": "IBAN voor de incasso", "insert_after": "xyz_incasso", "depends_on": "xyz_incasso", "mandatory_depends_on": "xyz_incasso"},
		{"fieldname": "xyz_mandaat_type", "fieldtype": "Select", "label": "Soort machtiging", "options": "Particulier (CORE)\nZakelijk (B2B)", "default": "Particulier (CORE)", "insert_after": "xyz_incasso_iban", "depends_on": "xyz_incasso"},
		{"fieldname": "xyz_kolom_incasso", "fieldtype": "Column Break", "insert_after": "xyz_mandaat_type"},
		{"fieldname": "xyz_mandaat", "fieldtype": "Data", "label": "Machtigingskenmerk", "insert_after": "xyz_kolom_incasso", "depends_on": "xyz_incasso", "no_copy": 1, "description": "Het kenmerk op de getekende machtiging. Leeg laten geeft een nieuw kenmerk."},
		{"fieldname": "xyz_mandaat_datum", "fieldtype": "Date", "label": "Machtiging getekend op", "insert_after": "xyz_mandaat", "depends_on": "xyz_incasso", "mandatory_depends_on": "xyz_incasso", "no_copy": 1},
		{"fieldname": "xyz_mandaat_soort", "fieldtype": "Select", "label": "Doorlopend of eenmalig", "options": "Doorlopend\nEenmalig", "default": "Doorlopend", "insert_after": "xyz_mandaat_datum", "depends_on": "xyz_incasso"},
		{"fieldname": "xyz_mandaat_gebruikt", "fieldtype": "Check", "label": "Er is al eerder geïnd", "insert_after": "xyz_mandaat_soort", "depends_on": "xyz_incasso", "read_only": 1, "no_copy": 1},
	],
	"Sales Invoice": [
		{"fieldname": "xyz_incassobatch", "fieldtype": "Link", "label": "Incassobatch", "options": "Incassobatch", "insert_after": "due_date", "read_only": 1, "no_copy": 1, "allow_on_submit": 1},
	],
}


def na_migratie() -> None:
	if "erpnext" in frappe.get_installed_apps():
		from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

		create_custom_fields(VELDEN, update=True)


# --- de machtiging ----------------------------------------------------------------------------------------------


def klant(doc, method=None) -> None:
	"""Bij het opslaan van een klant die per incasso betaalt: het IBAN nakijken en de machtiging compleet maken."""
	if not doc.get("xyz_incasso"):
		return
	doc.xyz_incasso_iban = schoon_iban(doc.xyz_incasso_iban)
	if not iban_klopt(doc.xyz_incasso_iban):
		frappe.throw(_("Het IBAN voor de incasso klopt niet."))
	if not doc.xyz_mandaat_datum:
		frappe.throw(_("Vul in wanneer de machtiging getekend is."))
	if getdate(doc.xyz_mandaat_datum) > getdate(today()):
		frappe.throw(_("De machtiging kan niet in de toekomst getekend zijn."))
	if not doc.xyz_mandaat:
		doc.xyz_mandaat = f"M{getdate(doc.xyz_mandaat_datum):%Y%m%d}-{frappe.generate_hash(length=8).upper()}"
	doc.xyz_mandaat = _veilig(doc.xyz_mandaat, 35).replace(" ", "")
	oud = doc.get_doc_before_save()
	# Een nieuwe machtiging (ander kenmerk of ander IBAN) begint weer met een eerste incasso.
	if oud and (oud.get("xyz_mandaat") != doc.xyz_mandaat):
		doc.xyz_mandaat_gebruikt = 0


def _volgorde(k) -> str:
	return "Eenmalig" if k.xyz_mandaat_soort == "Eenmalig" else "Vervolg" if k.xyz_mandaat_gebruikt else "Eerste"


# --- wat er te innen is -----------------------------------------------------------------------------------------


def te_innen(bedrijf: str, soort: str = "Particulier (CORE)", tot=None) -> list[frappe._dict]:
	"""De openstaande verkoopfacturen van klanten met een machtiging van deze soort, die nog in geen batch zitten."""
	klanten = {
		k.name: k
		for k in frappe.get_all(
			"Customer", filters={"xyz_incasso": 1, "xyz_mandaat_type": soort, "disabled": 0}, fields=["name", "customer_name", "xyz_incasso_iban", "xyz_mandaat", "xyz_mandaat_datum", "xyz_mandaat_soort", "xyz_mandaat_gebruikt"]
		)
	}
	if not klanten:
		return []
	filters = {"company": bedrijf, "docstatus": 1, "outstanding_amount": (">", 0), "customer": ("in", list(klanten)), "xyz_incassobatch": ("is", "not set"), "currency": "EUR"}
	if tot:
		filters["due_date"] = ("<=", getdate(tot))
	uit = []
	al_eenmalig = set()
	for f in frappe.get_all("Sales Invoice", filters=filters, fields=["name", "customer", "outstanding_amount", "due_date", "posting_date"], order_by="due_date asc, name asc"):
		k = klanten[f.customer]
		# Een eenmalige machtiging geldt voor één incasso.
		if k.xyz_mandaat_soort == "Eenmalig" and (k.xyz_mandaat_gebruikt or f.customer in al_eenmalig):
			continue
		al_eenmalig.add(f.customer)
		uit.append(frappe._dict(factuur=f.name, klant=f.customer, klantnaam=k.customer_name, bedrag=flt(f.outstanding_amount, 2), vervalt=f.due_date, iban=k.xyz_incasso_iban, mandaat=k.xyz_mandaat, mandaat_datum=k.xyz_mandaat_datum, volgorde=_volgorde(k)))
	return uit


def reken(doc) -> None:
	"""Vult de regels van een conceptbatch uit de factuur en de machtiging, en telt op."""
	if doc.status == "Concept":
		if not frappe.db.get_value("Bank Account", doc.bankrekening, "is_company_account"):
			frappe.throw(_("Kies een eigen bankrekening."))
		gezien = set()
		for regel in doc.regels:
			if regel.factuur in gezien:
				frappe.throw(_("Factuur {0} staat twee keer in de batch.").format(regel.factuur))
			gezien.add(regel.factuur)
			f = frappe.db.get_value("Sales Invoice", regel.factuur, ["customer", "company", "docstatus", "outstanding_amount", "currency", "xyz_incassobatch"], as_dict=True)
			if not f or f.docstatus != 1 or f.company != doc.bedrijf or flt(f.outstanding_amount) <= 0 or f.currency != "EUR":
				frappe.throw(_("Factuur {0} is niet te innen: zij moet geboekt zijn, van dit bedrijf, in euro's en nog openstaan.").format(regel.factuur))
			if f.xyz_incassobatch and f.xyz_incassobatch != doc.name:
				frappe.throw(_("Factuur {0} zit al in incassobatch {1}.").format(regel.factuur, f.xyz_incassobatch))
			k = frappe.db.get_value("Customer", f.customer, ["customer_name", "xyz_incasso", "xyz_incasso_iban", "xyz_mandaat", "xyz_mandaat_datum", "xyz_mandaat_soort", "xyz_mandaat_type", "xyz_mandaat_gebruikt"], as_dict=True)
			if not k.xyz_incasso or not k.xyz_mandaat or not iban_klopt(k.xyz_incasso_iban):
				frappe.throw(_("Klant {0} heeft geen geldige machtiging voor incasso.").format(k.customer_name))
			if k.xyz_mandaat_type != doc.soort:
				frappe.throw(_("De machtiging van {0} is van een andere soort dan deze batch.").format(k.customer_name))
			regel.update({"klant": f.customer, "klantnaam": k.customer_name, "bedrag": flt(f.outstanding_amount, 2), "iban": k.xyz_incasso_iban, "mandaat": k.xyz_mandaat, "mandaat_datum": k.xyz_mandaat_datum, "volgorde": _volgorde(k), "status": "Open"})
		# Wat uit de batch is gehaald, is weer vrij; wat erin staat, is bezet.
		if not doc.is_new():
			frappe.db.set_value("Sales Invoice", {"xyz_incassobatch": doc.name, "name": ("not in", list(gezien) or [""])}, "xyz_incassobatch", None, update_modified=False)
		for naam in gezien:
			frappe.db.set_value("Sales Invoice", naam, "xyz_incassobatch", doc.name, update_modified=False)
	doc.aantal = len(doc.regels)
	doc.totaal = flt(sum(flt(r.bedrag) for r in doc.regels if r.status != "Gestorneerd"), 2)


def _laat_los(doc) -> None:
	frappe.db.set_value("Sales Invoice", {"xyz_incassobatch": doc.name}, "xyz_incassobatch", None, update_modified=False)


def bij_verwijderen(doc) -> None:
	if doc.status in ("Aangeboden", "Verwerkt"):
		frappe.throw(_("Een batch die naar de bank is, kan niet weg. Laat haar vervallen als zij niet is uitgevoerd."))
	_laat_los(doc)


def _batch(naam: str):
	frappe.only_for(BOEKEN)
	doc = frappe.get_doc("Incassobatch", naam)
	doc.check_permission("write")
	return doc


@frappe.whitelist(methods=["POST"])
def maak_batch(bedrijf: str, bankrekening: str, incassodatum: str, soort: str = "Particulier (CORE)", tot: str | None = None) -> dict:
	"""Een conceptbatch met alles wat er bij dit bedrijf te innen is."""
	frappe.only_for(BOEKEN)
	regels = te_innen(bedrijf, soort, tot)
	if not regels:
		frappe.throw(_("Er is niets te innen: geen openstaande facturen van klanten met een machtiging van deze soort."))
	doc = frappe.get_doc({"doctype": "Incassobatch", "bedrijf": bedrijf, "bankrekening": bankrekening, "incassodatum": incassodatum, "soort": soort, "regels": [{"factuur": r.factuur} for r in regels]}).insert()
	return {"naam": doc.name, "aantal": doc.aantal, "totaal": doc.totaal}


# --- het bestand ------------------------------------------------------------------------------------------------


def maak_xml(doc, kenmerk: str | None = None) -> tuple[str, bytes]:
	"""Het incassobestand van een batch: `(kenmerk, XML)`."""
	eigen = frappe.db.get_value("Bank Account", doc.bankrekening, ["iban", "company", "is_company_account", "branch_code"], as_dict=True)
	if not eigen or not eigen.is_company_account or not iban_klopt(eigen.iban):
		frappe.throw(_("Bankrekening {0} heeft geen geldig IBAN.").format(doc.bankrekening))
	incassant = _veilig(bedrijfsinstellingen.voor(doc.bedrijf).get("incassant_id"), 35).replace(" ", "")
	if not incassant:
		frappe.throw(_("Vul eerst de incassant-ID in bij de Bedrijfsinstellingen van {0}.").format(doc.bedrijf))
	regels = [r for r in doc.regels if r.status == "Open"]
	if not regels:
		frappe.throw(_("Er staan geen incasso's in deze batch."))
	nu = now_datetime()
	kenmerk = kenmerk or f"{doc.name}-{nu:%H%M%S}"
	firma = _veilig(frappe.db.get_value("Company", doc.bedrijf, "company_name") or doc.bedrijf, 70)
	bic = (eigen.branch_code or "").replace(" ", "").upper()

	wortel = ET.Element("Document", {"xmlns": NS})
	opdracht = _el(wortel, "CstmrDrctDbtInitn")
	kop = _el(opdracht, "GrpHdr")
	_el(kop, "MsgId", _veilig(kenmerk, 35))
	_el(kop, "CreDtTm", nu.strftime("%Y-%m-%dT%H:%M:%S"))
	_el(kop, "NbOfTxs", len(regels))
	_el(kop, "CtrlSum", _bedrag(sum(flt(r.bedrag) for r in regels)))
	_el(_el(kop, "InitgPty"), "Nm", firma)
	# Per soort incasso (eerste, vervolg, eenmalig) een eigen blok: dat vraagt het formaat.
	for volgorde, code in VOLGORDE.items():
		groep = [r for r in regels if r.volgorde == volgorde]
		if not groep:
			continue
		blok = _el(opdracht, "PmtInf")
		_el(blok, "PmtInfId", _veilig(f"{kenmerk}-{code}", 35))
		_el(blok, "PmtMtd", "DD")
		_el(blok, "BtchBookg", "true")
		_el(blok, "NbOfTxs", len(groep))
		_el(blok, "CtrlSum", _bedrag(sum(flt(r.bedrag) for r in groep)))
		soort = _el(blok, "PmtTpInf")
		_el(_el(soort, "SvcLvl"), "Cd", "SEPA")
		_el(_el(soort, "LclInstrm"), "Cd", CODE[doc.soort])
		_el(soort, "SeqTp", code)
		_el(blok, "ReqdColltnDt", getdate(doc.incassodatum).isoformat())
		_el(_el(blok, "Cdtr"), "Nm", firma)
		_el(_el(_el(blok, "CdtrAcct"), "Id"), "IBAN", schoon_iban(eigen.iban))
		bank = _el(_el(blok, "CdtrAgt"), "FinInstnId")
		if len(bic) in (8, 11) and bic.isalnum():
			_el(bank, "BIC", bic)
		else:
			_el(_el(bank, "Othr"), "Id", "NOTPROVIDED")
		_el(blok, "ChrgBr", "SLEV")
		schema = _el(_el(_el(_el(blok, "CdtrSchmeId"), "Id"), "PrvtId"), "Othr")
		_el(schema, "Id", incassant)
		_el(_el(schema, "SchmeNm"), "Prtry", "SEPA")
		for r in groep:
			tx = _el(blok, "DrctDbtTxInf")
			_el(_el(tx, "PmtId"), "EndToEndId", _veilig(r.factuur, 35))
			_el(tx, "InstdAmt", _bedrag(r.bedrag), Ccy="EUR")
			mandaat = _el(_el(tx, "DrctDbtTx"), "MndtRltdInf")
			_el(mandaat, "MndtId", r.mandaat)
			_el(mandaat, "DtOfSgntr", getdate(r.mandaat_datum).isoformat())
			_el(_el(_el(_el(tx, "DbtrAgt"), "FinInstnId"), "Othr"), "Id", "NOTPROVIDED")
			_el(_el(tx, "Dbtr"), "Nm", _veilig(r.klantnaam, 70))
			_el(_el(_el(tx, "DbtrAcct"), "Id"), "IBAN", schoon_iban(r.iban))
			_el(_el(tx, "RmtInf"), "Ustrd", _veilig(_("Factuur {0}").format(r.factuur), 140))
	ET.indent(wortel, space=" ")
	return kenmerk, ET.tostring(wortel, encoding="utf-8", xml_declaration=True)


@frappe.whitelist(methods=["POST"])
def bestand(naam: str) -> dict:
	"""Maak het bestand voor de bank. De batch is daarna Aangeboden en de machtigingen gelden als gebruikt."""
	doc = _batch(naam)
	if doc.status not in ("Concept", "Aangeboden"):
		frappe.throw(_("Van deze batch is geen bestand meer te maken."))
	if doc.status == "Concept" and getdate(doc.incassodatum) <= getdate(today()):
		frappe.throw(_("De incassodatum moet na vandaag liggen; de bank heeft minstens een werkdag nodig."))
	kenmerk, xml = maak_xml(doc, doc.kenmerk)
	if doc.status == "Concept":
		doc.db_set({"status": "Aangeboden", "kenmerk": kenmerk})
		for klant_ in {r.klant for r in doc.regels}:
			frappe.db.set_value("Customer", klant_, "xyz_mandaat_gebruikt", 1, update_modified=False)
	return {"naam": f"{kenmerk}.xml", "inhoud": xml.decode("utf-8"), "aantal": doc.aantal, "totaal": doc.totaal}


# --- na de bank -------------------------------------------------------------------------------------------------


@frappe.whitelist(methods=["POST"])
def verwerk(naam: str) -> dict:
	"""De bank heeft geïnd: boek per factuur de betaling op de incassodatum."""
	from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

	doc = _batch(naam)
	if doc.status != "Aangeboden":
		frappe.throw(_("Alleen een batch die bij de bank is aangeboden, kan verwerkt worden."))
	rekening = frappe.db.get_value("Bank Account", doc.bankrekening, "account")
	if not rekening:
		frappe.throw(_("Bankrekening {0} heeft geen grootboekrekening.").format(doc.bankrekening))
	geboekt = 0
	for regel in doc.regels:
		if regel.status != "Open":
			continue
		open_ = flt(frappe.db.get_value("Sales Invoice", regel.factuur, "outstanding_amount"))
		if open_ <= 0:
			# Intussen op een andere manier betaald: de incasso telt dan niet meer als betaling.
			regel.db_set("status", "Geïnd")
			continue
		betaling = get_payment_entry("Sales Invoice", regel.factuur, party_amount=min(flt(regel.bedrag), open_), bank_account=rekening)
		betaling.update({"posting_date": doc.incassodatum, "reference_no": doc.kenmerk or doc.name, "reference_date": doc.incassodatum, "bank_account": doc.bankrekening, "remarks": _("Incasso {0}, machtiging {1}").format(doc.name, regel.mandaat)})
		betaling.insert(ignore_permissions=True)
		betaling.submit()
		regel.db_set({"status": "Geïnd", "betaling": betaling.name})
		geboekt += 1
	doc.db_set("status", "Verwerkt")
	return {"geboekt": geboekt}


@frappe.whitelist(methods=["POST"])
def storneer(naam: str, factuur: str, reden: str | None = None) -> None:
	"""Een incasso is teruggedraaid: de betaling van die factuur gaat eraf en de factuur staat weer open."""
	doc = _batch(naam)
	regel = next((r for r in doc.regels if r.factuur == factuur), None)
	if not regel or regel.status != "Geïnd" or doc.status != "Verwerkt":
		frappe.throw(_("Deze incasso is niet geïnd en kan dus niet gestorneerd worden."))
	if regel.betaling and frappe.db.get_value("Payment Entry", regel.betaling, "docstatus") == 1:
		frappe.get_doc("Payment Entry", regel.betaling).cancel()
	regel.db_set({"status": "Gestorneerd", "reden": (reden or "").strip()[:140]})
	frappe.db.set_value("Sales Invoice", factuur, "xyz_incassobatch", None, update_modified=False)
	doc.db_set("totaal", flt(sum(flt(r.bedrag) for r in doc.regels if r.status != "Gestorneerd"), 2))
	frappe.get_doc("Sales Invoice", factuur).add_comment("Comment", _("Incasso uit batch {0} is gestorneerd. {1}").format(doc.name, reden or ""))


@frappe.whitelist(methods=["POST"])
def vervalt(naam: str) -> None:
	"""De batch is niet uitgevoerd: de facturen zijn weer vrij."""
	doc = _batch(naam)
	if doc.status not in ("Concept", "Aangeboden"):
		frappe.throw(_("Een verwerkte batch kan niet meer vervallen; storneer de incasso's die zijn teruggedraaid."))
	doc.db_set("status", "Vervallen")
	_laat_los(doc)
