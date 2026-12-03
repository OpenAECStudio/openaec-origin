"""Vergunningen: de omgevingsvergunning, de melding en de ontheffing bij een project en een plek. Ontwerp:
`docs/y-en-z-in-xyz.md` (Vergunningen: een nieuw object).

Een vergunning houdt bij wat er bij het bevoegd gezag gebeurt; aanvragen zelf gaat in het Omgevingsloket, dat geen open
koppeling voor indieners heeft. Wat deze module doet:

- **De uiterste beslisdatum** uit de procedure: regulier 8 weken (eenmaal 6 weken te verlengen), uitgebreid 26 weken,
  vanaf de ontvangst, plus de dagen dat de termijn was opgeschort. Wie de datum van het bevoegd gezag anders kent,
  vult hem zelf in.
- **De Wkb**: de bouwmelding uiterlijk 4 weken voor de start en de gereedmelding uiterlijk 2 weken voor de
  ingebruikname.
- **De agenda**: elke termijn is een afspraak voor de verantwoordelijke, die meeschuift als de termijn verandert.
- **Voorwaarden worden taken** in het project (`maak_taken`).
- **Meldingen** (`dagelijks`): twee weken, een week en een dag voor een termijn, op de dag zelf, en als de
  beslistermijn verstreken is zonder besluit.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, getdate, today

from openaec_bouw import profiel

MODULE = "vergunningen"
WEKEN = {"Regulier": 8, "Uitgebreid": 26}
VERLENGING = 6  # weken, eenmaal, bij de reguliere procedure
BOUWMELDING = 28  # dagen voor de start
GEREEDMELDING = 14  # dagen voor de ingebruikname
# Een vergunning met een van deze standen wacht niet meer op een besluit.
BESLOTEN = ("Verleend", "Verleend onder voorwaarden", "Geweigerd", "Ingetrokken", "Bezwaar of beroep")
MELDEN = (14, 7, 1, 0)  # dagen voor een termijn


def aan() -> bool:
	return MODULE in (profiel.ingeschakeld() or [])


# --- rekenen ----------------------------------------------------------------------------------------------------


def beslisdatum(procedure: str | None, ontvangen, verlengd=0, opgeschort_dagen=0):
	"""De uiterste beslisdatum, of None als de procedure geen termijn heeft of de aanvraag nog niet binnen is."""
	weken = WEKEN.get(procedure or "")
	if not weken or not ontvangen:
		return None
	if procedure == "Regulier" and cint(verlengd):
		weken += VERLENGING
	return getdate(add_days(ontvangen, weken * 7 + max(cint(opgeschort_dagen), 0)))


def reken(doc) -> None:
	"""Bij het opslaan: de termijnen die uit de andere velden volgen."""
	if not doc.beslisdatum_handmatig:
		doc.uiterste_beslisdatum = beslisdatum(doc.procedure, doc.ontvangen or doc.ingediend, doc.verlengd, doc.opgeschort_dagen)
	doc.bouwmelding_uiterlijk = add_days(doc.start_bouw, -BOUWMELDING) if doc.wkb and doc.start_bouw else None
	doc.gereedmelding_uiterlijk = add_days(doc.ingebruikname, -GEREEDMELDING) if doc.wkb and doc.ingebruikname else None
	if doc.besluit and doc.status in ("In voorbereiding", "Ingediend", "In behandeling", "Aanvulling gevraagd"):
		frappe.msgprint(_("Er is een besluit: zet de status op verleend of geweigerd."), indicator="orange", alert=True)


def termijnen(doc) -> list[tuple[str, str, object]]:
	"""(sleutel, omschrijving, datum) van de termijnen die nog gelden."""
	uit = []
	if doc.uiterste_beslisdatum and doc.status not in BESLOTEN:
		uit.append(("beslisdatum", _("Uiterste beslisdatum"), doc.uiterste_beslisdatum))
	if doc.bouwmelding_uiterlijk:
		uit.append(("bouwmelding", _("Bouwmelding uiterlijk"), doc.bouwmelding_uiterlijk))
	if doc.gereedmelding_uiterlijk:
		uit.append(("gereedmelding", _("Gereedmelding uiterlijk"), doc.gereedmelding_uiterlijk))
	for regel in doc.get("voorwaarden") or []:
		if regel.uiterlijk and not regel.gereed:
			uit.append((f"voorwaarde-{regel.name}", _("Voorwaarde: {0}").format(_kort(regel.omschrijving)), regel.uiterlijk))
	return uit


def _kort(tekst: str | None, lengte: int = 60) -> str:
	tekst = " ".join((tekst or "").split())
	return tekst if len(tekst) <= lengte else tekst[: lengte - 1] + "…"


# --- agenda -----------------------------------------------------------------------------------------------------


def _wie(doc) -> str:
	return doc.verantwoordelijke or doc.owner or frappe.session.user


def zet_agenda(doc) -> None:
	"""Elke termijn een afspraak (Event) voor de verantwoordelijke; wat niet meer geldt, gaat weg."""
	wie = _wie(doc)
	bestaand = {
		e.description.split("|", 1)[0]: e
		for e in frappe.get_all(
			"Event",
			filters={"reference_doctype": "Vergunning", "reference_docname": doc.name},
			fields=["name", "description", "starts_on", "subject", "owner"],
		)
		if e.description
	}
	gezien = set()
	for sleutel, wat, datum in termijnen(doc):
		gezien.add(sleutel)
		onderwerp = f"{wat} — {doc.titel}"
		begin = f"{getdate(datum)} 09:00:00"
		oud = bestaand.get(sleutel)
		if oud:
			if str(oud.starts_on) != begin or oud.subject != onderwerp or oud.owner != wie:
				frappe.db.set_value("Event", oud.name, {"starts_on": begin, "subject": onderwerp, "owner": wie})
			continue
		event = frappe.get_doc(
			{
				"doctype": "Event",
				"subject": onderwerp,
				"starts_on": begin,
				"all_day": 1,
				"event_type": "Private",
				"event_category": "Event",
				"reference_doctype": "Vergunning",
				"reference_docname": doc.name,
				"description": f"{sleutel}|{_('Termijn van vergunning {0}').format(doc.name)}",
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value("Event", event.name, "owner", wie, update_modified=False)
	for sleutel, e in bestaand.items():
		if sleutel not in gezien:
			frappe.delete_doc("Event", e.name, ignore_permissions=True, force=True)


def haal_agenda_weg(naam: str) -> None:
	for event in frappe.get_all("Event", filters={"reference_doctype": "Vergunning", "reference_docname": naam}, pluck="name"):
		frappe.delete_doc("Event", event, ignore_permissions=True, force=True)


# --- voorwaarden als taken ----------------------------------------------------------------------------------------


@frappe.whitelist(methods=["POST"])
def maak_taken(naam: str) -> dict:
	"""Elke voorwaarde zonder taak wordt een taak in het project, toegewezen aan wie hem doet."""
	doc = frappe.get_doc("Vergunning", naam)
	doc.check_permission("write")
	if not doc.project:
		frappe.throw(_("Kies eerst het project van de vergunning"))
	frappe.has_permission("Task", "create", throw=True)
	gemaakt, eind = 0, frappe.db.get_value("Project", doc.project, "expected_end_date")
	for regel in doc.voorwaarden:
		if regel.taak and frappe.db.exists("Task", regel.taak):
			continue
		taak = frappe.get_doc(
			{
				"doctype": "Task",
				"subject": _kort(f"{doc.titel}: {regel.omschrijving}", 140),
				"project": doc.project,
				# ERPNext weigert een taak die na het project eindigt; de termijn staat dan alleen bij de voorwaarde.
				"exp_end_date": regel.uiterlijk if not (eind and regel.uiterlijk and getdate(regel.uiterlijk) > getdate(eind)) else None,
				"description": _("Voorwaarde uit vergunning {0}: {1}").format(doc.name, regel.omschrijving),
				"status": "Completed" if regel.gereed else "Open",
			}
		).insert()
		if regel.verantwoordelijke:
			from frappe.desk.form.assign_to import add as wijs_toe

			wijs_toe({"doctype": "Task", "name": taak.name, "assign_to": [regel.verantwoordelijke], "notify": 0})
		regel.taak = taak.name
		gemaakt += 1
	if gemaakt:
		doc.save()
	return {"gemaakt": gemaakt}


def taak_bijgewerkt(taak, method=None) -> None:
	"""Een taak uit een voorwaarde die klaar is, zet de voorwaarde op gereed (en andersom)."""
	if not taak.project or not frappe.db.exists("Vergunningvoorwaarde", {"taak": taak.name}):
		return
	gereed = int(taak.status == "Completed")
	for regel in frappe.get_all("Vergunningvoorwaarde", filters={"taak": taak.name, "gereed": ("!=", gereed)}, fields=["name", "parent"]):
		frappe.db.set_value("Vergunningvoorwaarde", regel.name, "gereed", gereed)
		zet_agenda(frappe.get_doc("Vergunning", regel.parent))


# --- meldingen ----------------------------------------------------------------------------------------------------


def _meld(doc, tekst: str) -> None:
	frappe.get_doc(
		{
			"doctype": "Notification Log",
			"for_user": _wie(doc),
			"type": "Alert",
			"document_type": "Vergunning",
			"document_name": doc.name,
			"subject": tekst,
		}
	).insert(ignore_permissions=True)


def meldingen(op=None) -> int:
	"""De meldingen van vandaag (of van de dag `op`). Geeft het aantal."""
	vandaag, aantal = getdate(op or today()), 0
	for naam in frappe.get_all("Vergunning", filters={"status": ("not in", ("Geweigerd", "Ingetrokken"))}, pluck="name"):
		doc = frappe.get_doc("Vergunning", naam)
		for sleutel, wat, datum in termijnen(doc):
			over = date_diff(datum, vandaag)
			if over in MELDEN:
				wanneer = _("vandaag") if over == 0 else _("over {0} dagen").format(over) if over > 1 else _("morgen")
				_meld(doc, _("{0} {1}: {2}").format(wat, wanneer, doc.titel))
				aantal += 1
			elif sleutel == "beslisdatum" and over == -1:
				_meld(doc, _("Beslistermijn verstreken zonder besluit: {0}. Vraag het bevoegd gezag naar de stand.").format(doc.titel))
				aantal += 1
	return aantal


def dagelijks() -> None:
	if aan():
		meldingen()


# --- het project ------------------------------------------------------------------------------------------------


def project_dashboard(data: dict) -> dict:
	"""Vergunningen bij de verbindingen van een project."""
	data = frappe._dict(data or {})
	data.setdefault("transactions", [])
	data.setdefault("non_standard_fieldnames", {})
	data["transactions"].append({"label": _("Vergunningen"), "items": ["Vergunning"]})
	return data


@frappe.whitelist()
def binnenkort(dagen: int = 30) -> list[dict]:
	"""Wat binnen `dagen` verloopt, over alle projecten waar de gebruiker bij mag: de lijst op het werkscherm."""
	frappe.has_permission("Vergunning", "read", throw=True)
	tot, uit = add_days(today(), cint(dagen)), []
	for naam in frappe.get_list("Vergunning", filters={"status": ("not in", ("Geweigerd", "Ingetrokken"))}, pluck="name"):
		doc = frappe.get_doc("Vergunning", naam)
		for _sleutel, wat, datum in termijnen(doc):
			if getdate(datum) <= getdate(tot):
				uit.append({"vergunning": doc.name, "titel": doc.titel, "project": doc.project, "termijn": wat, "datum": str(getdate(datum)), "over": date_diff(datum, today())})
	return sorted(uit, key=lambda r: r["datum"])
