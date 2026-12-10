"""Het handboek op het intranet: werkinstructies en regelingen, per bedrijf of voor de hele groep.

- **Handboekpagina**: een titel, een hoofdstuk, de tekst en eventueel een bijlage. Een pagina hoort bij één bedrijf, of
  is "voor de hele groep" en staat dan in elk handboek. Alleen wat gepubliceerd is, is te lezen.
- **Lezen verplicht**: de medewerker bevestigt op de pagina dat hij haar gelezen heeft (`bevestig`). Verandert de
  inhoud wezenlijk, dan maakt de schrijver een nieuwe versie (`nieuwe_versie`) en bevestigt iedereen opnieuw.
- **Wie nog niet las** (`nog_niet_gelezen`): voor HR, per pagina de medewerkers van het bedrijf zonder bevestiging van
  de huidige versie.

Toegang loopt via het intranet (`intranet.toegang`): een medewerker leest het handboek van zijn eigen bedrijf.
"""

import frappe
from frappe import _
from frappe.utils import cint, now_datetime, sanitize_html

from openaec_bouw import intranet

_VELDEN = ["name", "titel", "hoofdstuk", "bedrijf", "voor_groep", "volgorde", "verplicht", "versie", "samenvatting", "modified"]


def reken(doc) -> None:
	doc.hoofdstuk = " ".join((doc.hoofdstuk or "").split())
	doc.versie = cint(doc.versie) or 1
	if not doc.bedrijf and not doc.voor_groep:
		frappe.throw(_("Kies het bedrijf van de pagina, of zet haar voor de hele groep aan"))


def _gelezen(gebruiker: str, paginas: list[str]) -> dict[str, int]:
	"""Per pagina de hoogste versie die deze gebruiker bevestigde."""
	uit = {}
	for r in frappe.get_all("Handboek Gelezen", filters={"gebruiker": gebruiker, "pagina": ("in", paginas or [""])}, fields=["pagina", "versie"]):
		uit[r.pagina] = max(uit.get(r.pagina, 0), cint(r.versie))
	return uit


def paginas(bedrijf: str) -> list[frappe._dict]:
	"""De gepubliceerde pagina's van dit handboek: van het bedrijf zelf en voor de hele groep, met of de bezoeker ze las."""
	rijen = frappe.get_all(
		"Handboekpagina",
		filters={"gepubliceerd": 1},
		or_filters=[["bedrijf", "=", bedrijf], ["voor_groep", "=", 1]],
		fields=_VELDEN,
		order_by="hoofdstuk, volgorde, titel",
	)
	gelezen = _gelezen(frappe.session.user, [r.name for r in rijen])
	for r in rijen:
		r.gelezen = gelezen.get(r.name, 0) >= cint(r.versie)
		r.te_lezen = bool(r.verplicht and not r.gelezen)
	return rijen


def hoofdstukken(bedrijf: str) -> list[frappe._dict]:
	"""De pagina's per hoofdstuk, in de volgorde van het handboek."""
	uit = {}
	for p in paginas(bedrijf):
		uit.setdefault(p.hoofdstuk, frappe._dict(titel=p.hoofdstuk, paginas=[])).paginas.append(p)
	return list(uit.values())


def pagina(naam: str, bedrijf: str) -> frappe._dict:
	"""Eén pagina, als ze in dit handboek staat."""
	p = frappe.db.get_value("Handboekpagina", naam, [*_VELDEN, "gepubliceerd", "tekst", "bijlage"], as_dict=True)
	if not p or not p.gepubliceerd or not (p.bedrijf == bedrijf or p.voor_groep):
		raise frappe.PermissionError(_("Deze pagina staat niet in dit handboek."))
	p.tekst = sanitize_html(p.tekst or "")
	p.bijlage = intranet._openbaar(p.bijlage)
	p.gelezen = _gelezen(frappe.session.user, [p.name]).get(p.name, 0) >= cint(p.versie)
	return p


@frappe.whitelist(methods=["POST"])
def bevestig(naam: str) -> dict:
	"""De bezoeker heeft de pagina gelezen: de huidige versie, één keer."""
	mag = intranet.toegang().bedrijven
	p = frappe.db.get_value("Handboekpagina", naam, ["name", "bedrijf", "voor_groep", "gepubliceerd", "versie"], as_dict=True)
	if not p or not p.gepubliceerd or not (p.voor_groep or p.bedrijf in mag):
		raise frappe.PermissionError(_("Deze pagina staat niet in dit handboek."))
	if not frappe.db.exists("Handboek Gelezen", {"pagina": naam, "gebruiker": frappe.session.user, "versie": p.versie}):
		frappe.get_doc({"doctype": "Handboek Gelezen", "pagina": naam, "gebruiker": frappe.session.user, "versie": p.versie, "gelezen_op": now_datetime()}).insert(ignore_permissions=True)
	return {"pagina": naam, "versie": p.versie}


@frappe.whitelist(methods=["POST"])
def nieuwe_versie(naam: str) -> dict:
	"""De inhoud is wezenlijk veranderd: wie de vorige versie las, bevestigt opnieuw."""
	doc = frappe.get_doc("Handboekpagina", naam)
	doc.check_permission("write")
	doc.versie = cint(doc.versie) + 1
	doc.save()
	return {"pagina": naam, "versie": doc.versie}


@frappe.whitelist()
def nog_niet_gelezen(naam: str) -> list[dict]:
	"""De actieve medewerkers met een account die de huidige versie van deze verplichte pagina nog niet bevestigden."""
	doc = frappe.get_doc("Handboekpagina", naam)
	doc.check_permission("read")
	filters = {"status": "Active", "user_id": ("is", "set")}
	if not doc.voor_groep:
		filters["company"] = doc.bedrijf
	mensen = frappe.get_all("Employee", filters=filters, fields=["name", "employee_name as naam", "company as bedrijf", "user_id as gebruiker"], order_by="employee_name")
	klaar = set(frappe.get_all("Handboek Gelezen", filters={"pagina": naam, "versie": (">=", cint(doc.versie))}, pluck="gebruiker"))
	return [m for m in mensen if m.gebruiker not in klaar]
