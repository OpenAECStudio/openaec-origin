"""Projectbewaking: budget tegen werkelijk, en de prognose einde werk.

Een `Projectbewaking` is de stand van één project op een peildatum. Per kostensoort staat er het budget, wat er
werkelijk is uitgegeven, wat besteld en nog niet gefactureerd is, en wat er naar verwachting nog bij komt. Daaruit volgt
de prognose einde werk, de afwijking van het budget en het verwachte resultaat.

- **Werkelijk** komt uit de administratie: de uren van het project tegen kostprijs (Arbeid) en de inkoopfacturen op
  het project, verdeeld naar de grootboekrekening van de regel (`REKENINGEN`: 70 materiaal, 71 onderaanneming,
  72 inhuur, 73 materieel; de rest overig).
  Wat uit het magazijn op het project is gepakt (uitgifte met de scanner), telt mee als materiaal.
- **Verplicht** komt uit de inkooporders op het project: besteld en nog niet gefactureerd.
- **Budget** en **nog te besteden** vult de projectleider in. Een nieuwe stand neemt ze over van de vorige stand van
  hetzelfde project (`nieuw`); zonder invoer is "nog te besteden" wat er van het budget over is.
- **Concepten tellen mee**: een factuur die nog niet geboekt is, is wel uitgegeven. Geannuleerd telt niet.

Een vastgestelde stand rekent niet meer opnieuw: zo blijft de rapportage van de maand zoals ze was.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, today

SOORTEN = ("Arbeid", "Materiaal", "Onderaanneming", "Inhuur", "Materieel", "Overig")
# De eerste twee cijfers van de grootboekrekening → kostensoort. Wat er niet bij staat, is Overig.
REKENINGEN = {"70": "Materiaal", "71": "Onderaanneming", "72": "Inhuur", "73": "Materieel"}


def _soort(rekening: str | None, nummers: dict) -> str:
	return REKENINGEN.get((nummers.get(rekening) or "")[:2], "Overig")


def cijfers(project: str, tot=None) -> frappe._dict:
	"""Werkelijk en verplicht per kostensoort en wat er gefactureerd is, tot en met de peildatum."""
	tot = getdate(tot or today())
	werkelijk, verplicht = dict.fromkeys(SOORTEN, 0.0), dict.fromkeys(SOORTEN, 0.0)
	uren = frappe.db.sql(
		"""select coalesce(sum(d.costing_amount), 0) from `tabTimesheet Detail` d join `tabTimesheet` t on t.name = d.parent
		where d.project = %s and t.docstatus < 2 and date(d.from_time) <= %s""",
		(project, tot),
	)
	werkelijk["Arbeid"] = flt(uren[0][0])
	facturen = frappe.db.sql(
		"""select i.expense_account, sum(i.base_net_amount) from `tabPurchase Invoice Item` i join `tabPurchase Invoice` p on p.name = i.parent
		where coalesce(nullif(i.project, ''), p.project) = %s and p.docstatus < 2 and p.posting_date <= %s group by i.expense_account""",
		(project, tot),
	)
	orders = frappe.db.sql(
		"""select i.expense_account, sum(greatest(i.base_net_amount - i.billed_amt, 0)) from `tabPurchase Order Item` i join `tabPurchase Order` p on p.name = i.parent
		where coalesce(nullif(i.project, ''), p.project) = %s and p.docstatus < 2 and p.status != 'Closed' and p.transaction_date <= %s group by i.expense_account""",
		(project, tot),
	)
	rekeningen = [r[0] for r in (*facturen, *orders) if r[0]]
	nummers = dict(frappe.get_all("Account", filters={"name": ("in", rekeningen or [""])}, fields=["name", "account_number"], as_list=True))
	for rekening, bedrag in facturen:
		werkelijk[_soort(rekening, nummers)] += flt(bedrag)
	for rekening, bedrag in orders:
		verplicht[_soort(rekening, nummers)] += flt(bedrag)
	# Wat uit het magazijn op het project is gepakt, is materiaal: de inkoop daarvan stond op voorraad, niet op het project.
	gepakt = frappe.db.sql(
		"""select coalesce(sum(case when se.purpose = 'Material Issue' then d.amount else -d.amount end), 0)
		from `tabStock Entry Detail` d join `tabStock Entry` se on se.name = d.parent
		where se.docstatus = 1 and se.purpose in ('Material Issue', 'Material Receipt') and coalesce(nullif(d.project, ''), se.project) = %s and se.posting_date <= %s""",
		(project, tot),
	)
	werkelijk["Materiaal"] += flt(gepakt[0][0])
	# Eigen materieel op het project: werkdagen maal het dagtarief.
	if frappe.db.table_exists("Materieeluitgifte"):
		from openaec_bouw import materieel

		werkelijk["Materieel"] += materieel.kosten_project(project, tot)
	gefactureerd = frappe.db.sql("select coalesce(sum(base_net_total), 0) from `tabSales Invoice` where project = %s and docstatus < 2 and posting_date <= %s", (project, tot))
	return frappe._dict(werkelijk=werkelijk, verplicht=verplicht, gefactureerd=flt(gefactureerd[0][0]))


def _vorige(project: str, zonder: str | None = None):
	naam = frappe.get_all("Projectbewaking", filters={"project": project, "name": ("!=", zonder or "")}, pluck="name", order_by="peildatum desc, creation desc", limit=1)
	return frappe.get_doc("Projectbewaking", naam[0]) if naam else None


def reken(doc) -> None:
	"""Bij het opslaan van een concept: de cijfers uit de administratie, en wat daaruit volgt."""
	if doc.status == "Vastgesteld" and not doc.is_new() and frappe.db.get_value("Projectbewaking", doc.name, "status") == "Vastgesteld":
		frappe.throw(_("Een vastgestelde stand verandert niet meer; maak een nieuwe stand van het project."))
	# Het meerwerk op het project is een veld van het scherm van Z; zonder Z is het er niet.
	velden = [v for v in ("xyz_aanneemsom", "xyz_meerwerk") if frappe.db.has_column("Project", v)]
	project = (frappe.db.get_value("Project", doc.project, velden, as_dict=True) if velden else None) or frappe._dict()
	if doc.is_new():
		doc.aanneemsom = doc.aanneemsom or flt(project.xyz_aanneemsom)
		doc.meerwerk = doc.meerwerk or flt(project.xyz_meerwerk)
	gezien = [r.kostensoort for r in doc.get("regels") or []]
	if len(gezien) != len(set(gezien)):
		frappe.throw(_("Een kostensoort staat twee keer bij de kosten."))
	for soort in SOORTEN:
		if soort not in gezien:
			doc.append("regels", {"kostensoort": soort})
	doc.regels.sort(key=lambda r: SOORTEN.index(r.kostensoort))
	for idx, regel in enumerate(doc.regels, start=1):
		regel.idx = idx
	c = cijfers(doc.project, doc.peildatum)
	for regel in doc.regels:
		regel.werkelijk, regel.verplicht = c.werkelijk[regel.kostensoort], c.verplicht[regel.kostensoort]
		if regel.nog_te_besteden is None or (doc.is_new() and not flt(regel.nog_te_besteden)):
			regel.nog_te_besteden = max(flt(regel.budget) - regel.werkelijk - regel.verplicht, 0)
		regel.prognose = regel.werkelijk + regel.verplicht + flt(regel.nog_te_besteden)
		regel.afwijking = flt(regel.budget) - regel.prognose
	doc.gefactureerd = c.gefactureerd
	doc.opbrengst = flt(doc.aanneemsom) + flt(doc.meerwerk)
	doc.budget_totaal = sum(flt(r.budget) for r in doc.regels)
	doc.werkelijk_totaal = sum(r.werkelijk for r in doc.regels)
	doc.prognose_totaal = sum(r.prognose for r in doc.regels)
	doc.afwijking_totaal = doc.budget_totaal - doc.prognose_totaal
	doc.resultaat_begroot = doc.opbrengst - doc.budget_totaal
	doc.resultaat_prognose = doc.opbrengst - doc.prognose_totaal


@frappe.whitelist(methods=["POST"])
def nieuw(project: str, peildatum: str | None = None) -> str:
	"""Een nieuwe stand van het project, met het budget en wat nog te besteden is van de vorige stand."""
	frappe.has_permission("Projectbewaking", "create", throw=True)
	vorige = _vorige(project)
	doc = frappe.new_doc("Projectbewaking")
	doc.update({"project": project, "peildatum": peildatum or today()})
	if vorige:
		doc.update({"aanneemsom": vorige.aanneemsom, "meerwerk": vorige.meerwerk})
		for r in vorige.regels:
			doc.append("regels", {"kostensoort": r.kostensoort, "budget": r.budget})
	doc.insert()
	return doc.name


@frappe.whitelist()
def stand(project: str) -> dict | None:
	"""De laatste stand van het project, voor het formulier van het project."""
	frappe.has_permission("Projectbewaking", "read", throw=True)
	doc = _vorige(project)
	if not doc:
		return None
	return {k: doc.get(k) for k in ("name", "peildatum", "status", "budget_totaal", "prognose_totaal", "afwijking_totaal", "resultaat_prognose")}


def project_dashboard(data: dict) -> dict:
	"""Projectbewaking en het mandagenregister bij de verbindingen van een project."""
	data = frappe._dict(data or {})
	data.setdefault("transactions", [])
	data["transactions"].append({"label": _("Bewaking en onderaanneming"), "items": ["Projectbewaking", "Mandagenregister"]})
	return data
