"""Vragen aan de ontwerpende partij: wat de bouwplaats aan de architect, de constructeur of de adviseur vraagt.

Een **Projectvraag** (elders een RFI) is één vraag op één project: over welke tekening of welk document, aan wie,
wanneer het antwoord er moet zijn en wat het antwoord was. De vragen van een project zijn doorgenummerd, zodat ze in
een bouwvergadering bij hun nummer genoemd worden. Een vraag loopt van Concept via Gesteld naar Beantwoord en Gesloten
(of Vervallen); het antwoord zegt of het gevolgen heeft voor de kosten of de planning.

**Te laat** is een gestelde vraag waarvan de datum "antwoord nodig vóór" voorbij is. De lijst toont dat, en wie de
vraag stelde ziet haar in Nog te doen. `overzicht` telt per project de open en te late vragen en de gemiddelde
doorlooptijd van gesteld tot beantwoord.

Bijlagen zijn de gewone bijlagen van het document. Een antwoord met gevolgen wordt hier nog geen meerwerk.
"""

import frappe
from frappe import _
from frappe.utils import cint, date_diff, flt, getdate, today

OPEN = ("Concept", "Gesteld")
AF = ("Beantwoord", "Gesloten")


def nummer(doc) -> None:
	"""Projectvraag (autoname): het volgende nummer van het project, en de naam daaruit (`<project>-V003`)."""
	if not doc.project:
		frappe.throw(_("Kies het project van de vraag"))
	# De regel van het project vasthouden, zodat twee vragen tegelijk niet hetzelfde nummer krijgen.
	frappe.db.sql("select name from `tabProject` where name = %s for update", doc.project)
	hoogste = frappe.db.sql("select coalesce(max(nummer), 0) from `tabProjectvraag` where project = %s", doc.project)[0][0]
	doc.nummer = cint(hoogste) + 1
	doc.name = f"{doc.project}-V{doc.nummer:03d}"


def te_laat(doc, op=None) -> bool:
	return doc.status == "Gesteld" and bool(doc.antwoord_voor) and getdate(doc.antwoord_voor) < getdate(op or today())


def reken(doc) -> None:
	"""Projectvraag (validate): de naam van de partij, wie en wanneer bij het stellen, en het antwoord bij Beantwoord."""
	if not doc.is_new() and doc.has_value_changed("project"):
		frappe.throw(_("Een vraag blijft bij haar project; het nummer hoort erbij"))
	if doc.aan and not doc.aan_soort:
		frappe.throw(_("Kies of de partij een klant of een leverancier is"))
	if doc.aan_soort and doc.aan_soort not in ("Customer", "Supplier"):
		frappe.throw(_("Een vraag gaat naar een klant of een leverancier; vul anders alleen de naam in"))
	if doc.aan_soort and doc.aan and (not doc.aan_naam or doc.has_value_changed("aan")):
		doc.aan_naam = frappe.db.get_value(doc.aan_soort, doc.aan, "customer_name" if doc.aan_soort == "Customer" else "supplier_name")
	if doc.status != "Concept":
		doc.gesteld_door = doc.gesteld_door or frappe.session.user
		doc.gesteld_op = doc.gesteld_op or today()
	if doc.status == "Gesteld" and not (doc.aan_naam or doc.contact):
		frappe.throw(_("Vul in aan wie de vraag gesteld is"))
	if doc.status == "Beantwoord":
		if not (doc.antwoord or "").strip():
			frappe.throw(_("Vul het antwoord in voordat de vraag op Beantwoord gaat"))
		doc.beantwoord_op = doc.beantwoord_op or today()
	if doc.beantwoord_op and doc.gesteld_op and getdate(doc.beantwoord_op) < getdate(doc.gesteld_op):
		frappe.throw(_("Het antwoord is niet van voor de vraag"))
	doc.doorlooptijd = date_diff(doc.beantwoord_op, doc.gesteld_op) if doc.beantwoord_op and doc.gesteld_op else None


@frappe.whitelist()
def overzicht(project: str) -> dict:
	"""De vragen van een project in cijfers: per status, open, te laat, en de gemiddelde doorlooptijd in dagen van de
	beantwoorde vragen (`None` als er nog geen antwoord is)."""
	frappe.has_permission("Projectvraag", "read", throw=True)
	frappe.has_permission("Project", "read", doc=project, throw=True)
	vragen = frappe.get_all("Projectvraag", filters={"project": project}, fields=["name", "nummer", "onderwerp", "status", "discipline", "aan_naam", "antwoord_voor", "gesteld_op", "beantwoord_op", "gevolg_kosten", "gevolg_planning"], order_by="nummer asc")
	laat = [v for v in vragen if te_laat(v)]
	doorloop = [date_diff(v.beantwoord_op, v.gesteld_op) for v in vragen if v.status in AF and v.beantwoord_op and v.gesteld_op]
	per_status: dict[str, int] = {}
	for v in vragen:
		per_status[v.status] = per_status.get(v.status, 0) + 1
	return {
		"project": project,
		"aantal": len(vragen),
		"per_status": per_status,
		"open": sum(v.status in OPEN for v in vragen),
		"gesteld": per_status.get("Gesteld", 0),
		"te_laat": len(laat),
		"doorlooptijd": flt(sum(doorloop) / len(doorloop), 1) if doorloop else None,
		"met_gevolgen": sum(bool(v.gevolg_kosten or v.gevolg_planning) for v in vragen if v.status in AF),
		"laat": [{"name": v.name, "nummer": v.nummer, "onderwerp": v.onderwerp, "aan": v.aan_naam, "antwoord_voor": v.antwoord_voor, "dagen": date_diff(today(), v.antwoord_voor)} for v in laat],
	}
