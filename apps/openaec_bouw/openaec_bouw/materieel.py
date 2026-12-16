"""Materieel: eigen materieel en gereedschap, wie het heeft, de keuring en wat het een project kost.

- **Materieelsoort**: de soort (rolsteiger, hoogwerker, boorhamer) met om de hoeveel maanden het gekeurd wordt en wat
  het per werkdag kost, intern en bij verhuur.
- **Materieel**: één stuk, met een eigen nummer en een QR-sticker (`codes.py`, soort `g`). Het stuk weet waar het
  thuishoort, wie het nu heeft en of de keuring nog geldt.
- **Materieeluitgifte**: van wanneer tot wanneer een stuk op een project, bij een medewerker of bij een klant was.
  Eén uitgifte tegelijk per stuk. `geef_uit` en `neem_terug` doen het vanaf de telefoon: scan de sticker, kies het
  project, klaar.
- **Keuring**: de keuringen staan op het stuk; de laatste bepaalt de stand. Wat is afgekeurd of waarvan de keuring is
  verlopen, wordt niet uitgegeven. De beheerder krijgt 30 en 7 dagen vooraf en op de dag zelf een melding (`dagelijks`).
- **Doorbelasten**: een uitgifte op een project kost werkdagen maal het dagtarief (`kosten_project`); de
  projectbewaking telt dat mee als materieel. Verhuur aan een klant wordt een conceptfactuur (`verhuurfactuur`).

Groot materieel dat in de boekhouding een activum is, verwijst daarnaar; de afschrijving blijft die van ERPNext.
"""

from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import add_days, add_months, cint, date_diff, flt, getdate, today

from openaec_bouw import keuringen

MODULE = "materieel"
MELDEN = (30, 7, 0)
# Wie materieel mag meenemen en terugbrengen: iedereen die bij het bedrijf werkt.
MEENEMEN = {"Employee", "Magazijnmedewerker", "Stock User", "Stock Manager", "Projects User", "Projects Manager", "System Manager"}
NIET_UIT = ("Verlopen", "Afgekeurd")


def werkdagen(van, tot) -> int:
	"""Maandag tot en met vrijdag, van en tot meegeteld; minstens één."""
	dag, eind, aantal = getdate(van), getdate(tot), 0
	while dag <= eind:
		aantal += dag.weekday() < 5
		dag += timedelta(days=1)
	return max(aantal, 1)


def _soort(naam: str | None) -> frappe._dict:
	return (frappe.db.get_value("Materieelsoort", naam, ["keuring_maanden", "dagtarief", "verhuurtarief", "artikel"], as_dict=True) if naam else None) or frappe._dict()


def tarief(stuk, verhuur: bool = False) -> float:
	veld = "verhuurtarief" if verhuur else "dagtarief"
	return flt(stuk.get(veld)) or flt(_soort(stuk.soort).get(veld))


def _open(materieel: str | None, zonder: str | None = None):
	if not materieel:
		return None
	return frappe.db.get_value("Materieeluitgifte", {"materieel": materieel, "status": "Loopt", "name": ("!=", zonder or "")}, ["name", "project", "klant", "medewerker", "van"], as_dict=True)


# --- het stuk ---------------------------------------------------------------------------------------------------


def _keuring(doc, op=None) -> None:
	maanden = cint(doc.keuring_maanden) or cint(_soort(doc.soort).keuring_maanden)
	rijen = sorted(doc.get("keuringen") or [], key=lambda r: getdate(r.datum))
	for idx, r in enumerate(rijen, start=1):
		r.idx = idx
		if not r.geldig_tot and maanden and r.uitslag != "Afgekeurd":
			r.geldig_tot = add_days(add_months(r.datum, maanden), -1)
	doc.keuringen = rijen
	if not rijen:
		doc.keuring_status, doc.keuring_tot = ("Niet gekeurd" if maanden else None), None
		return
	laatste = rijen[-1]
	doc.keuring_status = keuringen.status(laatste.uitslag, laatste.geldig_tot, op)
	doc.keuring_tot = laatste.geldig_tot if laatste.uitslag != "Afgekeurd" else None


def reken(doc) -> None:
	_keuring(doc)
	uit = _open(doc.name) if not doc.is_new() else None
	if uit and doc.status == "Beschikbaar":
		doc.status = "Uitgegeven"
	elif not uit and doc.status == "Uitgegeven":
		doc.status = "Beschikbaar"
	if doc.status == "Afgevoerd" and uit:
		frappe.throw(_("Dit materieel is nog uitgegeven; neem het eerst terug."))


def werk_stuk_bij(materieel: str | None, zonder: str | None = None) -> None:
	"""Na een uitgifte of teruggave: het stuk weet waar het is."""
	if not materieel or not frappe.db.exists("Materieel", materieel):
		return
	uit = _open(materieel, zonder)
	status = frappe.db.get_value("Materieel", materieel, "status")
	waarden = {"uitgifte": uit.name if uit else None, "project": uit.project if uit else None, "klant": uit.klant if uit else None, "medewerker": uit.medewerker if uit else None, "sinds": uit.van if uit else None}
	if status in ("Beschikbaar", "Uitgegeven"):
		waarden["status"] = "Uitgegeven" if uit else "Beschikbaar"
	frappe.db.set_value("Materieel", materieel, waarden, update_modified=False)


# --- uitgifte ---------------------------------------------------------------------------------------------------


def reken_uitgifte(doc) -> None:
	if not (doc.project or doc.medewerker or doc.klant):
		frappe.throw(_("Zeg waar het heen gaat: een project, een medewerker of een klant."))
	if doc.tot and getdate(doc.tot) < getdate(doc.van):
		frappe.throw(_("Tot en met ligt voor van."))
	doc.status = "Terug" if doc.tot else "Loopt"
	if doc.status == "Loopt" and _open(doc.materieel, doc.name):
		frappe.throw(_("Dit materieel is al uitgegeven."))
	if not flt(doc.dagtarief):
		doc.dagtarief = tarief(frappe.get_doc("Materieel", doc.materieel), verhuur=bool(doc.klant))
	doc.dagen = werkdagen(doc.van, doc.tot or max(getdate(today()), getdate(doc.van)))
	doc.bedrag = flt(doc.dagen) * flt(doc.dagtarief)


def _vereis_meenemen() -> None:
	if frappe.session.user == "Guest" or not MEENEMEN & set(frappe.get_roles()):
		frappe.throw(_("Je mag geen materieel meenemen of terugbrengen."), frappe.PermissionError)


def _eigen_medewerker() -> str | None:
	return frappe.db.get_value("Employee", {"user_id": frappe.session.user, "status": "Active"}, "name")


@frappe.whitelist(methods=["POST"])
def geef_uit(materieel: str, project: str | None = None, medewerker: str | None = None, klant: str | None = None, datum: str | None = None) -> dict:
	"""Neem een stuk mee: naar een project, voor een klant, of op naam van een medewerker. Zonder iets erbij is het
	voor wie het meeneemt."""
	_vereis_meenemen()
	stuk = frappe.get_doc("Materieel", materieel)
	if stuk.status in ("In onderhoud", "Afgevoerd"):
		frappe.throw(_("{0} is niet beschikbaar: {1}.").format(stuk.naam, _(stuk.status)))
	_keuring(stuk)
	if stuk.keuring_status in NIET_UIT:
		frappe.throw(_("{0} mag niet gebruikt worden: de keuring is {1}.").format(stuk.naam, _(stuk.keuring_status).lower()))
	uit = _open(materieel)
	if uit:
		frappe.throw(_("{0} is al uitgegeven sinds {1}.").format(stuk.naam, frappe.utils.formatdate(uit.van)))
	medewerker = medewerker or _eigen_medewerker()
	doc = frappe.get_doc({"doctype": "Materieeluitgifte", "materieel": materieel, "project": project or None, "medewerker": medewerker, "klant": klant or None, "van": datum or today()})
	doc.insert(ignore_permissions=True)
	return stand(materieel)


@frappe.whitelist(methods=["POST"])
def neem_terug(materieel: str, datum: str | None = None, opmerking: str | None = None) -> dict:
	"""Het stuk is terug: de uitgifte sluit en het stuk is weer beschikbaar."""
	_vereis_meenemen()
	uit = _open(materieel)
	if not uit:
		frappe.throw(_("Dit materieel is niet uitgegeven."))
	doc = frappe.get_doc("Materieeluitgifte", uit.name)
	doc.tot = max(getdate(datum or today()), getdate(doc.van))
	if opmerking:
		doc.opmerking = "\n".join(x for x in (doc.opmerking, opmerking) if x)
	doc.save(ignore_permissions=True)
	return stand(materieel)


def stand(materieel: str) -> dict:
	"""Wat de sticker laat zien: wat het is, wie het heeft, waar het is en hoe het met de keuring staat."""
	s = frappe.db.get_value(
		"Materieel", materieel, ["name", "naam", "nummer", "soort", "bedrijf", "status", "thuis", "project", "klant", "medewerker_naam", "sinds", "keuring_status", "keuring_tot", "foto"], as_dict=True
	)
	if not s:
		frappe.throw(_("Dit materieel staat hier niet (meer)."), frappe.DoesNotExistError)
	s.projectnaam = frappe.db.get_value("Project", s.project, "project_name") if s.project else None
	s.thuis_naam = frappe.db.get_value("Warehouse", s.thuis, "warehouse_name") if s.thuis else None
	s.mag_uit = s.status == "Beschikbaar" and s.keuring_status not in NIET_UIT
	return s


@frappe.whitelist()
def bekijk(materieel: str) -> dict:
	_vereis_meenemen()
	return stand(materieel)


# --- kosten -----------------------------------------------------------------------------------------------------


def kosten_project(project: str, tot=None) -> float:
	"""Wat het eigen materieel een project heeft gekost tot en met een datum: werkdagen maal het dagtarief."""
	tot, totaal = getdate(tot or today()), 0.0
	for u in frappe.get_all("Materieeluitgifte", filters={"project": project, "klant": ("is", "not set"), "van": ("<=", tot)}, fields=["van", "tot", "dagtarief"]):
		totaal += werkdagen(u.van, min(getdate(u.tot), tot) if u.tot else tot) * flt(u.dagtarief)
	return totaal


@frappe.whitelist(methods=["POST"])
def verhuurfactuur(uitgifte: str) -> str:
	"""De verhuur aan een klant op een conceptfactuur: werkdagen maal het verhuurtarief."""
	frappe.has_permission("Sales Invoice", "create", throw=True)
	u = frappe.get_doc("Materieeluitgifte", uitgifte)
	if not u.klant:
		frappe.throw(_("Deze uitgifte is geen verhuur aan een klant."))
	if u.status != "Terug":
		frappe.throw(_("Factureer als het materieel terug is."))
	if u.verkoopfactuur and frappe.db.exists("Sales Invoice", u.verkoopfactuur):
		frappe.throw(_("Deze verhuur staat al op factuur {0}.").format(u.verkoopfactuur))
	stuk = frappe.db.get_value("Materieel", u.materieel, ["naam", "soort"], as_dict=True)
	artikel = _soort(stuk.soort).artikel
	regel = {"qty": u.dagen, "rate": u.dagtarief, "project": u.project, "description": _("Huur {0} van {1} tot en met {2}").format(stuk.naam, frappe.utils.formatdate(u.van), frappe.utils.formatdate(u.tot))}
	if artikel:
		regel["item_code"] = artikel
	else:
		opbrengst = frappe.get_cached_value("Company", u.bedrijf, "default_income_account")
		if not opbrengst:
			frappe.throw(_("Het bedrijf heeft geen standaard opbrengstrekening."))
		regel.update({"item_name": _("Huur {0}").format(stuk.soort), "income_account": opbrengst})
	factuur = frappe.get_doc({"doctype": "Sales Invoice", "company": u.bedrijf, "customer": u.klant, "project": u.project, "items": [regel]})
	factuur.run_method("set_missing_values")
	factuur.insert()
	u.db_set("verkoopfactuur", factuur.name)
	return factuur.name


# --- elke dag ---------------------------------------------------------------------------------------------------


def _beheerders() -> list[str]:
	return frappe.get_all("Has Role", filters={"role": "Stock Manager", "parenttype": "User", "parent": ("not in", frappe.STANDARD_USERS)}, pluck="parent", distinct=True)


def bijwerken(op=None) -> dict:
	"""De stand van elke keuring volgt de datum; wat binnenkort verloopt, meldt zich bij de beheerder."""
	vandaag, gemeld, bijgewerkt = getdate(op or today()), 0, 0
	for naam in frappe.get_all("Materieel", filters={"status": ("!=", "Afgevoerd")}, pluck="name"):
		doc = frappe.get_doc("Materieel", naam)
		oud = doc.keuring_status
		_keuring(doc, vandaag)
		if doc.keuring_status != oud:
			frappe.db.set_value("Materieel", naam, "keuring_status", doc.keuring_status, update_modified=False)
			bijgewerkt += 1
		if not doc.keuring_tot or doc.keuring_status == "Afgekeurd":
			continue
		over = date_diff(doc.keuring_tot, vandaag)
		if over not in MELDEN:
			continue
		tekst = _("De keuring van {0} verloopt vandaag").format(doc.naam) if over == 0 else _("De keuring van {0} verloopt over {1} dagen").format(doc.naam, over)
		for gebruiker in _beheerders():
			frappe.get_doc({"doctype": "Notification Log", "for_user": gebruiker, "type": "Alert", "document_type": "Materieel", "document_name": naam, "subject": tekst}).insert(ignore_permissions=True)
			gemeld += 1
	return {"bijgewerkt": bijgewerkt, "gemeld": gemeld}


def dagelijks() -> None:
	if frappe.db.table_exists("Materieel"):
		bijwerken()
