"""Werving: sollicitanten naast het functieprofiel, assessments en de vervolgacties uit een gesprek.

Zoveel mogelijk wat Frappe HR al heeft:

- **Functie** is de `Designation`, met de competenties in de tabel `skills` (Designation Skill) en het functieprofiel uit
  `functiehuis.py`. **Vacature** is de `Job Opening`, **sollicitant** de `Job Applicant`.
- **Gesprek** is het `Interview`, met de interviewers; **beoordeling** per interviewer is de `Interview Feedback`, met per
  competentie een score (Skill Assessment, nul tot één).
- **Assessment** (eigen doctype, indienbaar) is een toets van buiten of een praktijkproef: soort, aanbieder, datum,
  uitslag, advies en het rapport, met scores per competentie in dezelfde tabel Skill Assessment.

Wat Origin erbij doet:

- **De match met het functieprofiel** (`match`): per competentie van de functie het gemiddelde van alle scores uit
  ingediende beoordelingen en assessments, daarna het gemiddelde over de competenties die een score hebben. Een
  competentie zonder score telt niet mee en wordt apart genoemd ("nog niet beoordeeld"); een score van nul is een lege
  ster en telt ook niet. Het percentage, het aantal beoordeelde competenties, de datum van het laatste gesprek en de
  eerstvolgende actie staan op de sollicitant (`xyz_…`) en worden bijgewerkt bij indienen en annuleren.
- **Vervolgacties** per gesprek (tabel Vervolgactie, ook na indienen te wijzigen): actie, wie, uiterlijk, status. Elke
  open actie is een `ToDo` van Frappe voor die gebruiker met het gesprek als referentie, zodat zij in de toewijzingen en
  in Nog te doen staat. Gedaan sluit de ToDo, een verwijderde regel annuleert haar; wie de ToDo zelf sluit, zet de
  actie op Gedaan. Het gesprek is de bron: een open actie waarvan de ToDo van buitenaf is geannuleerd, gaat bij de
  volgende keer opslaan weer open (verwijder de regel of zet haar op Gedaan om haar te laten vallen).

Het rapport **Werving** zet het per vacature naast elkaar.
"""

import frappe
from frappe import _
from frappe.utils import flt, formatdate, getdate, today

GEDAAN, OPEN = "Gedaan", "Open"

VELDEN = {
	"Job Applicant": [
		{"fieldname": "xyz_sectie_match", "fieldtype": "Section Break", "label": "Match met het functieprofiel", "insert_after": "applicant_rating", "collapsible": 0},
		{"fieldname": "xyz_match", "fieldtype": "Percent", "label": "Match", "insert_after": "xyz_sectie_match", "read_only": 1, "no_copy": 1, "in_list_view": 1,
			"description": "Het gemiddelde over de competenties van de functie die een score hebben, uit beoordelingen van gesprekken en assessments."},
		{"fieldname": "xyz_beoordeelde_competenties", "fieldtype": "Int", "label": "Beoordeelde competenties", "insert_after": "xyz_match", "read_only": 1, "no_copy": 1},
		{"fieldname": "xyz_kolom_match", "fieldtype": "Column Break", "insert_after": "xyz_beoordeelde_competenties"},
		{"fieldname": "xyz_laatste_gesprek", "fieldtype": "Date", "label": "Laatste gesprek", "insert_after": "xyz_kolom_match", "read_only": 1, "no_copy": 1,
			"description": "De datum van het laatst geplande gesprek dat niet is geannuleerd."},
		{"fieldname": "xyz_volgende_actie", "fieldtype": "Small Text", "label": "Volgende actie", "insert_after": "xyz_laatste_gesprek", "read_only": 1, "no_copy": 1,
			"description": "De open vervolgactie met de vroegste datum, en bij wie zij ligt."},
		{"fieldname": "xyz_profiel_html", "fieldtype": "HTML", "label": "Per competentie", "insert_after": "xyz_volgende_actie"},
	],
	"Interview": [
		{"fieldname": "xyz_sectie_vervolg", "fieldtype": "Section Break", "label": "Vervolgacties", "insert_after": "interview_summary",
			"description": "Wat uit het gesprek komt en bij wie het ligt. Elke open actie staat als taak bij die gebruiker."},
		{"fieldname": "xyz_vervolgacties", "fieldtype": "Table", "options": "Vervolgactie", "label": "Vervolgacties", "insert_after": "xyz_sectie_vervolg", "allow_on_submit": 1},
	],
}


def na_migratie() -> None:
	if not frappe.db.exists("DocType", "Interview"):
		return
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(VELDEN, update=True)


# --- de match met het functieprofiel ------------------------------------------------------------------------------


def functie_van(sollicitant: str) -> str | None:
	"""De functie van de sollicitant, anders die van zijn vacature."""
	functie, vacature = frappe.db.get_value("Job Applicant", sollicitant, ["designation", "job_title"]) or (None, None)
	return functie or (frappe.db.get_value("Job Opening", vacature, "designation") if vacature else None)


def _profiel(functie: str | None) -> list[str]:
	if not functie:
		return []
	return frappe.get_all("Designation Skill", filters={"parent": functie, "parenttype": "Designation"}, pluck="skill", order_by="idx")


def scores(sollicitant: str) -> list[frappe._dict]:
	"""Elke score (nul tot één) uit een ingediende beoordeling of een ingediend assessment van de sollicitant."""
	feedback = frappe.qb.DocType("Interview Feedback")
	gesprek = frappe.qb.DocType("Interview")
	rij = frappe.qb.DocType("Skill Assessment")
	uit = (
		frappe.qb.from_(rij)
		.join(feedback).on(rij.parent == feedback.name)
		.join(gesprek).on(feedback.interview == gesprek.name)
		.select(rij.skill, rij.rating)
		.where((rij.parenttype == "Interview Feedback") & (feedback.docstatus == 1) & (gesprek.job_applicant == sollicitant))
		.run(as_dict=True)
	)
	if frappe.db.exists("DocType", "Assessment"):
		assessment = frappe.qb.DocType("Assessment")
		uit += (
			frappe.qb.from_(rij)
			.join(assessment).on(rij.parent == assessment.name)
			.select(rij.skill, rij.rating)
			.where((rij.parenttype == "Assessment") & (assessment.docstatus == 1) & (assessment.sollicitant == sollicitant))
			.run(as_dict=True)
		)
	return [r for r in uit if r.skill and flt(r.rating) > 0]


def match(sollicitant: str, functie: str | None = None) -> dict:
	"""Per competentie van de functie de gemiddelde score in procenten, wat nog niet beoordeeld is, wat buiten het
	profiel is beoordeeld, en de match: het gemiddelde over de beoordeelde competenties (None zonder één score).
	Zonder `functie` die van de sollicitant of zijn vacature."""
	functie = functie or functie_van(sollicitant)
	profiel = _profiel(functie)
	per_skill: dict[str, list[float]] = {}
	for r in scores(sollicitant):
		per_skill.setdefault(r.skill, []).append(flt(r.rating))

	def regel(skill):
		waarden = per_skill[skill]
		return {"competentie": skill, "score": flt(sum(waarden) / len(waarden) * 100, 1), "aantal": len(waarden)}

	competenties = [regel(s) for s in profiel if s in per_skill]
	return {
		"functie": functie,
		"competenties": competenties,
		"niet_beoordeeld": [s for s in profiel if s not in per_skill],
		"buiten_profiel": [regel(s) for s in sorted(per_skill) if s not in profiel],
		"match": flt(sum(c["score"] for c in competenties) / len(competenties), 1) if competenties else None,
		"beoordeeld": len(competenties),
		"totaal": len(profiel),
	}


def _gesprekken(sollicitant: str, zonder: str | None = None) -> list[frappe._dict]:
	"""De gesprekken die doorgaan of doorgingen; `zonder` laat een gesprek weg dat net verwijderd wordt."""
	return frappe.get_all("Interview", filters={"job_applicant": sollicitant, "docstatus": ("<", 2), "status": ("!=", "Cancelled"), "name": ("!=", zonder or "")}, fields=["name", "scheduled_on", "status", "interview_type"], order_by="scheduled_on")


def open_acties(sollicitant: str, zonder: str | None = None) -> list[frappe._dict]:
	"""De open vervolgacties uit de gesprekken van de sollicitant, de vroegste eerst (zonder datum achteraan)."""
	gesprekken = [g.name for g in _gesprekken(sollicitant, zonder)]
	if not gesprekken:
		return []
	rijen = frappe.get_all("Vervolgactie", filters={"parenttype": "Interview", "parent": ("in", gesprekken), "status": OPEN}, fields=["name", "parent as gesprek", "actie", "wie", "uiterlijk", "todo"])
	for r in rijen:
		r.wie_naam = frappe.utils.get_fullname(r.wie) if r.wie else ""
	return sorted(rijen, key=lambda r: (r.uiterlijk is None, getdate(r.uiterlijk) if r.uiterlijk else None, r.gesprek))


def _actie_tekst(actie) -> str:
	# Opgeslagen tekst, dus zonder vertaalde woorden: wie hem leest, kan een andere taal hebben dan wie hem schreef.
	return " · ".join(str(d) for d in (actie.actie, actie.wie_naam or actie.wie, formatdate(actie.uiterlijk) if actie.uiterlijk else None) if d)


def bijwerken(sollicitant: str | None, zonder: str | None = None) -> None:
	"""De velden van de match, het laatste gesprek en de volgende actie op de sollicitant opnieuw zetten."""
	if not sollicitant or not frappe.db.exists("Job Applicant", sollicitant) or not frappe.db.has_column("Job Applicant", "xyz_match"):
		return
	frappe.db.set_value("Job Applicant", sollicitant, _velden(sollicitant, zonder=zonder), update_modified=False)


def _velden(sollicitant: str, functie: str | None = None, zonder: str | None = None) -> dict:
	m = match(sollicitant, functie)
	gesprekken = _gesprekken(sollicitant, zonder)
	acties = open_acties(sollicitant, zonder)
	return {
		"xyz_match": m["match"] or 0,
		"xyz_beoordeelde_competenties": m["beoordeeld"],
		"xyz_laatste_gesprek": max((g.scheduled_on for g in gesprekken if g.scheduled_on), default=None),
		"xyz_volgende_actie": _actie_tekst(acties[0]) if acties else None,
	}


def sollicitant(doc, method=None) -> None:
	"""`validate` van Job Applicant: de velden bij, met de functie die nu op het formulier staat."""
	if doc.is_new() or not frappe.db.has_column("Job Applicant", "xyz_match"):
		return
	functie = doc.designation or (frappe.db.get_value("Job Opening", doc.job_title, "designation") if doc.job_title else None)
	doc.update(_velden(doc.name, functie))


def beoordeling(doc, method=None) -> None:
	"""`on_submit` en `on_cancel` van Interview Feedback."""
	bijwerken(doc.job_applicant or frappe.db.get_value("Interview", doc.interview, "job_applicant"))


@frappe.whitelist()
def profiel(sollicitant: str) -> dict:
	"""Voor het formulier van de sollicitant: de match per competentie, de open acties en de assessments."""
	frappe.has_permission("Job Applicant", "read", sollicitant, throw=True)
	uit = match(sollicitant)
	uit["acties"] = open_acties(sollicitant)
	uit["assessments"] = frappe.get_all("Assessment", filters={"sollicitant": sollicitant, "docstatus": ("<", 2)}, fields=["name", "soort", "datum", "uitslag", "docstatus"], order_by="datum desc") if frappe.db.exists("DocType", "Assessment") else []
	return uit


# --- vervolgacties ------------------------------------------------------------------------------------------------


def _omschrijving(doc, rij) -> str:
	naam = frappe.db.get_value("Job Applicant", doc.job_applicant, "applicant_name") or doc.job_applicant
	tekst = _("Vervolgactie uit het gesprek met {0}: {1}").format(naam, rij.actie)
	return tekst + (f"\n\n{rij.opmerking}" if rij.opmerking else "")


def _todo_maken(doc, rij) -> str:
	todo = frappe.get_doc(
		{"doctype": "ToDo", "allocated_to": rij.wie, "reference_type": "Interview", "reference_name": doc.name, "description": _omschrijving(doc, rij), "date": rij.uiterlijk, "status": OPEN, "priority": "Medium", "assigned_by": frappe.session.user}
	)
	todo.flags.xyz_vervolg = True
	todo.insert(ignore_permissions=True)
	if not frappe.has_permission("Interview", "read", doc.name, user=rij.wie) and not frappe.get_system_settings("disable_document_sharing"):
		frappe.share.add_docshare("Interview", doc.name, user=rij.wie, read=1, flags={"ignore_share_permission": True})
	try:
		from frappe.desk.form.assign_to import notify_assignment

		notify_assignment(todo.assigned_by, todo.allocated_to, "Interview", doc.name, action="ASSIGN", description=todo.description)
	except Exception:
		frappe.log_error(title="Werving: melding van een vervolgactie mislukt")
	return todo.name


def _todo_zetten(naam: str, **waarden) -> None:
	todo = frappe.get_doc("ToDo", naam)
	if all(todo.get(k) == v for k, v in waarden.items()):
		return
	todo.update(waarden)
	todo.flags.xyz_vervolg = True
	todo.save(ignore_permissions=True)


def gesprek_bijgewerkt(doc, method=None) -> None:
	"""`on_update` en `on_update_after_submit` van Interview: elke vervolgactie naar haar ToDo, en de sollicitant bij."""
	if doc.meta.has_field("xyz_vervolgacties"):
		vorige = doc.get_doc_before_save()
		nu = {r.todo for r in doc.get("xyz_vervolgacties") or [] if r.todo}
		for rij in vorige.get("xyz_vervolgacties") or [] if vorige else []:
			if rij.todo and rij.todo not in nu and frappe.db.exists("ToDo", rij.todo):
				_todo_zetten(rij.todo, status="Cancelled")
		for rij in doc.get("xyz_vervolgacties") or []:
			_rij_bij(doc, rij)
	bijwerken(doc.job_applicant)


def _rij_bij(doc, rij) -> None:
	todo = rij.todo if rij.todo and frappe.db.exists("ToDo", rij.todo) else None
	if todo and frappe.db.get_value("ToDo", todo, "allocated_to") != rij.wie:
		_todo_zetten(todo, status="Cancelled")  # de actie ligt nu bij een ander
		todo = None
	if rij.status == GEDAAN:
		if todo:
			_todo_zetten(todo, status="Closed")
	elif rij.wie:
		if todo:
			_todo_zetten(todo, status=OPEN, date=getdate(rij.uiterlijk) if rij.uiterlijk else None, description=_omschrijving(doc, rij))
		else:
			todo = _todo_maken(doc, rij)
	if todo != rij.todo:
		rij.todo = todo
		frappe.db.set_value("Vervolgactie", rij.name, "todo", todo, update_modified=False)


def gesprek_weg(doc, method=None) -> None:
	"""`on_cancel` en `on_trash` van Interview: het gesprek gaat niet door, de open taken vervallen."""
	for rij in doc.get("xyz_vervolgacties") or []:
		if rij.todo and frappe.db.get_value("ToDo", rij.todo, "status") == OPEN:
			_todo_zetten(rij.todo, status="Cancelled")
	bijwerken(doc.job_applicant, zonder=doc.name if method == "on_trash" else None)


def todo_bijgewerkt(doc, method=None) -> None:
	"""`on_update` van ToDo: wie de taak van een vervolgactie sluit of heropent, zet de actie op Gedaan of Open."""
	if doc.flags.xyz_vervolg or doc.reference_type != "Interview" or doc.status == "Cancelled":
		return
	rij = frappe.db.get_value("Vervolgactie", {"todo": doc.name, "parenttype": "Interview"}, ["name", "status", "parent"], as_dict=True)
	if not rij:
		return
	status = GEDAAN if doc.status == "Closed" else OPEN
	if rij.status != status:
		frappe.db.set_value("Vervolgactie", rij.name, "status", status)
		bijwerken(frappe.db.get_value("Interview", rij.parent, "job_applicant"))


# --- het overzicht ------------------------------------------------------------------------------------------------


def overzicht(bedrijf: str | None = None, vacature: str | None = None, functie: str | None = None, status: str | None = None) -> list[dict]:
	"""Per sollicitant: vacature, functie, status, match, gesprekken, laatste en volgend gesprek, het laatste
	assessment en de open vervolgacties met bij wie. Per vacature, de beste match eerst."""
	filters = {}
	if vacature:
		filters["job_title"] = vacature
	if status:
		filters["status"] = status
	vacatures = {v.name: v for v in frappe.get_all("Job Opening", fields=["name", "job_title", "company", "designation"])}
	vandaag = getdate(today())
	uit = []
	for s in frappe.get_all("Job Applicant", filters=filters, fields=["name", "applicant_name", "status", "job_title", "designation"]):
		v = vacatures.get(s.job_title) or frappe._dict()
		eigen_functie = s.designation or v.designation
		if bedrijf and v.company != bedrijf:
			continue
		if functie and eigen_functie != functie:
			continue
		m = match(s.name)
		gesprekken = _gesprekken(s.name)
		datums = [getdate(g.scheduled_on) for g in gesprekken if g.scheduled_on]
		acties = open_acties(s.name)
		laatste = frappe.get_all("Assessment", filters={"sollicitant": s.name, "docstatus": 1}, fields=["uitslag", "soort"], order_by="datum desc", limit=1) if frappe.db.exists("DocType", "Assessment") else []
		uit.append(
			{
				"bedrijf": v.company,
				"vacature": s.job_title,
				"vacature_titel": v.job_title,
				"functie": eigen_functie,
				"sollicitant": s.name,
				"naam": s.applicant_name,
				"status": s.status,
				"match": m["match"],
				"beoordeeld": f"{m['beoordeeld']} / {m['totaal']}" if m["totaal"] else "",
				"niet_beoordeeld": ", ".join(m["niet_beoordeeld"]),
				"gesprekken": len(gesprekken),
				"laatste_gesprek": max((d for d in datums if d <= vandaag), default=None),
				"volgend_gesprek": min((d for d in datums if d > vandaag), default=None),
				"assessment": f"{_(laatste[0].uitslag)} ({_(laatste[0].soort)})" if laatste and laatste[0].uitslag else "",
				"open_acties": len(acties),
				"bij_wie": ", ".join(dict.fromkeys(a.wie_naam or a.wie for a in acties)),
			}
		)
	return sorted(uit, key=lambda r: (r["vacature_titel"] or r["vacature"] or "~", r["vacature"] or "~", -(r["match"] if r["match"] is not None else -1), r["naam"] or ""))
