"""Oplevering met proces-verbaal: van voorschouw tot overdracht, per woning of per project.

Een **Oplevering** is één opname op één dag: de **voorschouw** door de koper, de **vooroplevering** van het bedrijf
zelf of de **oplevering** (de overdracht). Zij hoort bij een bouwnummer (een woning uit de kopersbegeleiding) of, zonder
bouwnummer, bij het hele project. Bij de opname staan de **punten** (een gebrek, iets dat nog uitgevoerd moet worden of
een opmerking, met de plek en de onderaannemer), de **meterstanden** en de **sleutels**.

**Ondertekenen** (status Getekend) legt de opname vast: de koper of opdrachtgever en het bedrijf tekenen op het scherm
(een vooroplevering tekent alleen het bedrijf). Daarna verandert alleen nog het herstel van de punten. Het
**proces-verbaal** (`proces_verbaal`, als pdf `proces_verbaal_pdf`) volgt uit wat is vastgelegd; een opname die nog
niet getekend is, geeft een concept.

Een getekende oplevering die is aanvaard (met of zonder punten) **start de onderhoudstermijn**: de datum van de
oplevering plus de termijn in maanden (op de oplevering, anders uit de Bedrijfsinstellingen, anders zes). Bij een
bouwnummer gaat de woning op Opgeleverd met die datums; bij een project komt de opleverdatum op het project en, als
die nog leeg is, de datum waarop de inhouding vrijvalt. De garantietermijnen (`nazorg.py`) tellen vanaf dezelfde dag.

`volgende_stap` maakt de volgende opname en neemt de open punten mee. `overzicht` geeft per project de stand per
woning en de open punten per onderaannemer.
"""

import frappe
from frappe import _
from frappe.utils import add_days, add_months, cint, flt, getdate, now_datetime, today

STAPPEN = ("Voorschouw", "Vooroplevering", "Oplevering")
AANVAARD = ("Aanvaard", "Aanvaard met punten")
MAANDEN = 6  # de onderhoudstermijn als nergens iets is ingesteld
EENHEID = {"Elektra normaal": "kWh", "Elektra dal": "kWh", "Elektra teruglevering": "kWh", "Water": "m³", "Warmte": "GJ", "Gas": "m³"}
# Wat op een getekende opname vastligt; van een punt verandert alleen nog het herstel.
VAST = ("project", "bouwnummer", "stap", "datum", "klant", "klant_naam", "adres", "aanwezig", "uitkomst", "herstel_voor", "opmerking", "onderhoudstermijn_maanden",
	"ondertekenaar_klant", "handtekening_klant", "ondertekenaar_bedrijf", "handtekening_bedrijf")
VAST_PUNT = ("omschrijving", "ruimte", "soort", "onderaannemer")
TITEL = {"Voorschouw": "Verslag van de voorschouw", "Vooroplevering": "Verslag van de vooroplevering", "Oplevering": "Proces-verbaal van oplevering"}


def open_punten(doc) -> list:
	"""De punten waar nog iets aan moet gebeuren; een opmerking is geen werk."""
	return [p for p in doc.get("punten") or [] if p.soort != "Opmerking" and p.status == "Open"]


def termijn(bedrijf: str | None, maanden=None) -> int:
	"""De onderhoudstermijn in maanden: van de oplevering zelf, anders van het bedrijf, anders zes."""
	if cint(maanden) > 0:
		return cint(maanden)
	ingesteld = frappe.db.get_value("Bedrijfsinstellingen", bedrijf, "onderhoudstermijn_maanden") if bedrijf and frappe.db.has_column("Bedrijfsinstellingen", "onderhoudstermijn_maanden") else 0
	return cint(ingesteld) if cint(ingesteld) > 0 else MAANDEN


def _is_opgeleverd(doc) -> str | None:
	"""Een andere getekende, aanvaarde oplevering van dezelfde woning of hetzelfde project."""
	filters = {"stap": "Oplevering", "status": "Getekend", "uitkomst": ("in", AANVAARD), "name": ("!=", doc.name or ""), "project": doc.project}
	filters["bouwnummer"] = doc.bouwnummer if doc.bouwnummer else ("is", "not set")
	return frappe.db.get_value("Oplevering", filters, "name")


def reken(doc) -> None:
	"""Oplevering (validate): de gegevens van de woning en het project, de punten, de onderhoudstermijn, en bij
	Getekend de handtekeningen. Een getekende opname ligt vast."""
	if not doc.is_new() and frappe.db.get_value("Oplevering", doc.name, "status") == "Getekend":
		_alleen_herstel(doc)
		return
	bn = frappe.db.get_value("Bouwnummer", doc.bouwnummer, ["project", "nummer", "koper", "adres"], as_dict=True) if doc.bouwnummer else None
	if not (bn or doc.project) or (doc.project and not frappe.db.exists("Project", doc.project)):
		frappe.throw(_("Kies het project of het bouwnummer van de oplevering"))
	if bn:
		if doc.project and bn.project != doc.project:
			frappe.throw(_("Bouwnummer {0} is van een ander project.").format(bn.nummer))
		doc.project = bn.project
		doc.klant, doc.adres = doc.klant or bn.koper, doc.adres or bn.adres
	p = frappe.db.get_value("Project", doc.project, ["project_name", "company", "customer"], as_dict=True)
	doc.bedrijf = p.company
	doc.klant = doc.klant or p.customer
	if doc.klant and (not doc.klant_naam or doc.has_value_changed("klant")):
		doc.klant_naam = frappe.db.get_value("Customer", doc.klant, "customer_name")
	doc.titel = (_("{0} bouwnummer {1}").format(_(doc.stap), bn.nummer) if bn else f"{_(doc.stap)} {p.project_name}")[:140]
	for m in doc.get("meterstanden") or []:
		if flt(m.stand) < 0:
			frappe.throw(_("Een meterstand is niet negatief"))
		m.eenheid = m.eenheid or EENHEID.get(m.meter)
	for s in doc.get("sleutels") or []:
		if cint(s.aantal) < 0:
			frappe.throw(_("Een aantal sleutels is niet negatief"))
	_herstel(doc)
	if doc.stap == "Oplevering":
		doc.onderhoudstermijn_maanden = termijn(doc.bedrijf, doc.onderhoudstermijn_maanden)
		doc.onderhoudstermijn_tot = add_days(add_months(getdate(doc.datum), doc.onderhoudstermijn_maanden), -1) if doc.uitkomst in AANVAARD else None
	else:
		doc.uitkomst, doc.onderhoudstermijn_maanden, doc.onderhoudstermijn_tot = None, 0, None
	if doc.status == "Getekend":
		_teken(doc)
	else:
		doc.getekend_op = None


def _herstel(doc) -> None:
	for punt in doc.get("punten") or []:
		punt.hersteld_op = (punt.hersteld_op or today()) if punt.status == "Hersteld" else None
	doc.open_punten = len(open_punten(doc))


def _teken(doc) -> None:
	"""Wat er moet staan voordat een opname vastligt."""
	if getdate(doc.datum) > getdate(today()):
		frappe.throw(_("Een opname die nog moet plaatsvinden, kan niet getekend worden"))
	partijen = [("bedrijf", _("het bedrijf"))] + ([] if doc.stap == "Vooroplevering" else [("klant", _("de koper of opdrachtgever"))])
	for sleutel, wie in partijen:
		if not (doc.get(f"ondertekenaar_{sleutel}") or "").strip() or not str(doc.get(f"handtekening_{sleutel}") or "").startswith("data:image/"):
			frappe.throw(_("De naam en de handtekening van {0} ontbreken").format(wie))
	if doc.stap == "Oplevering":
		if not doc.uitkomst:
			frappe.throw(_("Kies de uitkomst van de oplevering"))
		if doc.uitkomst == "Aanvaard" and doc.open_punten:
			frappe.throw(_("Er staan nog open punten: kies Aanvaard met punten"))
		if doc.uitkomst in AANVAARD and _is_opgeleverd(doc):
			frappe.throw(_("Deze woning of dit project is al opgeleverd ({0})").format(_is_opgeleverd(doc)))
	doc.getekend_op = doc.getekend_op or now_datetime()


def _alleen_herstel(doc) -> None:
	"""Een getekende opname: alleen de status en de datum van herstel van een punt mogen nog veranderen."""
	oud = frappe.get_doc("Oplevering", doc.name)
	fout = _("Deze opname is getekend en ligt vast; alleen het herstel van de punten kan nog worden bijgehouden.")
	if doc.status != "Getekend":
		frappe.throw(fout)
	for veld in VAST:
		a, b = doc.get(veld), oud.get(veld)
		if (str(a) if a not in (None, "", 0) else None) != (str(b) if b not in (None, "", 0) else None):
			frappe.throw(fout)
	for tabel, velden in (("punten", VAST_PUNT), ("meterstanden", ("meter", "meternummer", "stand", "eenheid")), ("sleutels", ("omschrijving", "aantal", "nummer"))):
		nu, toen = doc.get(tabel) or [], oud.get(tabel) or []
		if [tuple(str(r.get(v) or "") for v in velden) for r in nu] != [tuple(str(r.get(v) or "") for v in velden) for r in toen]:
			frappe.throw(fout)
	doc.getekend_op, doc.titel, doc.bedrijf, doc.onderhoudstermijn_tot = oud.getekend_op, oud.titel, oud.bedrijf, oud.onderhoudstermijn_tot
	_herstel(doc)


def na(doc) -> None:
	"""Oplevering (on_update): een oplevering die net getekend en aanvaard is, start de onderhoudstermijn."""
	voor = doc.get_doc_before_save()
	if doc.status != "Getekend" or (voor and voor.status == "Getekend") or doc.stap != "Oplevering" or doc.uitkomst not in AANVAARD:
		return
	if doc.bouwnummer:
		frappe.db.set_value("Bouwnummer", doc.bouwnummer, {"status": "Opgeleverd", "opgeleverd_op": doc.datum, "onderhoudstermijn_tot": doc.onderhoudstermijn_tot})
		return
	waarden = {}
	if frappe.db.has_column("Project", "xyz_opleverdatum"):
		waarden["xyz_opleverdatum"] = doc.datum
	if frappe.db.has_column("Project", "xyz_inhouding_vrijval") and not frappe.db.get_value("Project", doc.project, "xyz_inhouding_vrijval"):
		waarden["xyz_inhouding_vrijval"] = doc.onderhoudstermijn_tot
	if waarden:
		frappe.db.set_value("Project", doc.project, waarden)


def weg(doc) -> None:
	if doc.status == "Getekend":
		frappe.throw(_("Een getekende opname is niet te verwijderen."))


def opgeleverd(project: str, bouwnummer: str | None = None) -> frappe._dict | None:
	"""De getekende, aanvaarde oplevering van een woning of (zonder bouwnummer) van het project: datum en einde van
	de onderhoudstermijn."""
	filters = {"project": project, "stap": "Oplevering", "status": "Getekend", "uitkomst": ("in", AANVAARD), "bouwnummer": bouwnummer or ("is", "not set")}
	return frappe.db.get_value("Oplevering", filters, ["name", "datum", "onderhoudstermijn_tot"], as_dict=True)


@frappe.whitelist(methods=["POST"])
def volgende_stap(naam: str) -> str:
	"""De volgende opname van dezelfde woning of hetzelfde project, met de punten die nog open staan. Na een
	oplevering die niet is aanvaard, is dat een nieuwe oplevering."""
	doc = frappe.get_doc("Oplevering", naam)
	doc.check_permission("read")
	frappe.has_permission("Oplevering", "create", throw=True)
	if doc.status != "Getekend":
		frappe.throw(_("Onderteken deze opname eerst; daarna volgt de volgende stap."))
	if doc.stap == "Oplevering" and doc.uitkomst != "Niet aanvaard":
		frappe.throw(_("Na een aanvaarde oplevering volgt geen stap meer; de punten worden hier bijgehouden."))
	stap = "Oplevering" if doc.stap == "Oplevering" else STAPPEN[STAPPEN.index(doc.stap) + 1]
	nieuw = frappe.get_doc(
		{
			"doctype": "Oplevering", "project": doc.project, "bouwnummer": doc.bouwnummer, "stap": stap, "status": "Gepland", "datum": today(), "klant": doc.klant, "klant_naam": doc.klant_naam, "adres": doc.adres,
			"punten": [{"omschrijving": p.omschrijving, "ruimte": p.ruimte, "soort": p.soort, "onderaannemer": p.onderaannemer, "foto": p.foto} for p in open_punten(doc)],
		}
	).insert()
	return nieuw.name


@frappe.whitelist()
def overzicht(project: str) -> dict:
	"""De opleveringen van een project: per woning de stand per stap, de open punten en de datums; de open punten per
	onderaannemer; en de oplevering van het project zelf."""
	frappe.has_permission("Oplevering", "read", throw=True)
	frappe.has_permission("Project", "read", doc=project, throw=True)
	rijen = frappe.get_all("Oplevering", filters={"project": project, "status": ("!=", "Vervallen")}, fields=["name", "bouwnummer", "stap", "status", "datum", "uitkomst", "open_punten", "onderhoudstermijn_tot"], order_by="datum asc, creation asc")
	per: dict[str, dict] = {}
	for r in rijen:
		per.setdefault(r.bouwnummer or "", {})[r.stap] = r  # de laatste opname van een stap telt
	woningen = []
	for bn in frappe.get_all("Bouwnummer", filters={"project": project}, fields=["name", "nummer", "status", "koper", "opgeleverd_op", "onderhoudstermijn_tot"], order_by="nummer asc"):
		stappen = per.get(bn.name, {})
		laatste = next((stappen[s] for s in reversed(STAPPEN) if s in stappen), None)
		woningen.append({
			"bouwnummer": bn.name, "nummer": bn.nummer, "status": bn.status, "opgeleverd_op": bn.opgeleverd_op, "onderhoudstermijn_tot": bn.onderhoudstermijn_tot,
			"stappen": {s: {"name": stappen[s].name, "status": stappen[s].status, "datum": stappen[s].datum, "uitkomst": stappen[s].uitkomst} for s in STAPPEN if s in stappen},
			"open_punten": cint(laatste.open_punten) if laatste else 0,
		})
	laatste_namen = [next(stappen[s] for s in reversed(STAPPEN) if s in stappen).name for stappen in per.values()]
	onder: dict[str, int] = {}
	for punt in frappe.get_all("Opleverpunt", filters={"parent": ("in", laatste_namen or [""]), "parenttype": "Oplevering", "status": "Open", "soort": ("!=", "Opmerking")}, fields=["onderaannemer"]):
		onder[punt.onderaannemer or ""] = onder.get(punt.onderaannemer or "", 0) + 1
	eigen = per.get("", {})
	return {
		"project": project,
		"woningen": woningen,
		"opgeleverd": sum(bool(w["opgeleverd_op"]) for w in woningen),
		"open_punten": sum(onder.values()),
		"per_onderaannemer": [{"onderaannemer": k or None, "naam": frappe.db.get_value("Supplier", k, "supplier_name") if k else _("Eigen werk"), "open": n} for k, n in sorted(onder.items(), key=lambda kv: -kv[1])],
		"project_stappen": {s: {"name": eigen[s].name, "status": eigen[s].status, "datum": eigen[s].datum, "uitkomst": eigen[s].uitkomst} for s in STAPPEN if s in eigen},
	}


def te_herstellen(gebruiker: str, beheert: bool = False) -> list:
	"""Getekende opnames met open punten waarvan de datum "hersteld vóór" binnen een week ligt of voorbij is, voor wie
	de opname maakte, de kopersbegeleider van de woning of wie de projecten beheert."""
	rijen = frappe.db.sql(
		"""select o.name, o.titel, o.open_punten, o.herstel_voor, o.owner, b.kopersbegeleider
		from `tabOplevering` o left join `tabBouwnummer` b on b.name = o.bouwnummer
		where o.status = 'Getekend' and o.open_punten > 0 and o.herstel_voor is not null and o.herstel_voor <= %s
		order by o.herstel_voor limit 200""",
		(add_days(getdate(today()), 7),),
		as_dict=True,
	)
	return [r for r in rijen if beheert or gebruiker in (r.owner, r.kopersbegeleider)]


# --- het proces-verbaal -----------------------------------------------------------------------------------------


def proces_verbaal(naam: str) -> str:
	"""Het proces-verbaal (of het verslag van de voorschouw of vooroplevering) als html, uit wat is vastgelegd."""
	from openaec_bouw import intranet

	doc = frappe.get_doc("Oplevering", naam)
	doc.check_permission("read")
	stijl = intranet.huisstijl(doc.bedrijf) if doc.bedrijf else None
	return frappe.render_template(
		"templates/oplevering_proces_verbaal.html",
		{
			"doc": doc,
			"kop": _(TITEL[doc.stap]),
			"concept": doc.status != "Getekend",
			"bedrijf": (stijl.naam if stijl else None) or doc.bedrijf,
			"project": frappe.db.get_value("Project", doc.project, "project_name"),
			"nummer": frappe.db.get_value("Bouwnummer", doc.bouwnummer, "nummer") if doc.bouwnummer else None,
			"onderaannemers": {p.onderaannemer: frappe.db.get_value("Supplier", p.onderaannemer, "supplier_name") for p in doc.punten if p.onderaannemer},
			"datum": lambda d: frappe.utils.formatdate(d) if d else "",
		},
	)


@frappe.whitelist()
def proces_verbaal_pdf(naam: str) -> None:
	"""Het proces-verbaal als pdf om te downloaden."""
	from frappe.utils.pdf import get_pdf

	html = proces_verbaal(naam)
	frappe.local.response.filename = f"{frappe.db.get_value('Oplevering', naam, 'titel')} {naam}.pdf"
	frappe.local.response.filecontent = get_pdf(html)
	frappe.local.response.type = "pdf"
