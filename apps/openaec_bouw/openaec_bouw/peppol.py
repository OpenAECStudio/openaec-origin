"""Peppol: verkoopfacturen als UBL het netwerk op, en wat binnenkomt als concept-inkoopfactuur.

De factuur zelf is er al (`ubl.py`, NLCIUS). Wat Peppol erbij vraagt is een adres op het netwerk voor beide partijen
en een **toegangspunt**: een gecertificeerde dienst die berichten op het netwerk zet en ophaalt. Die dienst is een
partij van buiten; deze module is gebouwd tot aan die partij.

- **Het Peppol-ID** is `schema:nummer`, zoals `0106:12345678` (KvK-nummer), `0190:` met het OIN van een overheid of
  `9944:NL123456789B01` (btw-nummer). Bij het eigen bedrijf staat het in de Bedrijfsinstellingen, bij de klant op de
  klant (`xyz_peppol_id`); zonder eigen ID bij de klant wordt het btw-nummer gebruikt.
- **Klaarzetten** (`zet_klaar`): een geboekte verkoopfactuur wordt een `Peppolbericht` met de UBL als bijlage.
- **Versturen** (`verstuur`): gaat naar het toegangspunt uit de Bedrijfsinstellingen. Staat daar niets, dan blijft het
  bericht op Klaar staan en zegt het scherm wat er ontbreekt; de UBL is dan nog steeds te downloaden en te mailen.
- **Ontvangen** (`ontvang`): het toegangspunt levert een UBL af met de sleutel van het bedrijf; die wordt ingelezen
  als concept-inkoopfactuur (`ubl.inlezen`). Lukt het inlezen niet (onbekende leverancier), dan staat het bericht op
  Ontvangen met de reden erbij en de UBL als bijlage.

Het gesprek met het toegangspunt is één eenvoudige vorm (zie `docs/koppelingen.md`):

    POST <dienst>/verzenden   Authorization: Bearer <sleutel>
    {"afzender": "0106:…", "ontvanger": "0106:…", "kenmerk": "<factuurnummer>", "document": "<UBL, base64>"}
    → {"id": "<kenmerk van het toegangspunt>"}

Een toegangspunt met een eigen API krijgt een vertaler in die vorm; die is er nog voor geen enkele aanbieder.
"""

import base64
import hmac
import re

import frappe
from frappe import _
from frappe.utils import now_datetime

from openaec_bouw import bedrijfsinstellingen, ubl

BOEKEN = ["Accounts Manager", "Accounts User", "System Manager"]
# schema → hoe het nummer eruitziet
SCHEMAS = {"0106": r"\d{8}", "0190": r"\d{20}", "9944": r"NL\d{9}B\d{2}", "0088": r"\d{13}", "0208": r"\d{10}", "9930": r"DE\d{9}"}
TIMEOUT = 30

VELDEN = {
	"Customer": [
		{"fieldname": "xyz_peppol_id", "fieldtype": "Data", "label": "Peppol-ID", "insert_after": "tax_id", "description": "Het adres van de klant op het Peppol-netwerk, zoals 0106:12345678 (KvK-nummer). Leeg: het btw-nummer wordt gebruikt."},
		{"fieldname": "xyz_peppol", "fieldtype": "Check", "label": "Facturen via Peppol", "insert_after": "xyz_peppol_id", "description": "Een geboekte verkoopfactuur voor deze klant wordt vanzelf klaargezet voor Peppol."},
	],
}


def na_migratie() -> None:
	if "erpnext" in frappe.get_installed_apps():
		from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

		create_custom_fields(VELDEN, update=True)


def schoon_id(waarde: str | None) -> str:
	return re.sub(r"\s+", "", str(waarde or "")).upper()


def id_klopt(waarde: str | None) -> bool:
	"""Of dit een Peppol-ID is: een bekend schema met een nummer in de vorm van dat schema, of een ander schema van
	vier cijfers met een nummer erachter."""
	m = re.fullmatch(r"(\d{4}):([A-Z0-9\-.]{1,50})", schoon_id(waarde))
	if not m:
		return False
	vorm = SCHEMAS.get(m.group(1))
	return bool(re.fullmatch(vorm, m.group(2))) if vorm else True


def klant(doc, method=None) -> None:
	if doc.get("xyz_peppol_id"):
		doc.xyz_peppol_id = schoon_id(doc.xyz_peppol_id)
		if not id_klopt(doc.xyz_peppol_id):
			frappe.throw(_("Het Peppol-ID klopt niet. Verwacht: schema en nummer, zoals 0106:12345678."))


def id_van_klant(klant_: str) -> str:
	k = frappe.db.get_value("Customer", klant_, ["xyz_peppol_id", "tax_id"], as_dict=True) or frappe._dict()
	if k.xyz_peppol_id:
		return k.xyz_peppol_id
	btw = ubl._btw_nummer(k.tax_id)
	return f"9944:{btw}" if btw and id_klopt(f"9944:{btw}") else ""


def stand(bedrijf: str) -> dict:
	"""Wat er bij dit bedrijf nog ontbreekt om te versturen; leeg als alles er is."""
	inst = bedrijfsinstellingen.voor(bedrijf)
	ontbreekt = []
	if not id_klopt(inst.get("peppol_id")):
		ontbreekt.append(_("het Peppol-ID van het bedrijf (Bedrijfsinstellingen)"))
	if not (inst.get("peppol_dienst") or "").startswith("https://"):
		ontbreekt.append(_("het adres van een Peppol-toegangspunt (Bedrijfsinstellingen)"))
	elif not inst.get_password("peppol_sleutel", raise_exception=False):
		ontbreekt.append(_("de sleutel van het toegangspunt (Bedrijfsinstellingen)"))
	return {"klaar": not ontbreekt, "ontbreekt": ontbreekt, "id": schoon_id(inst.get("peppol_id"))}


@frappe.whitelist()
def stand_van(bedrijf: str) -> dict:
	frappe.only_for(BOEKEN)
	return stand(bedrijf)


# --- uit --------------------------------------------------------------------------------------------------------


def _bijlage(bericht: str, naam: str, inhoud: bytes) -> str:
	return frappe.get_doc({"doctype": "File", "file_name": naam, "attached_to_doctype": "Peppolbericht", "attached_to_name": bericht, "content": inhoud, "is_private": 1}).insert(ignore_permissions=True).file_url


def maak_bericht(factuur) -> str | None:
	"""Het bericht bij een geboekte verkoopfactuur; het bestaande als dat er al is."""
	bestaand = frappe.db.get_value("Peppolbericht", {"verkoopfactuur": factuur.name, "richting": "Uitgaand", "status": ("!=", "Mislukt")}, "name")
	if bestaand:
		return bestaand
	ontvanger = id_van_klant(factuur.customer)
	if not ontvanger:
		frappe.throw(_("Klant {0} heeft geen Peppol-ID en geen btw-nummer waar er een van te maken is.").format(factuur.customer_name))
	bericht = frappe.get_doc({"doctype": "Peppolbericht", "richting": "Uitgaand", "status": "Klaar", "bedrijf": factuur.company, "verkoopfactuur": factuur.name, "tegenpartij": ontvanger})
	bericht.insert(ignore_permissions=True)
	bericht.db_set("bestand", _bijlage(bericht.name, f"{frappe.scrub(factuur.name)}.xml", ubl.maak(factuur.name)), update_modified=False)
	return bericht.name


def verkoopfactuur_geboekt(doc, method=None) -> None:
	"""Een klant die zijn facturen via Peppol wil, krijgt ze vanzelf klaargezet en, als er een toegangspunt is,
	verstuurd. Een fout hier houdt het boeken niet tegen."""
	if not frappe.db.has_column("Customer", "xyz_peppol") or not frappe.db.get_value("Customer", doc.customer, "xyz_peppol"):
		return
	try:
		naam = maak_bericht(doc)
		if naam and stand(doc.company)["klaar"]:
			frappe.enqueue("openaec_bouw.peppol.stuur", bericht=naam, enqueue_after_commit=True)
	except Exception as fout:
		frappe.clear_messages()
		doc.add_comment("Comment", _("De factuur is niet klaargezet voor Peppol: {0}").format(str(fout)[:300]))


@frappe.whitelist(methods=["POST"])
def zet_klaar(factuur: str) -> str:
	"""Zet een geboekte verkoopfactuur klaar voor Peppol."""
	frappe.only_for(BOEKEN)
	doc = frappe.get_doc("Sales Invoice", factuur)
	doc.check_permission("read")
	if doc.docstatus != 1:
		frappe.throw(_("Boek eerst de verkoopfactuur."))
	return maak_bericht(doc)


def stuur(bericht: str) -> str:
	"""Bied het bericht aan bij het toegangspunt. Geeft de nieuwe status."""
	import requests

	doc = frappe.get_doc("Peppolbericht", bericht)
	if doc.richting != "Uitgaand" or doc.status not in ("Klaar", "Mislukt"):
		frappe.throw(_("Dit bericht is al verstuurd."))
	s = stand(doc.bedrijf)
	if not s["klaar"]:
		frappe.throw(_("Versturen via Peppol kan nog niet. Er ontbreekt: {0}.").format("; ".join(s["ontbreekt"])))
	inst = bedrijfsinstellingen.voor(doc.bedrijf)
	document = ubl.maak(doc.verkoopfactuur)
	try:
		antwoord = requests.post(
			inst.peppol_dienst.rstrip("/") + "/verzenden",
			json={"afzender": s["id"], "ontvanger": doc.tegenpartij, "kenmerk": doc.verkoopfactuur, "document": base64.b64encode(document).decode()},
			headers={"Authorization": f"Bearer {inst.get_password('peppol_sleutel')}"},
			timeout=TIMEOUT,
			allow_redirects=False,
		)
		antwoord.raise_for_status()
		kenmerk = str((antwoord.json() or {}).get("id") or "")[:140]
	except Exception as fout:
		doc.db_set({"status": "Mislukt", "melding": str(fout)[:500]})
		return "Mislukt"
	doc.db_set({"status": "Verzonden", "kenmerk": kenmerk, "verzonden_op": now_datetime(), "melding": None})
	return "Verzonden"


@frappe.whitelist(methods=["POST"])
def verstuur(bericht: str) -> str:
	frappe.only_for(BOEKEN)
	return stuur(bericht)


# --- in ---------------------------------------------------------------------------------------------------------


@frappe.whitelist(allow_guest=True, methods=["POST"])
def ontvang(ontvanger: str, document: str, afzender: str | None = None, sleutel: str | None = None) -> dict:
	"""Het toegangspunt levert een ontvangen factuur af. `sleutel` (of de kop `Authorization: Bearer …`) is de sleutel
	van het bedrijf met dit Peppol-ID."""
	gegeven = sleutel or (frappe.get_request_header("Authorization") or "").removeprefix("Bearer ").strip()
	bedrijf = frappe.db.get_value("Bedrijfsinstellingen", {"peppol_id": schoon_id(ontvanger)}, "name") if id_klopt(ontvanger) else None
	echte = bedrijfsinstellingen.voor(bedrijf).get_password("peppol_sleutel", raise_exception=False) if bedrijf else None
	if not gegeven or not echte or not hmac.compare_digest(gegeven.encode(), echte.encode()):
		frappe.throw(_("Onbekende ontvanger of sleutel."), frappe.PermissionError)
	try:
		inhoud = base64.b64decode(document, validate=True)
	except ValueError:
		frappe.throw(_("Het document is niet te lezen."))
	if len(inhoud) > 5_000_000:
		frappe.throw(_("Het document is te groot."))
	# Het inlezen maakt een concept namens het systeem; boeken doet een mens.
	frappe.set_user("Administrator")
	try:
		bericht = frappe.get_doc({"doctype": "Peppolbericht", "richting": "Inkomend", "status": "Ontvangen", "bedrijf": bedrijf, "tegenpartij": schoon_id(afzender)[:60], "verzonden_op": now_datetime()})
		bericht.insert(ignore_permissions=True)
		bericht.db_set("bestand", _bijlage(bericht.name, f"{bericht.name}.xml", inhoud), update_modified=False)
		frappe.db.savepoint("peppol_in")
		try:
			uit = ubl.inlezen(inhoud, bedrijf, f"{bericht.name}.xml")
			bericht.db_set({"status": "Ingelezen", "inkoopfactuur": uit["factuur"]})
		except Exception as fout:
			frappe.db.rollback(save_point="peppol_in")
			frappe.clear_messages()
			bericht.db_set("melding", str(fout)[:500])
		return {"bericht": bericht.name, "status": bericht.status}
	finally:
		frappe.set_user("Guest")


@frappe.whitelist(methods=["POST"])
def lees_opnieuw(bericht: str) -> str:
	"""Probeer een ontvangen factuur opnieuw in te lezen, bijvoorbeeld nadat de leverancier is aangemaakt."""
	frappe.only_for(BOEKEN)
	doc = frappe.get_doc("Peppolbericht", bericht)
	if doc.richting != "Inkomend" or doc.status != "Ontvangen" or not doc.bestand:
		frappe.throw(_("Dit bericht is niet opnieuw in te lezen."))
	inhoud = frappe.get_doc("File", {"file_url": doc.bestand, "attached_to_name": doc.name}).get_content()
	uit = ubl.inlezen(inhoud if isinstance(inhoud, bytes) else inhoud.encode("utf-8"), doc.bedrijf, f"{doc.name}.xml")
	doc.db_set({"status": "Ingelezen", "inkoopfactuur": uit["factuur"], "melding": None})
	return uit["factuur"]
