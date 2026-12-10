"""Vergaderverslagen: de bouwvergadering, het ontwerpoverleg en het werkoverleg, met deelnemers en actiepunten.

Een verslag hoort bij een project (of bij het bedrijf, voor een intern overleg), of bij iets anders: met
`linked_doctype` en `linked_name` hangt het aan een lead, een kans, een klant of welk document ook. Een verslag kan ook
worden ingesproken (`spraak.py`). Wat deze module doet:

- **Volgnummer en vorig verslag**: het hoeveelste verslag van deze soort in het project, en welk verslag ervoor kwam.
- **Open punten overnemen** (`neem_open_punten_over`): wat in het vorige verslag nog open stond, komt in het nieuwe,
  met dezelfde taak.
- **Actiepunten worden taken** (`maak_taken`): een intern punt is een taak voor de actiehouder; een extern punt is een
  taak die de notulist bewaakt, met de externe partij erin. Een taak die klaar is, zet het punt op gereed.
- **De agenda**: de vergadering zelf staat in de agenda, met de vergaderlink (videobellen).

Het scherm van Y toont dezelfde verslagen (vroeger `Y Meeting Note`); de vrije-tekstvelden `participants` en
`action_points` blijven daarvoor bestaan. Een transcriptie (Open Speech Studio, via videobellen) komt in `transcriptie`.
"""

import json

import frappe
from frappe import _
from frappe.utils import cint, escape_html, getdate, strip_html, today

AF = ("Gereed", "Vervallen")


def _kort(tekst: str | None, lengte: int = 120) -> str:
	tekst = " ".join((tekst or "").split())
	return tekst if len(tekst) <= lengte else tekst[: lengte - 1] + "…"


def _vorige(doc) -> str | None:
	"""Het laatste verslag van dezelfde soort in hetzelfde project (of bedrijf) vóór dit verslag."""
	if not (doc.project or doc.bedrijf):
		return None
	filters = {"soort": doc.soort, "name": ("!=", doc.name or ""), "meeting_date": ("<=", doc.meeting_date)}
	filters.update({"project": doc.project} if doc.project else {"bedrijf": doc.bedrijf, "project": ("is", "not set")})
	rij = frappe.get_all("Vergaderverslag", filters=filters, fields=["name"], order_by="meeting_date desc, creation desc", limit=1)
	return rij[0].name if rij else None


# --- het scherm van Y ----------------------------------------------------------------------------------------------
# Y schrijft deelnemers, actiepunten en het verslag als JSON in de tekstvelden `participants`, `action_points` en
# `notes`. Het model houdt die gelijk met de tabellen: wat Y net schreef, gaat de tabel in; anders volgt de JSON de
# tabel. Zo is het één verslag, wat het scherm ook is.


def _json(tekst) -> list | dict | None:
	try:
		return json.loads(tekst) if tekst else None
	except (TypeError, ValueError):
		return None


def _veranderd(doc, veld: str) -> bool:
	vorige = doc.get_doc_before_save()
	return bool(doc.get(veld)) and (vorige is None or vorige.get(veld) != doc.get(veld))


def _medewerker_bij(wie: str | None) -> str | None:
	if not wie:
		return None
	return frappe.db.get_value("Employee", {"user_id": wie}, "name") or frappe.db.get_value("Employee", {"employee_name": wie, "status": "Active"}, "name")


def _acties_voor_y(doc) -> list[dict]:
	return [
		{
			"id": a.name or a.idx,
			"description": a.omschrijving,
			"assignedTo": (frappe.db.get_value("Employee", a.medewerker, "employee_name") if a.medewerker else a.partij) or "",
			"status": "done" if a.status in AF else "open",
			"dueDate": str(a.uiterlijk or ""),
		}
		for a in doc.actiepunten
	]


def _uit_y(doc) -> None:
	"""Wat het scherm van Y net schreef, in de tabellen en velden van het model."""
	if _veranderd(doc, "notes") and isinstance(stuk := _json(doc.notes), dict):
		doc.agenda_tekst = stuk.get("agenda") or doc.agenda_tekst
		inhoud = stuk.get("content") or ""
		doc.notes = "".join(f"<p>{escape_html(regel)}</p>" for regel in inhoud.split("\n\n")).replace("\n", "<br>") if inhoud else ""
	if _veranderd(doc, "participants") and isinstance(lijst := _json(doc.participants), list):
		bestaand = {(d.naam, d.email or "") for d in doc.deelnemers}
		if bestaand != {(p.get("name") or "", p.get("email") or "") for p in lijst}:
			doc.deelnemers = []
			for p in lijst:
				mw = _medewerker_bij(p.get("email")) or _medewerker_bij(p.get("name"))
				doc.append("deelnemers", {"naam": p.get("name") or p.get("email") or "?", "email": p.get("email"), "soort": "Intern" if mw else "Extern", "medewerker": mw})
	if _veranderd(doc, "action_points") and isinstance(lijst := _json(doc.action_points), list) and lijst != _acties_voor_y(doc):
		oud = {a.omschrijving: a for a in doc.actiepunten}
		doc.actiepunten = []
		for p in lijst:
			wie, vorige = p.get("assignedTo") or "", oud.get(p.get("description") or "")
			mw = _medewerker_bij(wie)
			rij = {"omschrijving": p.get("description") or "?", "soort": "Intern" if mw or not wie else "Extern", "medewerker": mw, "partij": None if mw else wie or None,
				"uiterlijk": p.get("dueDate") or None, "status": "Gereed" if p.get("status") == "done" else "Open"}
			if vorige:
				rij.update(nummer=vorige.nummer, taak=vorige.taak, uit_vorige=vorige.uit_vorige, contact=vorige.contact)
			doc.append("actiepunten", rij)
		doc.flags.uit_y = True


def _naar_y(doc) -> None:
	"""De JSON van het scherm van Y volgt de tabellen."""
	doc.participants = json.dumps([{"name": d.naam, "email": d.email or ""} for d in doc.deelnemers], ensure_ascii=False)
	doc.action_points = json.dumps(_acties_voor_y(doc), ensure_ascii=False)


def _koppeling(doc) -> None:
	"""Een verslag hoort bij een project, of bij iets anders: een lead, een kans, een klant. Wat aan een project is
	gekoppeld, is ook een verslag van dat project; het bedrijf volgt uit waar het verslag bij hoort."""
	if bool(doc.linked_doctype) != bool(doc.linked_name):
		doc.linked_doctype = doc.linked_name = None
	if not doc.linked_doctype:
		return
	if not frappe.db.exists("DocType", doc.linked_doctype) or not frappe.db.exists(doc.linked_doctype, doc.linked_name):
		frappe.throw(_("{0} {1} bestaat niet.").format(doc.linked_doctype, doc.linked_name))
	if doc.linked_doctype == "Project":
		doc.project = doc.project or doc.linked_name
	elif not doc.project and frappe.get_meta(doc.linked_doctype).has_field("project"):
		doc.project = frappe.db.get_value(doc.linked_doctype, doc.linked_name, "project")
	if not doc.project and not doc.bedrijf and frappe.get_meta(doc.linked_doctype).has_field("company"):
		doc.bedrijf = frappe.db.get_value(doc.linked_doctype, doc.linked_name, "company")


def meld_koppeling(doc) -> None:
	"""In de tijdlijn van waar het verslag bij hoort staat dat het er is. Zo werkt het bij elk doctype, ook waar de
	verbindingen het verslag niet tonen."""
	if not doc.linked_doctype or not doc.linked_name:
		return
	link = f'<a href="/desk/vergaderverslag/{doc.name}">{escape_html(doc.title or doc.name)}</a>'
	frappe.get_doc(
		{"doctype": "Comment", "comment_type": "Info", "reference_doctype": doc.linked_doctype, "reference_name": doc.linked_name, "content": _("{0} vastgelegd: {1}").format(_(doc.soort or "Verslag"), link)}
	).insert(ignore_permissions=True)


@frappe.whitelist()
def bij(doctype: str, naam: str) -> list[dict]:
	"""De verslagen die bij een document horen, voor het formulier van dat document."""
	frappe.has_permission(doctype, "read", doc=naam, throw=True)
	filters = [["linked_doctype", "=", doctype], ["linked_name", "=", naam]]
	if doctype == "Project":
		filters = [["project", "=", naam]]
	return frappe.get_list("Vergaderverslag", filters=filters, fields=["name", "title", "soort", "meeting_date", "status"], order_by="meeting_date desc, creation desc", limit_page_length=20)


def valideer(doc) -> None:
	"""Bij het opslaan: volgnummer, vorig verslag, deelnemers en actiepunten op orde."""
	_uit_y(doc)
	doc.meeting_date = doc.meeting_date or today()
	_koppeling(doc)
	if doc.project and not doc.bedrijf:
		doc.bedrijf = frappe.db.get_value("Project", doc.project, "company")
	if not doc.vorige:
		doc.vorige = _vorige(doc)
	if not cint(doc.volgnummer):
		doc.volgnummer = (cint(frappe.db.get_value("Vergaderverslag", doc.vorige, "volgnummer")) + 1) if doc.vorige else 1
	for d in doc.get("deelnemers") or []:
		if d.medewerker:
			d.soort = "Intern"
			d.naam = d.naam or frappe.db.get_value("Employee", d.medewerker, "employee_name")
	for i, a in enumerate(doc.get("actiepunten") or [], start=1):
		a.nummer = a.nummer or str(i)
		# Uit het scherm van Y kan de actiehouder nog leeg zijn; in het bureaublad is hij verplicht.
		if a.soort == "Intern" and not a.medewerker and not doc.flags.uit_y:
			frappe.throw(_("Actiepunt {0}: kies de medewerker die het doet").format(a.nummer))
		if a.soort == "Extern" and not a.partij:
			frappe.throw(_("Actiepunt {0}: vul de externe partij in").format(a.nummer))
	_naar_y(doc)


# --- open punten -------------------------------------------------------------------------------------------------


@frappe.whitelist(methods=["POST"])
def neem_open_punten_over(naam: str) -> dict:
	"""Zet de open actiepunten van het vorige verslag in dit verslag. Wat er al in staat, komt er niet nog eens in."""
	doc = frappe.get_doc("Vergaderverslag", naam)
	doc.check_permission("write")
	vorige = doc.vorige or _vorige(doc)
	if not vorige:
		return {"overgenomen": 0}
	al = {(a.taak or "", a.omschrijving) for a in doc.actiepunten}
	n = 0
	for a in frappe.get_doc("Vergaderverslag", vorige).actiepunten:
		if a.status in AF or (a.taak or "", a.omschrijving) in al:
			continue
		doc.append("actiepunten", {k: a.get(k) for k in ("nummer", "omschrijving", "soort", "medewerker", "partij", "contact", "uiterlijk", "status", "taak")} | {"uit_vorige": 1})
		n += 1
	if n:
		doc.vorige = vorige
		doc.save()
	return {"overgenomen": n}


# --- actiepunten als taken ---------------------------------------------------------------------------------------


def _gebruiker(medewerker: str | None) -> str | None:
	return frappe.db.get_value("Employee", medewerker, "user_id") if medewerker else None


@frappe.whitelist(methods=["POST"])
def maak_taken(naam: str) -> dict:
	"""Elk open actiepunt zonder taak wordt een taak in het project.

	Intern: toegewezen aan de actiehouder (als die een gebruiker heeft). Extern: de notulist (of de maker van het
	verslag) bewaakt hem; de externe partij staat in het onderwerp."""
	doc = frappe.get_doc("Vergaderverslag", naam)
	doc.check_permission("write")
	frappe.has_permission("Task", "create", throw=True)
	from frappe.desk.form.assign_to import add as wijs_toe

	eind = frappe.db.get_value("Project", doc.project, "expected_end_date") if doc.project else None
	gemaakt = 0
	for a in doc.actiepunten:
		if a.status in AF or (a.taak and frappe.db.exists("Task", a.taak)):
			continue
		wie = a.partij if a.soort == "Extern" else frappe.db.get_value("Employee", a.medewerker, "employee_name")
		taak = frappe.get_doc(
			{
				"doctype": "Task",
				"subject": _kort(f"{'Extern' if a.soort == 'Extern' else 'Actie'} {a.nummer} ({wie}): {a.omschrijving}", 140),
				"project": doc.project,
				"company": doc.bedrijf,
				# ERPNext weigert een taak die na het project eindigt; de termijn staat dan alleen bij het actiepunt.
				"exp_end_date": a.uiterlijk if not (eind and a.uiterlijk and getdate(a.uiterlijk) > getdate(eind)) else None,
				"description": _("Actiepunt {0} uit {1} ({2}, {3}). Actiehouder: {4} ({5}).").format(
					a.nummer, doc.title, doc.name, doc.get_formatted("meeting_date"), wie, _(a.soort).lower()
				)
				+ f"<br><br>{a.omschrijving}",
			}
		).insert()
		bewaker = _gebruiker(a.medewerker) if a.soort == "Intern" else (_gebruiker(doc.notulist) or doc.owner)
		if bewaker and bewaker != "Administrator":
			wijs_toe({"doctype": "Task", "name": taak.name, "assign_to": [bewaker], "notify": 0})
		a.taak = taak.name
		gemaakt += 1
	if gemaakt:
		doc.save()
	return {"gemaakt": gemaakt}


def taak_bijgewerkt(taak, method=None) -> None:
	"""Een taak uit een actiepunt die klaar is, zet het punt op gereed; heropend, weer op open. In elk verslag waarin
	het punt staat (ook als het is overgenomen)."""
	if not frappe.db.exists("Vergaderactiepunt", {"taak": taak.name}):
		return
	status = "Gereed" if taak.status == "Completed" else "Vervallen" if taak.status == "Cancelled" else "Open"
	for rij in frappe.get_all("Vergaderactiepunt", filters={"taak": taak.name, "status": ("!=", status)}, pluck="name"):
		frappe.db.set_value("Vergaderactiepunt", rij, "status", status)


# --- de agenda ---------------------------------------------------------------------------------------------------


def zet_agenda(doc) -> None:
	"""De vergadering als afspraak, met de vergaderlink; schuift mee met datum en tijd."""
	if not doc.begin:
		return
	begin = f"{getdate(doc.meeting_date)} {doc.begin}"
	einde = f"{getdate(doc.meeting_date)} {doc.einde}" if doc.einde else None
	waar = " · ".join(x for x in (doc.locatie, doc.vergaderlink) if x)
	velden = {"subject": doc.title, "starts_on": begin, "ends_on": einde, "description": waar or doc.title}
	if doc.agenda and frappe.db.exists("Event", doc.agenda):
		frappe.db.set_value("Event", doc.agenda, velden)
		return
	event = frappe.get_doc(
		{"doctype": "Event", "event_type": "Public", "event_category": "Meeting", "reference_doctype": "Vergaderverslag", "reference_docname": doc.name, **velden}
	).insert(ignore_permissions=True)
	doc.db_set("agenda", event.name, update_modified=False)


def haal_agenda_weg(doc) -> None:
	if doc.agenda and frappe.db.exists("Event", doc.agenda):
		frappe.delete_doc("Event", doc.agenda, ignore_permissions=True, force=True)


@frappe.whitelist()
def open_acties(project: str | None = None) -> list[dict]:
	"""Alle open actiepunten, het oudste eerst: de lijst voor het werkscherm en voor de volgende vergadering."""
	frappe.has_permission("Vergaderverslag", "read", throw=True)
	filters = {"status": "Open", "parenttype": "Vergaderverslag", "uit_vorige": 0}
	verslagen = frappe.get_list("Vergaderverslag", filters={"project": project} if project else {}, pluck="name", limit_page_length=0)
	if not verslagen:
		return []
	filters["parent"] = ("in", verslagen)
	return frappe.get_all(
		"Vergaderactiepunt",
		filters=filters,
		fields=["parent as verslag", "nummer", "omschrijving", "soort", "medewerker", "partij", "uiterlijk", "taak"],
		order_by="uiterlijk asc",
	)


def project_dashboard(data: dict) -> dict:
	"""Vergaderverslagen bij de verbindingen van een project."""
	data = frappe._dict(data or {})
	data.setdefault("transactions", [])
	data["transactions"].append({"label": _("Vergaderingen"), "items": ["Vergaderverslag"]})
	return data
