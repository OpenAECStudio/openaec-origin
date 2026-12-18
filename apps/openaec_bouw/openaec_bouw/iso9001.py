"""ISO 9001: het kwaliteitsmanagementsysteem als geheel, met het kwaliteitshandboek. Hoort bij KAM (`veiligheid`).

Wat de norm vraagt en waar het staat:

- **Processen** (4.4) zijn de procedures van ERPNext (`Quality Procedure`), met de laag erbij: de soort (besturend,
  primair, ondersteunend), het doel, de input en output, de afnemer en de doelstelling die het proces meet. De stappen
  staan in de procedure zelf, de eigenaar ook (`process_owner`).
- **Context en belanghebbenden** (4.1, 4.2, 4.3): de `Contextanalyse` per bedrijf en jaar, met de sterkten, zwakten,
  kansen en bedreigingen, de belanghebbenden en wat ze verwachten, en het toepassingsgebied.
- **Risico's en kansen** (6.1): het register `Kwaliteitsrisico`, per proces, met kans maal impact en een maatregel; een
  hoog risico zonder maatregel kan niet. Een maatregel kan een verbeteractie worden.
- **Beleid** (5.2) en de rest van het handboek staan als `Handboekpagina` met het hoofdstuk "Kwaliteitshandboek".
- Wat KAM al heeft, telt mee: doelstellingen (6.2), certificaten en opleidingen (7.2), leveranciers (8.4),
  klanttevredenheid (9.1.2), interne audits (9.2), de directiebeoordeling (9.3), afwijkingen en verbeteracties (10.2).

`dekking` loopt de paragrafen van de norm langs en zegt per paragraaf of het bedrijf het geregeld heeft, met waar.
`kwaliteitshandboek` zet alles voor één bedrijf in één document, in de volgorde van de norm (ook als PDF).
"""

import frappe
from frappe import _
from frappe.utils import add_years, cint, escape_html, getdate, today

from openaec_bouw import veiligheid

HOOFDSTUK = "Kwaliteitshandboek"
SOORTEN = ("Besturend", "Primair", "Ondersteunend")
NIVEAUS = ((4, "Laag"), (11, "Middel"), (25, "Hoog"))

VELDEN = {
	"Quality Procedure": [
		{"fieldname": "xyz_soort", "fieldtype": "Select", "label": "Soort proces", "options": "\n" + "\n".join(SOORTEN), "insert_after": "xyz_bedrijf", "in_list_view": 1, "in_standard_filter": 1},
		{"fieldname": "xyz_doel", "fieldtype": "Small Text", "label": "Doel van het proces", "insert_after": "xyz_soort"},
		{"fieldname": "xyz_input", "fieldtype": "Small Text", "label": "Input", "insert_after": "xyz_doel"},
		{"fieldname": "xyz_output", "fieldtype": "Small Text", "label": "Output", "insert_after": "xyz_input"},
		{"fieldname": "xyz_afnemer", "fieldtype": "Data", "label": "Afnemer van het proces", "insert_after": "xyz_output"},
		{"fieldname": "xyz_doelstelling", "fieldtype": "Link", "options": "Quality Goal", "label": "Doelstelling die het proces meet", "insert_after": "xyz_afnemer"},
		{"fieldname": "xyz_normparagrafen", "fieldtype": "Data", "label": "Paragrafen van de norm", "insert_after": "xyz_doelstelling", "description": "Bijvoorbeeld 8.2, 8.5."},
	],
}

def norm() -> list[tuple[str, str]]:
	"""De paragrafen van ISO 9001:2015 die het systeem aantoont, met hun titel in de taal van de gebruiker. Hoe elke
	paragraaf wordt nagegaan, staat in `_controles`."""
	return [
		("4.1", _("De organisatie en haar context")),
		("4.2", _("Behoeften en verwachtingen van belanghebbenden")),
		("4.3", _("Toepassingsgebied van het kwaliteitsmanagementsysteem")),
		("4.4", _("Het kwaliteitsmanagementsysteem en zijn processen")),
		("5.2", _("Kwaliteitsbeleid")),
		("5.3", _("Rollen, verantwoordelijkheden en bevoegdheden")),
		("6.1", _("Maatregelen om risico's en kansen aan te pakken")),
		("6.2", _("Kwaliteitsdoelstellingen en planning om ze te halen")),
		("7.1", _("Middelen")),
		("7.2", _("Competentie")),
		("7.5", _("Gedocumenteerde informatie")),
		("8.4", _("Beheersing van extern geleverde processen, producten en diensten")),
		("8.7", _("Beheersing van afwijkende output")),
		("9.1", _("Monitoren, meten, analyseren en evalueren")),
		("9.1.2", _("Klanttevredenheid")),
		("9.2", _("Interne audit")),
		("9.3", _("Directiebeoordeling")),
		("10.2", _("Afwijking en corrigerende maatregel")),
		("10.3", _("Continue verbetering")),
	]


def na_migratie() -> None:
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(VELDEN, update=True)


# --- context en risico's --------------------------------------------------------------------------------------


def reken_context(doc) -> None:
	veiligheid._vereis_bij(doc.bedrijf)
	doc.titel = _("Context {0} {1}").format(doc.bedrijf, doc.jaar)
	if doc.status == "Vastgesteld":
		if not (doc.toepassingsgebied or "").strip():
			frappe.throw(_("Een vastgestelde contextanalyse beschrijft het toepassingsgebied (4.3)"))
		soorten = {r.soort for r in doc.get("factoren") or []}
		ontbreekt = [s for s in ("Sterkte", "Zwakte", "Kans", "Bedreiging") if s not in soorten]
		if ontbreekt:
			frappe.throw(_("Noem minstens één factor van elke soort; nu ontbreekt: {0}").format(", ".join(_(s) for s in ontbreekt)))
		if not doc.get("belanghebbenden"):
			frappe.throw(_("Noem de belanghebbenden en wat ze verwachten (4.2)"))


def niveau(score: int) -> str:
	return next(naam for grens, naam in NIVEAUS if score <= grens)


def reken_risico(doc) -> None:
	veiligheid._vereis_bij(doc.bedrijf)
	if doc.proces and not doc.bedrijf:
		doc.bedrijf = frappe.db.get_value("Quality Procedure", doc.proces, "xyz_bedrijf")
	doc.score = cint(doc.kans) * cint(doc.impact)
	doc.niveau = niveau(doc.score)
	if doc.soort == "Risico" and doc.niveau == "Hoog" and not (doc.maatregel or "").strip():
		frappe.throw(_("Een hoog risico heeft een maatregel"))
	if doc.status == "Afgesloten" and doc.verbeteractie and frappe.db.get_value("Quality Action", doc.verbeteractie, "status") != "Completed":
		frappe.throw(_("Rond eerst de verbeteractie af"))


@frappe.whitelist(methods=["POST"])
def verbeteractie_voor_risico(risico: str) -> str:
	"""Een preventieve verbeteractie (Quality Action) met de maatregel van het risico. Bestaat hij al, dan die."""
	doc = frappe.get_doc("Kwaliteitsrisico", risico)
	doc.check_permission("write")
	if doc.verbeteractie and frappe.db.exists("Quality Action", doc.verbeteractie):
		return doc.verbeteractie
	if not (doc.maatregel or "").strip():
		frappe.throw(_("Geef eerst een maatregel"))
	actie = frappe.get_doc(
		{
			"doctype": "Quality Action",
			"corrective_preventive": "Preventive",
			"date": today(),
			"procedure": doc.proces,
			"xyz_bedrijf": doc.bedrijf,
			"xyz_bron_type": "Kwaliteitsrisico",
			"xyz_bron": doc.name,
			"resolutions": [{"problem": doc.omschrijving, "resolution": doc.maatregel, "responsible": doc.eigenaar, "completion_by": doc.uiterlijk, "status": "Open"}],
		}
	).insert()
	doc.verbeteractie = actie.name
	doc.save()
	return actie.name


# --- dekking van de norm --------------------------------------------------------------------------------------


def _jaar_terug() -> str:
	return str(add_years(today(), -1))


def _aantal(doctype: str, filters: dict) -> int:
	return frappe.db.count(doctype, filters) if frappe.db.exists("DocType", doctype) else 0


def _controles(bedrijf: str) -> dict:
	"""Per paragraaf: (geregeld, toelichting, route). Geregeld is True, False of None (deels)."""
	jaar = getdate(today()).year
	context = frappe.get_all("Contextanalyse", filters={"bedrijf": bedrijf, "status": "Vastgesteld"}, fields=["name", "jaar", "toepassingsgebied"], order_by="jaar desc", limit=1)
	context = context[0] if context else None
	procedures = frappe.get_all("Quality Procedure", filters={"xyz_bedrijf": bedrijf, "is_group": 0}, fields=["name", "process_owner", "xyz_soort", "xyz_doelstelling"])
	compleet = [p for p in procedures if p.process_owner and p.xyz_soort]
	beleid = _aantal("Handboekpagina", {"bedrijf": bedrijf, "hoofdstuk": HOOFDSTUK, "titel": ("like", "%beleid%"), "gepubliceerd": 1})
	risicos = _aantal("Kwaliteitsrisico", {"bedrijf": bedrijf})
	# Een hoog risico is pas een gat als er nog niets mee gebeurt: open en zonder verbeteractie.
	open_hoog = _aantal("Kwaliteitsrisico", {"bedrijf": bedrijf, "soort": "Risico", "niveau": "Hoog", "status": "Open", "verbeteractie": ("is", "not set")})
	doelen = _aantal("Quality Goal", {"xyz_bedrijf": bedrijf, "xyz_jaar": jaar})
	certificaten = frappe.db.sql(
		"select count(*) from `tabCertificaat` c join `tabEmployee` e on e.name = c.medewerker where e.company = %s and e.status = 'Active' and c.status != 'Verlopen'", bedrijf
	)[0][0]
	vaardigheden = frappe.db.sql(
		"select count(*) from `tabEmployee Skill Map` m join `tabEmployee` e on e.name = m.employee where e.company = %s", bedrijf
	)[0][0] if frappe.db.exists("DocType", "Employee Skill Map") else 0
	handboek = _aantal("Handboekpagina", {"bedrijf": bedrijf, "gepubliceerd": 1}) + _aantal("Handboekpagina", {"voor_groep": 1, "gepubliceerd": 1})
	leveranciers = _aantal("Leveranciersbeoordeling", {"bedrijf": bedrijf, "datum": (">=", _jaar_terug())})
	afwijkingen = _aantal("Non Conformance", {"xyz_bedrijf": bedrijf})
	afwijkingen_open = _aantal("Non Conformance", {"xyz_bedrijf": bedrijf, "status": "Open"})
	feedback = _aantal("Quality Feedback", {"xyz_bedrijf": bedrijf, "creation": (">=", _jaar_terug())})
	audits = _aantal("Interne Audit", {"bedrijf": bedrijf, "status": "Uitgevoerd", "datum": (">=", _jaar_terug())})
	gepland = _aantal("Interne Audit", {"bedrijf": bedrijf, "status": "Gepland"})
	directie = _aantal("Quality Meeting", {"xyz_bedrijf": bedrijf, "xyz_soort": "Directiebeoordeling", "xyz_jaar": ("in", [jaar, jaar - 1])})
	acties = _aantal("Quality Action", {"xyz_bedrijf": bedrijf})
	# Verbeteren blijkt uit afgeronde punten, ook als de actie als geheel nog loopt.
	acties_af = frappe.db.sql(
		"""select count(*) from `tabQuality Action Resolution` r join `tabQuality Action` a on a.name = r.parent
		where a.xyz_bedrijf = %s and r.status = 'Completed'""",
		bedrijf,
	)[0][0]
	beoordelingen = _aantal("Quality Review", {"xyz_bedrijf": bedrijf})
	eigenaren = len({p.process_owner for p in procedures if p.process_owner})

	def ja(voorwaarde: bool, deels: bool = False):
		return True if voorwaarde else (None if deels else False)

	return {
		"4.1": (ja(bool(context)), _("Contextanalyse {0}").format(context.jaar) if context else _("Nog geen vastgestelde contextanalyse"), "/desk/contextanalyse"),
		"4.2": (ja(bool(context)), _("Belanghebbenden staan in de contextanalyse") if context else _("Nog geen belanghebbenden vastgelegd"), "/desk/contextanalyse"),
		"4.3": (ja(bool(context and context.toepassingsgebied)), (context.toepassingsgebied or "")[:160] if context else _("Toepassingsgebied ontbreekt"), "/desk/contextanalyse"),
		"4.4": (ja(bool(procedures) and len(compleet) == len(procedures), bool(procedures)), _("{0} processen, {1} met eigenaar en soort").format(len(procedures), len(compleet)), "/desk/quality-procedure"),
		"5.2": (ja(beleid > 0), _("Kwaliteitsbeleid in het handboek") if beleid else _("Geen kwaliteitsbeleid in het handboek"), "/desk/handboekpagina"),
		"5.3": (ja(eigenaren > 0 and len(compleet) == len(procedures), eigenaren > 0), _("{0} proceseigenaren").format(eigenaren), "/desk/quality-procedure"),
		"6.1": (ja(risicos > 0 and not open_hoog, risicos > 0), _("{0} risico's en kansen, {1} hoog zonder actie").format(risicos, open_hoog), "/desk/kwaliteitsrisico"),
		"6.2": (ja(doelen > 0), _("{0} doelstellingen voor {1}").format(doelen, jaar), "/desk/quality-goal"),
		"7.1": (ja(bool(procedures)), _("Middelen staan per proces in de procedures"), "/desk/quality-procedure"),
		"7.2": (ja(certificaten > 0 and vaardigheden > 0, certificaten > 0), _("{0} geldige certificaten, {1} vaardigheidsprofielen").format(certificaten, vaardigheden), "/desk/certificaat"),
		"7.5": (ja(handboek > 0), _("{0} pagina's in het handboek, met versies").format(handboek), "/desk/handboekpagina"),
		"8.4": (ja(leveranciers > 0), _("{0} leveranciersbeoordelingen het afgelopen jaar").format(leveranciers), "/desk/leveranciersbeoordeling"),
		"8.7": (ja(afwijkingen > 0), _("{0} afwijkingen, {1} open").format(afwijkingen, afwijkingen_open), "/desk/non-conformance"),
		"9.1": (ja(beoordelingen > 0), _("{0} beoordelingen van de doelstellingen").format(beoordelingen), "/desk/quality-review"),
		"9.1.2": (ja(feedback > 0), _("{0} klantbeoordelingen het afgelopen jaar").format(feedback), "/desk/quality-feedback"),
		"9.2": (ja(audits > 0 and gepland > 0, audits > 0 or gepland > 0), _("{0} audits uitgevoerd, {1} gepland").format(audits, gepland), "/desk/interne-audit"),
		"9.3": (ja(directie > 0), _("Directiebeoordeling van dit of vorig jaar") if directie else _("Geen recente directiebeoordeling"), "/desk/quality-meeting"),
		"10.2": (ja(acties > 0), _("{0} verbeteracties").format(acties), "/desk/quality-action"),
		"10.3": (ja(acties_af > 0, acties > 0), _("{0} verbeterpunten afgerond").format(acties_af), "/desk/quality-action"),
	}


@frappe.whitelist()
def dekking(bedrijf: str) -> list[dict]:
	"""Per paragraaf van ISO 9001 of het bedrijf het geregeld heeft: `status` is geregeld, deels of open."""
	frappe.has_permission("Quality Procedure", "read", throw=True)
	controles = _controles(bedrijf)
	uit = []
	for paragraaf, titel in norm():
		geregeld, toelichting, route = controles[paragraaf]
		status = "Geregeld" if geregeld else ("Deels" if geregeld is None else "Open")
		uit.append({"paragraaf": paragraaf, "titel": titel, "status": status, "toelichting": toelichting, "route": route})
	return uit


# --- het kwaliteitshandboek -----------------------------------------------------------------------------------


def _alinea(tekst: str | None) -> str:
	return "".join(f"<p>{escape_html(r)}</p>" for r in (tekst or "").split("\n") if r.strip())


def _pagina(titel: str, bedrijf: str) -> str:
	rij = frappe.get_all(
		"Handboekpagina", filters={"bedrijf": bedrijf, "hoofdstuk": HOOFDSTUK, "titel": titel, "gepubliceerd": 1}, fields=["tekst"], limit=1
	)
	return rij[0].tekst if rij else ""


@frappe.whitelist()
def kwaliteitshandboek(bedrijf: str) -> str:
	"""Het kwaliteitshandboek van een bedrijf als HTML, in de volgorde van de norm."""
	frappe.has_permission("Quality Procedure", "read", throw=True)
	context = frappe.get_all(
		"Contextanalyse", filters={"bedrijf": bedrijf, "status": "Vastgesteld"}, fields=["name"], order_by="jaar desc", limit=1
	)
	context = frappe.get_doc("Contextanalyse", context[0].name) if context else None
	procedures = frappe.get_all(
		"Quality Procedure",
		filters={"xyz_bedrijf": bedrijf, "is_group": 0},
		fields=["name", "quality_procedure_name", "process_owner_full_name", "xyz_soort", "xyz_doel", "xyz_input", "xyz_output", "xyz_afnemer", "xyz_doelstelling", "xyz_normparagrafen"],
		order_by="xyz_soort, quality_procedure_name",
	)
	risicos = frappe.get_all(
		"Kwaliteitsrisico", filters={"bedrijf": bedrijf}, fields=["soort", "omschrijving", "niveau", "maatregel", "proces"], order_by="score desc", limit=40
	)
	certificaten = frappe.get_all("Bedrijfscertificaat", filters={"bedrijf": bedrijf}, fields=["norm", "certificatie_instelling", "geldig_tot", "scope"], order_by="norm")
	doelen = frappe.get_all("Quality Goal", filters={"xyz_bedrijf": bedrijf}, fields=["name"], order_by="xyz_jaar desc", limit=1)
	doel = frappe.get_doc("Quality Goal", doelen[0].name) if doelen else None
	werkinstructies = frappe.get_all(
		"Handboekpagina",
		filters={"gepubliceerd": 1, "hoofdstuk": ("!=", HOOFDSTUK)},
		or_filters={"bedrijf": bedrijf, "voor_groep": 1},
		fields=["titel", "hoofdstuk", "versie", "samenvatting"],
		order_by="hoofdstuk, volgorde",
	)
	h = []
	h.append(f"<h1>{escape_html(_('Kwaliteitshandboek'))}</h1><p><b>{escape_html(bedrijf)}</b> · {escape_html(_('ISO 9001:2015'))} · {frappe.utils.formatdate(today())}</p>")
	h.append(f"<h2>1. {escape_html(_('Organisatie en toepassingsgebied'))}</h2>")
	h.append(_pagina("Over het bedrijf", bedrijf))
	if context:
		h.append(f"<h3>{escape_html(_('Toepassingsgebied'))}</h3>{_alinea(context.toepassingsgebied)}")
		if context.uitsluitingen:
			h.append(f"<h3>{escape_html(_('Niet van toepassing'))}</h3>{_alinea(context.uitsluitingen)}")
	if certificaten:
		h.append(f"<h3>{escape_html(_('Certificaten'))}</h3><ul>")
		h += [f"<li>{escape_html(c.norm)} · {escape_html(c.certificatie_instelling or '')} · {escape_html(_('geldig tot {0}').format(frappe.utils.formatdate(c.geldig_tot)))}</li>" for c in certificaten]
		h.append("</ul>")
	h.append(f"<h2>2. {escape_html(_('Kwaliteitsbeleid'))}</h2>{_pagina('Kwaliteitsbeleid', bedrijf)}")
	h.append(f"<h2>3. {escape_html(_('Context en belanghebbenden'))}</h2>")
	if context:
		for soort in ("Sterkte", "Zwakte", "Kans", "Bedreiging"):
			rijen = [r for r in context.factoren if r.soort == soort]
			if rijen:
				h.append(f"<h3>{escape_html(_(soort))}</h3><ul>" + "".join(f"<li>{escape_html(r.omschrijving)}</li>" for r in rijen) + "</ul>")
		h.append(f"<h3>{escape_html(_('Belanghebbenden'))}</h3><table border='1' cellpadding='4' cellspacing='0'><tr><th>{escape_html(_('Partij'))}</th><th>{escape_html(_('Verwachtingen'))}</th><th>{escape_html(_('Hoe we het bewaken'))}</th></tr>")
		h += [f"<tr><td>{escape_html(r.partij)}</td><td>{escape_html(r.verwachtingen or '')}</td><td>{escape_html(r.bewaking or '')}</td></tr>" for r in context.belanghebbenden]
		h.append("</table>")
	h.append(f"<h2>4. {escape_html(_('Processen'))}</h2>{_pagina('Processen en organisatie', bedrijf)}")
	for p in procedures:
		h.append(f"<h3>{escape_html(p.quality_procedure_name)}</h3><p><i>{escape_html(_(p.xyz_soort or ''))}</i> · {escape_html(_('eigenaar: {0}').format(p.process_owner_full_name or '-'))}</p>")
		for label, waarde in ((_("Doel"), p.xyz_doel), (_("Input"), p.xyz_input), (_("Output"), p.xyz_output), (_("Afnemer"), p.xyz_afnemer), (_("Meting"), p.xyz_doelstelling), (_("Norm"), p.xyz_normparagrafen)):
			if waarde:
				h.append(f"<p><b>{escape_html(label)}:</b> {escape_html(waarde)}</p>")
		stappen = frappe.get_all("Quality Procedure Process", filters={"parent": p.name, "parenttype": "Quality Procedure"}, pluck="process_description", order_by="idx")
		if stappen:
			h.append("<ol>" + "".join(f"<li>{frappe.utils.strip_html(s)}</li>" for s in stappen if s) + "</ol>")
	h.append(f"<h2>5. {escape_html(_('Risico’s en kansen'))}</h2>")
	if risicos:
		h.append(f"<table border='1' cellpadding='4' cellspacing='0'><tr><th>{escape_html(_('Soort'))}</th><th>{escape_html(_('Omschrijving'))}</th><th>{escape_html(_('Niveau'))}</th><th>{escape_html(_('Maatregel'))}</th></tr>")
		h += [f"<tr><td>{escape_html(_(r.soort))}</td><td>{escape_html(r.omschrijving)}</td><td>{escape_html(_(r.niveau or ''))}</td><td>{escape_html(r.maatregel or '')}</td></tr>" for r in risicos]
		h.append("</table>")
	h.append(f"<h2>6. {escape_html(_('Doelstellingen'))}</h2>")
	if doel:
		h.append("<ul>" + "".join(f"<li>{escape_html(o.objective)}: {escape_html(o.target or '')}</li>" for o in doel.objectives) + "</ul>")
	h.append(f"<h2>7. {escape_html(_('Ondersteuning'))}</h2>{_pagina('Mensen, middelen en documenten', bedrijf)}")
	h.append(f"<h2>8. {escape_html(_('Uitvoering'))}</h2><p>{escape_html(_('De werkinstructies en regelingen in het handboek:'))}</p><ul>")
	h += [f"<li>{escape_html(w.hoofdstuk)} · {escape_html(w.titel)} ({escape_html(_('versie {0}').format(w.versie))})</li>" for w in werkinstructies]
	h.append("</ul>")
	h.append(f"<h2>9. {escape_html(_('Evaluatie'))}</h2>{_pagina('Meten, audits en directiebeoordeling', bedrijf)}")
	h.append(f"<h2>10. {escape_html(_('Verbetering'))}</h2>{_pagina('Afwijkingen en verbeteren', bedrijf)}")
	h.append(f"<h2>{escape_html(_('Dekking van de norm'))}</h2><table border='1' cellpadding='4' cellspacing='0'><tr><th>§</th><th>{escape_html(_('Eis'))}</th><th>{escape_html(_('Status'))}</th><th>{escape_html(_('Toelichting'))}</th></tr>")
	h += [f"<tr><td>{d['paragraaf']}</td><td>{escape_html(d['titel'])}</td><td>{escape_html(_(d['status']))}</td><td>{escape_html(d['toelichting'])}</td></tr>" for d in dekking(bedrijf)]
	h.append("</table>")
	return "\n".join(h)


@frappe.whitelist()
def kwaliteitshandboek_pdf(bedrijf: str) -> None:
	"""Het kwaliteitshandboek als PDF om te downloaden."""
	from frappe.utils.pdf import get_pdf

	html = f"<div style='font-family: sans-serif; font-size: 11pt'>{kwaliteitshandboek(bedrijf)}</div>"
	frappe.local.response.filename = f"{_('Kwaliteitshandboek')} {bedrijf}.pdf"
	frappe.local.response.filecontent = get_pdf(html)
	frappe.local.response.type = "pdf"
