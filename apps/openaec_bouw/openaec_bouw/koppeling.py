"""Wat een koppeling met een ander pakket aanlevert, komt op de standaardplek van ERPNext.

Een koppeling (zoals die van een klantmodule met een bouwadministratie) kent een relatie met een e-mailadres, een
telefoonnummer en een IBAN, en een project met een werkadres, een categorie en een projectleider. In het model zijn
dat geen velden op de relatie of het project, maar records van ERPNext: een contact, een bankrekening, een adres, een
projecttype, een vestiging (`docs/y-en-z-in-xyz.md`, De laag van Origin). Deze module zet ze daar neer, zodat een
koppeling het model niet hoeft te kennen. De functies zijn aan te roepen uit een Server Script (`frappe.call`).

Bijwerken gebeurt alleen waar de koppeling het record zelf heeft gemaakt of waar het nog leeg is: wat iemand in
ERPNext heeft aangepast, wordt niet overschreven door een tweede contact of een tweede adres ernaast te zetten.
"""

import frappe
from frappe import _

from openaec_bouw import z_naar_model

RELATIES = {"Customer": "customer_primary_contact", "Supplier": "supplier_primary_contact"}


@frappe.whitelist()
def relatie(doctype: str, naam: str, email: str | None = None, telefoon: str | None = None, mobiel: str | None = None,
	iban: str | None = None) -> dict:
	"""E-mail en telefoon van een klant of leverancier als contact, het IBAN als bankrekening."""
	if doctype not in RELATIES:
		frappe.throw(_("Een relatie is een klant of een leverancier"))
	frappe.has_permission(doctype, "write", naam, throw=True)
	email, telefoon, mobiel, iban = (_tekst(w) for w in (email, telefoon, mobiel, iban))
	contact = frappe.db.get_value(doctype, naam, RELATIES[doctype])
	if email or telefoon or mobiel:
		if contact:
			_contact_bijwerken(contact, email, telefoon, mobiel)
		else:
			contact = z_naar_model._contact(None, None, email, telefoon, mobiel, [(doctype, naam)])
			frappe.db.set_value(doctype, naam, RELATIES[doctype], contact, update_modified=False)
	if iban:
		z_naar_model._bankrekening(doctype, naam, iban)
	return {"contact": contact}


def _contact_bijwerken(contact: str, email, telefoon, mobiel) -> None:
	"""Vult aan wat het contact nog niet heeft; een adres of nummer dat er al staat, blijft."""
	doc = frappe.get_doc("Contact", contact)
	voor = (len(doc.email_ids), len(doc.phone_nos))
	if email and not any(r.email_id == email for r in doc.email_ids):
		doc.append("email_ids", {"email_id": email, "is_primary": 0 if doc.email_ids else 1})
	for nummer, vlag in ((telefoon, "is_primary_phone"), (mobiel, "is_primary_mobile_no")):
		if nummer and not any(r.phone == nummer for r in doc.phone_nos):
			doc.append("phone_nos", {"phone": nummer, vlag: 0 if any(r.get(vlag) for r in doc.phone_nos) else 1})
	if voor != (len(doc.email_ids), len(doc.phone_nos)):
		doc.save(ignore_permissions=True)


@frappe.whitelist()
def project(naam: str, straat: str | None = None, postcode: str | None = None, plaats: str | None = None,
	land: str | None = None) -> dict:
	"""Het werkadres van een project als adres van ERPNext (`xyz_adres`). Een adres dat de koppeling eerder maakte,
	wordt bijgewerkt; een adres dat iemand zelf koos, blijft."""
	frappe.has_permission("Project", "write", naam, throw=True)
	straat, postcode, plaats = (_tekst(w) for w in (straat, postcode, plaats))
	adres = frappe.db.get_value("Project", naam, "xyz_adres")
	if not (straat or postcode or plaats):
		return {"adres": adres}
	if not adres:
		return {"adres": z_naar_model._adres(naam, straat, postcode, plaats, land)}
	doc = frappe.get_doc("Address", adres)
	nieuw = {"address_line1": (straat or naam)[:240], "pincode": postcode, "city": plaats or "-"}
	if doc.address_title == naam and any((doc.get(v) or "") != (w or "") for v, w in nieuw.items()):
		doc.update(nieuw)
		doc.save(ignore_permissions=True)
	return {"adres": adres}


@frappe.whitelist()
def projecttype(naam: str) -> str | None:
	"""Het projecttype met deze naam; het ontstaat als het er nog niet is."""
	naam = (_tekst(naam) or "")[:140]
	if not naam:
		return None
	if not frappe.db.exists("Project Type", naam):
		frappe.has_permission("Project", "write", throw=True)
		frappe.get_doc({"doctype": "Project Type", "project_type": naam}).insert(ignore_permissions=True)
	return naam


@frappe.whitelist()
def vestiging(naam: str) -> str | None:
	"""De vestiging (`Branch`) met deze naam; ze ontstaat als ze er nog niet is."""
	naam = _tekst(naam)
	if not naam:
		return None
	if not frappe.db.exists("Branch", naam[:140].strip()):
		frappe.has_permission("Project", "write", throw=True)
	return z_naar_model._vestiging(naam)


def _tekst(waarde) -> str | None:
	return str(waarde).strip() or None if waarde is not None else None
