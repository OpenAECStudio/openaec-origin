"""Inhoudingen en bankgaranties: het geld dat tijdens en na een werk blijft staan als zekerheid.

Een **inhouding** (retentie) is het deel van een termijn dat de opdrachtgever pas betaalt na de onderhoudstermijn, en
het deel dat de aannemer op zijn beurt op een onderaannemer inhoudt. Op het project staat het percentage, het maximum
over het hele werk en de datum waarop de inhouding vrijvalt (het einde van de onderhoudstermijn); op de verkoop- en de
inkoopfactuur staat wat er op die factuur is ingehouden en of het is vrijgegeven. Een verkoopfactuur op een project
met een percentage krijgt een voorstel, tot het maximum van het project; wie het bedrag zelf invult, houdt zijn bedrag.

Een **Bankgarantie** is de zekerheid die daarvoor in de plaats komt of ernaast staat: afgegeven aan een opdrachtgever
of ontvangen van een onderaannemer of leverancier, als bankgarantie, concerngarantie, borgtocht of waarborgsom. Een
lopende garantie tot een einddatum gaat na die datum op Verlopen (`dagelijks`), en de eigenaar krijgt 30 dagen vooraf
een melding.

**Er wordt niets in het grootboek geboekt.** Dit is een register naast de facturen: het openstaande bedrag van een
factuur en de boekingen blijven zoals ERPNext ze maakt. `overzicht` telt per project op wat er bij opdrachtgevers
staat, wat er op onderaannemers is ingehouden, wat is vrijgegeven, wat wanneer vrijvalt en welke garanties lopen.
Conceptfacturen tellen mee; geannuleerde niet.
"""

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, flt, formatdate, getdate, today

LOPEND = ("Aangevraagd", "Lopend")
MELDEN = (30,)  # dagen voor de einddatum van een garantie
PARTIJ = {"Afgegeven aan opdrachtgever": "Customer", "Ontvangen van onderaannemer of leverancier": "Supplier"}
FACTUREN = ("Sales Invoice", "Purchase Invoice")


def _factuurvelden(na: str) -> list[dict]:
	return [
		{"fieldname": "xyz_sectie_inhouding", "fieldtype": "Section Break", "label": "Inhouding (retentie)", "insert_after": na, "collapsible": 1},
		{"fieldname": "xyz_inhouding_bedrag", "fieldtype": "Currency", "label": "Ingehouden bedrag", "insert_after": "xyz_sectie_inhouding", "options": "currency", "no_copy": 1,
		 "description": "Wat op deze factuur wordt ingehouden tot het einde van de onderhoudstermijn. Een register: er wordt niets mee geboekt."},
		{"fieldname": "xyz_kolom_inhouding", "fieldtype": "Column Break", "insert_after": "xyz_inhouding_bedrag"},
		{"fieldname": "xyz_inhouding_vrijgegeven", "fieldtype": "Check", "label": "Inhouding vrijgegeven", "insert_after": "xyz_kolom_inhouding", "allow_on_submit": 1, "no_copy": 1},
		{"fieldname": "xyz_inhouding_vrijgegeven_op", "fieldtype": "Date", "label": "Vrijgegeven op", "insert_after": "xyz_inhouding_vrijgegeven", "allow_on_submit": 1, "no_copy": 1,
		 "depends_on": "xyz_inhouding_vrijgegeven"},
	]


VELDEN = {
	"Project": [
		{"fieldname": "xyz_sectie_inhouding", "fieldtype": "Section Break", "label": "Inhouding (retentie)", "insert_after": "per_gross_margin", "collapsible": 1},
		{"fieldname": "xyz_inhouding_percentage", "fieldtype": "Percent", "label": "Inhouding (%)", "insert_after": "xyz_sectie_inhouding",
		 "description": "Het deel van elke termijn dat de opdrachtgever inhoudt. Een verkoopfactuur op dit project krijgt het als voorstel."},
		{"fieldname": "xyz_inhouding_maximum", "fieldtype": "Currency", "label": "Maximum van de inhouding", "insert_after": "xyz_inhouding_percentage",
		 "description": "Het hoogste bedrag dat over het hele werk wordt ingehouden; leeg is zonder maximum."},
		{"fieldname": "xyz_kolom_inhouding", "fieldtype": "Column Break", "insert_after": "xyz_inhouding_maximum"},
		{"fieldname": "xyz_inhouding_vrijval", "fieldtype": "Date", "label": "Inhouding valt vrij op", "insert_after": "xyz_kolom_inhouding",
		 "description": "Het einde van de onderhoudstermijn."},
	],
	"Sales Invoice": _factuurvelden("outstanding_amount"),
	"Purchase Invoice": _factuurvelden("outstanding_amount"),
}


def na_migratie() -> None:
	if "erpnext" in frappe.get_installed_apps():
		from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

		create_custom_fields(VELDEN, update=True)


# --- de inhouding op een factuur --------------------------------------------------------------------------------


def voorstel(project: str, grondslag: float, zonder: str | None = None) -> float:
	"""Wat er volgens het project op een termijn van `grondslag` (zonder btw) wordt ingehouden: het percentage, tot
	het maximum over alle verkoopfacturen van het project samen (`zonder`: de factuur zelf)."""
	p = frappe.db.get_value("Project", project, ["xyz_inhouding_percentage", "xyz_inhouding_maximum"], as_dict=True)
	if not p or flt(p.xyz_inhouding_percentage) <= 0 or flt(grondslag) <= 0:
		return 0.0
	bedrag = flt(flt(grondslag) * flt(p.xyz_inhouding_percentage) / 100, 2)
	if flt(p.xyz_inhouding_maximum) > 0:
		al = frappe.get_all("Sales Invoice", filters={"project": project, "docstatus": ("<", 2), "name": ("!=", zonder or "")}, fields=[{"SUM": "xyz_inhouding_bedrag", "as": "totaal"}])
		bedrag = max(min(bedrag, flt(p.xyz_inhouding_maximum) - flt(al[0].totaal if al else 0)), 0)
	return flt(bedrag, 2)


def _controleer(doc) -> None:
	"""Het bedrag is niet negatief en niet hoger dan de factuur; de datum volgt het vinkje."""
	bedrag = flt(doc.get("xyz_inhouding_bedrag"))
	if not doc.get("is_return"):
		if bedrag < 0:
			frappe.throw(_("Een ingehouden bedrag is niet negatief"))
		if bedrag and bedrag > abs(flt(doc.grand_total)) + 0.005:
			frappe.throw(_("De inhouding ({0}) is hoger dan het bedrag van de factuur").format(frappe.utils.fmt_money(bedrag, currency=doc.currency)))
	vrijgave(doc)


def vrijgave(doc, method=None) -> None:
	"""Het vinkje en de datum horen bij elkaar: vrijgegeven zonder datum is vandaag, en zonder vinkje is er geen datum.
	Loopt ook op een geboekte factuur (`before_update_after_submit`): vrijgeven kan na het boeken."""
	if not doc.meta.has_field("xyz_inhouding_vrijgegeven"):
		return
	if doc.xyz_inhouding_vrijgegeven:
		if not flt(doc.xyz_inhouding_bedrag):
			frappe.throw(_("Er is op deze factuur niets ingehouden om vrij te geven"))
		doc.xyz_inhouding_vrijgegeven_op = doc.xyz_inhouding_vrijgegeven_op or today()
	else:
		doc.xyz_inhouding_vrijgegeven_op = None


def verkoopfactuur(doc, method=None) -> None:
	"""Sales Invoice (validate): het voorstel uit het percentage van het project, alleen als het veld leeg is en de
	factuur nieuw is of een ander project kreeg. Wie het bedrag daarna op nul zet, houdt nul."""
	if not doc.meta.has_field("xyz_inhouding_bedrag"):
		return
	if doc.project and not doc.is_return and not flt(doc.xyz_inhouding_bedrag) and (doc.is_new() or doc.has_value_changed("project")):
		doc.xyz_inhouding_bedrag = voorstel(doc.project, doc.net_total, zonder=doc.name)
	_controleer(doc)


def inkoopfactuur(doc, method=None) -> None:
	"""Purchase Invoice (validate): alleen de controle; wat op een onderaannemer wordt ingehouden, vult de administratie in."""
	if doc.meta.has_field("xyz_inhouding_bedrag"):
		_controleer(doc)


# --- de garantie ------------------------------------------------------------------------------------------------


def reken(doc) -> None:
	"""Bankgarantie (validate): de naam van de partij, de kosten per jaar en de datums. De soort partij (klant of
	leverancier) kiest het formulier uit de richting; Frappe eist haar bij een gekozen partij al voor `validate`."""
	if doc.partij_soort and doc.partij_soort not in ("Customer", "Supplier"):
		frappe.throw(_("De partij van een garantie is een klant of een leverancier"))
	if doc.partij_soort and doc.partij and not doc.partij_naam:
		doc.partij_naam = frappe.db.get_value(doc.partij_soort, doc.partij, "customer_name" if doc.partij_soort == "Customer" else "supplier_name")
	if not doc.partij_naam:
		frappe.throw(_("Kies een partij of vul de naam van de partij in"))
	if flt(doc.bedrag) <= 0:
		frappe.throw(_("Het bedrag van een garantie is hoger dan nul"))
	if doc.looptijd == "Tot een einddatum" and not doc.einddatum:
		frappe.throw(_("Een garantie tot een einddatum heeft een einddatum"))
	if doc.einddatum and doc.ingangsdatum and getdate(doc.einddatum) < getdate(doc.ingangsdatum):
		frappe.throw(_("De einddatum ligt voor de ingangsdatum"))
	if not doc.bedrijf and doc.project:
		doc.bedrijf = frappe.db.get_value("Project", doc.project, "company")
	doc.kosten_per_jaar = flt(flt(doc.bedrag) * flt(doc.provisie) / 100, 2)


def dagelijks(op=None) -> dict:
	"""Een lopende garantie tot een einddatum gaat na die datum op Verlopen; 30 dagen voor de einddatum krijgt de
	eigenaar een melding. Een garantie tot de oplevering of het einde van de onderhoudstermijn verloopt niet vanzelf:
	haar einddatum is een verwachting, alleen voor de melding. Geeft de aantallen."""
	uit = {"verlopen": 0, "meldingen": 0}
	if not frappe.db.exists("DocType", "Bankgarantie"):
		return uit
	vandaag = getdate(op or today())
	for naam in frappe.get_all("Bankgarantie", filters=[["status", "=", "Lopend"], ["looptijd", "=", "Tot een einddatum"], ["einddatum", "is", "set"], ["einddatum", "<", vandaag]], pluck="name"):
		doc = frappe.get_doc("Bankgarantie", naam)
		doc.status = "Verlopen"
		doc.save(ignore_permissions=True)
		uit["verlopen"] += 1
	for dagen in MELDEN:
		for g in frappe.get_all("Bankgarantie", filters={"status": "Lopend", "einddatum": add_days(vandaag, dagen)}, fields=["name", "owner", "soort", "partij_naam", "bedrag", "einddatum"]):
			if not frappe.db.get_value("User", g.owner, "enabled"):
				continue
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"for_user": g.owner,
					"type": "Alert",
					"document_type": "Bankgarantie",
					"document_name": g.name,
					"subject": _("Over {0} dagen verloopt de {1} van {2} ({3}), op {4}").format(dagen, _(g.soort).lower(), g.partij_naam, frappe.utils.fmt_money(g.bedrag, currency="EUR"), formatdate(g.einddatum)),
				}
			).insert(ignore_permissions=True)
			uit["meldingen"] += 1
	return uit


# --- het overzicht ----------------------------------------------------------------------------------------------


def _ingehouden(doctype: str, bedrijf: str | None, project: str | None) -> dict:
	"""Per project wat er op de facturen van dit soort open staat en wat is vrijgegeven."""
	if not frappe.db.has_column(doctype, "xyz_inhouding_bedrag"):
		return {}
	waar, waarden = ["docstatus < 2", "coalesce(xyz_inhouding_bedrag, 0) != 0"], []
	if bedrijf:
		waar.append("company = %s")
		waarden.append(bedrijf)
	if project:
		waar.append("project = %s")
		waarden.append(project)
	rijen = frappe.db.sql(
		f"""select coalesce(project, '') as project,
			sum(case when xyz_inhouding_vrijgegeven = 1 then 0 else xyz_inhouding_bedrag end) as open_,
			sum(case when xyz_inhouding_vrijgegeven = 1 then xyz_inhouding_bedrag else 0 end) as vrij,
			count(*) as facturen
		from `tab{doctype}` where {' and '.join(waar)} group by coalesce(project, '')""",
		waarden,
		as_dict=True,
	)
	return {r.project: r for r in rijen}


@frappe.whitelist()
def overzicht(bedrijf: str | None = None, project: str | None = None) -> dict:
	"""Per project: ingehouden bij opdrachtgevers (te ontvangen), ingehouden op onderaannemers (te betalen), wat is
	vrijgegeven, wanneer de inhouding vrijvalt, en de lopende garanties. `vervalt` zet alles wat nog vrijvalt of
	afloopt op datum. Een register: de bedragen komen van de velden op de facturen, niet uit het grootboek."""
	frappe.has_permission("Bankgarantie", "read", throw=True)
	verkoop, inkoop = _ingehouden("Sales Invoice", bedrijf, project), _ingehouden("Purchase Invoice", bedrijf, project)
	filters = {"status": ("in", LOPEND)}
	if bedrijf:
		filters["bedrijf"] = bedrijf
	if project:
		filters["project"] = project
	garanties = frappe.get_all(
		"Bankgarantie",
		filters=filters,
		fields=["name", "soort", "richting", "status", "partij_naam", "project", "bedrijf", "bank", "garantienummer", "bedrag", "ingangsdatum", "looptijd", "einddatum", "kosten_per_jaar"],
		order_by="einddatum asc",
	)
	per_project: dict[str, list] = {}
	for g in garanties:
		per_project.setdefault(g.project or "", []).append(g)
	namen = sorted({*verkoop, *inkoop, *per_project} - {""})
	velden = ["name", "project_name", "company", "status"] + [v for v in ("xyz_inhouding_percentage", "xyz_inhouding_maximum", "xyz_inhouding_vrijval") if frappe.db.has_column("Project", v)]
	# Alleen de projecten waar de gebruiker bij mag.
	gegevens = {p.name: p for p in frappe.get_list("Project", filters={"name": ("in", namen or [""])}, fields=velden, limit_page_length=0)}
	projecten, vervalt = [], []
	for naam in [n for n in namen if n in gegevens] + ([""] if "" in {*verkoop, *inkoop, *per_project} and not project else []):
		p = gegevens.get(naam) or frappe._dict()
		v, i = verkoop.get(naam) or frappe._dict(), inkoop.get(naam) or frappe._dict()
		rij = {
			"project": naam or None,
			"naam": p.project_name or _("Zonder project"),
			"bedrijf": p.company,
			"percentage": flt(p.xyz_inhouding_percentage),
			"maximum": flt(p.xyz_inhouding_maximum),
			"vrijval": p.xyz_inhouding_vrijval,
			"te_ontvangen": flt(v.open_, 2),
			"te_betalen": flt(i.open_, 2),
			"vrijgegeven_ontvangen": flt(v.vrij, 2),
			"vrijgegeven_betaald": flt(i.vrij, 2),
			"garanties": per_project.get(naam, []),
		}
		projecten.append(rij)
		for soort, bedrag in ((_("Inhouding bij de opdrachtgever"), rij["te_ontvangen"]), (_("Inhouding op onderaannemers"), rij["te_betalen"])):
			if bedrag:
				vervalt.append({"datum": rij["vrijval"], "soort": soort, "project": rij["project"], "naam": rij["naam"], "bedrag": bedrag})
		for g in rij["garanties"]:
			vervalt.append({"datum": g.einddatum, "soort": _(g.soort), "project": rij["project"], "naam": g.partij_naam, "bedrag": flt(g.bedrag), "garantie": g.name})
	vervalt.sort(key=lambda r: (r["datum"] is None, getdate(r["datum"]) if r["datum"] else None, r["naam"] or ""))
	zichtbaar = [g for p in projecten for g in p["garanties"]]
	return {
		"projecten": projecten,
		"vervalt": vervalt,
		"totaal": {
			"te_ontvangen": flt(sum(p["te_ontvangen"] for p in projecten), 2),
			"te_betalen": flt(sum(p["te_betalen"] for p in projecten), 2),
			"vrijgegeven_ontvangen": flt(sum(p["vrijgegeven_ontvangen"] for p in projecten), 2),
			"vrijgegeven_betaald": flt(sum(p["vrijgegeven_betaald"] for p in projecten), 2),
			"garanties_afgegeven": flt(sum(flt(g.bedrag) for g in zichtbaar if PARTIJ.get(g.richting) == "Customer"), 2),
			"garanties_ontvangen": flt(sum(flt(g.bedrag) for g in zichtbaar if PARTIJ.get(g.richting) == "Supplier"), 2),
		},
	}


def verloopt_binnenkort(dagen: int = 30, op=None) -> list:
	"""De lopende garanties die binnen `dagen` aflopen of al voorbij hun einddatum zijn (voor de lijst nog te doen)."""
	tot = add_days(getdate(op or today()), dagen)
	return frappe.get_all("Bankgarantie", filters=[["status", "=", "Lopend"], ["einddatum", "is", "set"], ["einddatum", "<=", tot]], fields=["name", "owner", "soort", "partij_naam", "bedrag", "einddatum"], order_by="einddatum asc", limit=100)


def vrij_te_geven(dagen: int = 30, op=None) -> list:
	"""Projecten waarvan de inhouding binnen `dagen` vrijvalt of al vrij had moeten vallen, met wat er nog bij de
	opdrachtgever staat."""
	if not frappe.db.has_column("Project", "xyz_inhouding_vrijval") or not frappe.db.has_column("Sales Invoice", "xyz_inhouding_bedrag"):
		return []
	return frappe.db.sql(
		"""select p.name, p.project_name, p.xyz_inhouding_vrijval as vrijval, sum(s.xyz_inhouding_bedrag) as bedrag
		from `tabProject` p join `tabSales Invoice` s on s.project = p.name
		where p.xyz_inhouding_vrijval <= %s and s.docstatus < 2 and coalesce(s.xyz_inhouding_vrijgegeven, 0) = 0 and coalesce(s.xyz_inhouding_bedrag, 0) > 0
		group by p.name, p.project_name, p.xyz_inhouding_vrijval order by p.xyz_inhouding_vrijval limit 100""",
		(add_days(getdate(op or today()), dagen),),
		as_dict=True,
	)


def project_dashboard(data: dict) -> dict:
	"""De garanties en de vragen bij de verbindingen van een project."""
	data = frappe._dict(data or {})
	data.setdefault("transactions", [])
	data["transactions"].append({"label": _("Garanties en vragen"), "items": ["Bankgarantie", "Projectvraag"]})
	return data
