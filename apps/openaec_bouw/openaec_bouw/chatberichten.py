"""Het berichtenarchief (`Chatbericht`): wie een bericht mag lezen en wijzigen.

Berichten tussen collega's lopen via Notification Log; dit doctype bewaart de berichten van daarvoor, zodat het scherm
van Y ze kan blijven tonen. Frappe voegt deze regels samen met zijn eigen rechten: ze kunnen alleen beperken.
"""

import frappe

# Wat iemand met een bericht uit het archief mag zonder ontvanger te zijn.
ALLEEN_LEZEN = {"read", "print", "email", "export", "report", "share"}


def query(user: str | None = None, doctype: str | None = None) -> str | None:
	"""Een bericht uit het archief staat alleen in de lijst van afzender en ontvanger."""
	gebruiker = user or frappe.session.user
	if gebruiker == "Administrator":
		return None
	ik = frappe.db.escape(gebruiker)
	return f"(`tabChatbericht`.`afzender` = {ik} or `tabChatbericht`.`ontvanger` = {ik})"


def has_permission(doc, ptype: str | None = None, user: str | None = None) -> bool:
	"""Lezen: afzender en ontvanger. Wijzigen (het gelezen-vinkje): alleen de ontvanger."""
	gebruiker = user or frappe.session.user
	if doc.is_new():
		return True
	if ptype in ALLEEN_LEZEN:
		return gebruiker in (doc.afzender, doc.ontvanger)
	if ptype == "write":
		return gebruiker == doc.ontvanger
	return True
