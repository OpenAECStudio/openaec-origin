"""KAM, de rest van het managementsysteem: wat een certificaat (ISO 9001, ISO 14001, VCA, de CO2-Prestatieladder)
naast de RI&E, de toolboxen en de doelen nog van een bedrijf vraagt. Hoort bij het onderdeel `veiligheid`, net als `kam`.

Uit ERPNext (Quality Management):

- **Directiebeoordeling** is een `Quality Meeting` met het bedrijf, het jaar en de soort. `directiebeoordeling` zet de
  vaste agendapunten erin en legt de KAM-cijfers van dat jaar vast, zodat het verslag laat zien waarover besloten is.
- **Klanttevredenheid** is de `Quality Feedback` (een sjabloon met vragen, een cijfer van 1 tot 5), met het bedrijf en
  het project. Een **klacht** is een `Non Conformance` met de soort Klacht en de klant.

Eigen doctypes, omdat ERPNext ze niet heeft:

- **CO2 Emissie**: verbruik per bron (diesel, aardgas, stroom, kilometers) met de emissiefactor; daaruit volgt de
  footprint per scope. De factoren in `EMISSIES` zijn standaardwaarden; de gebruiker kan ze per regel aanpassen.
- **VG Plan**: het V&G-plan van een project, met de coördinator, de kennisgeving en de risico's (Fine en Kinney).
- **Taakrisicoanalyse**: een TRA voor werk met een hoog risico, of een LMRA: vijf vragen vlak voor het werk.
- **Interne Audit**: de auditplanning. Een uitgevoerde audit komt op het bedrijfscertificaat te staan; een
  bevinding wordt een afwijking met de audit als bron.
- **Leveranciersbeoordeling**: vijf cijfers en een oordeel, dat ook op de leverancier staat. De scorekaart van
  ERPNext rekent met inkoopcijfers; deze beoordeling is het oordeel van de uitvoerder, ook over veiligheid.
- **Wettelijke Eis** en **Milieuaspect**: de registers van ISO 14001 en ISO 45001.
- **Gevaarlijke Stof**: het register met het veiligheidsinformatieblad en of dat nog actueel is.
- **Noodplan** en **Noodoefening**.
"""

import frappe
from frappe import _
from frappe.utils import add_years, cint, date_diff, flt, getdate, today

from openaec_bouw import kam, veiligheid

# Bron: scope, eenheid, kg CO2 per eenheid. Standaardwaarden naar de Nederlandse lijst van emissiefactoren; een
# bedrijf dat voor de CO2-Prestatieladder rapporteert, zet per regel de factor van het rapportagejaar.
EMISSIES = {
	"Diesel": ("1", "liter", 3.256),
	"Benzine": ("1", "liter", 2.821),
	"LPG": ("1", "liter", 1.798),
	"Aardgas": ("1", "m³", 2.134),
	"Elektriciteit (grijs)": ("2", "kWh", 0.536),
	"Elektriciteit (groen, Nederlands)": ("2", "kWh", 0.0),
	"Stadswarmte": ("2", "GJ", 25.97),
	"Zakelijke kilometers privéauto": ("3", "km", 0.193),
	"Woon-werkverkeer": ("3", "km", 0.193),
	"Openbaar vervoer": ("3", "km", 0.02),
	"Vliegreizen": ("3", "km", 0.2),
	"Overig": ("3", "", 0.0),
}
VIB_JAREN = 5  # een veiligheidsinformatieblad ouder dan dit is aan herziening toe
SIGNIFICANT = 12  # milieuaspect: ernst × frequentie vanaf hier
LMRA = ("lmra_begrepen", "lmra_risicos", "lmra_maatregelen", "lmra_pbm", "lmra_veilig")
CIJFERS = ("kwaliteit", "levertijd", "veiligheid", "afspraken", "milieu")
VELDEN = {
	"Quality Meeting": [
		{"fieldname": "xyz_bedrijf", "fieldtype": "Link", "options": "Company", "label": "Bedrijf", "insert_after": "status", "in_standard_filter": 1},
		{"fieldname": "xyz_soort", "fieldtype": "Select", "options": "\nDirectiebeoordeling\nKAM-overleg", "label": "Soort", "insert_after": "xyz_bedrijf", "in_list_view": 1},
		{"fieldname": "xyz_jaar", "fieldtype": "Int", "label": "Jaar", "insert_after": "xyz_soort"},
		{"fieldname": "xyz_datum", "fieldtype": "Date", "label": "Datum", "insert_after": "xyz_jaar"},
		{"fieldname": "xyz_cijfers", "fieldtype": "Small Text", "label": "KAM-cijfers", "insert_after": "xyz_datum", "read_only": 1, "description": "Vastgelegd toen de beoordeling werd voorbereid."},
		{"fieldname": "xyz_besluiten", "fieldtype": "Text Editor", "label": "Besluiten", "insert_after": "minutes"},
	],
	"Quality Feedback": [
		{"fieldname": "xyz_bedrijf", "fieldtype": "Link", "options": "Company", "label": "Bedrijf", "insert_after": "document_name", "in_standard_filter": 1},
		{"fieldname": "xyz_project", "fieldtype": "Link", "options": "Project", "label": "Project", "insert_after": "xyz_bedrijf"},
		{"fieldname": "xyz_cijfer", "fieldtype": "Float", "label": "Gemiddeld cijfer", "insert_after": "xyz_project", "read_only": 1, "precision": "1", "in_list_view": 1},
	],
	"Non Conformance": [
		{"fieldname": "xyz_soort", "fieldtype": "Select", "options": "Afwijking\nKlacht\nVerbetervoorstel", "default": "Afwijking", "label": "Soort", "insert_after": "subject", "in_list_view": 1, "in_standard_filter": 1},
		{"fieldname": "xyz_klant", "fieldtype": "Link", "options": "Customer", "label": "Klant", "insert_after": "xyz_soort", "depends_on": "eval:doc.xyz_soort=='Klacht'"},
	],
	"Supplier": [
		{"fieldname": "xyz_oordeel", "fieldtype": "Select", "options": "\nGoedgekeurd\nVoorwaardelijk\nAfgekeurd", "label": "Oordeel", "insert_after": "supplier_group", "read_only": 1, "description": "Uit de laatste leveranciersbeoordeling."},
		{"fieldname": "xyz_beoordeeld_op", "fieldtype": "Date", "label": "Beoordeeld op", "insert_after": "xyz_oordeel", "read_only": 1},
	],
}


def agenda() -> list[str]:
	"""De vaste punten van een directiebeoordeling (ISO 9001 en 14001 § 9.3, VCA 1.2), in de taal van de gebruiker."""
	return [
		_("Acties uit de vorige directiebeoordeling"),
		_("Veranderingen binnen en buiten het bedrijf, wet- en regelgeving"),
		_("Doelstellingen: gehaald of niet"),
		_("Ongevallen, incidenten en de RI&E"),
		_("Audits en afwijkingen"),
		_("Klanttevredenheid en klachten"),
		_("Leveranciers en onderaannemers"),
		_("Milieu: afval en CO2"),
		_("Middelen, opleiding en certificaten"),
		_("Besluiten en verbeteracties"),
	]


def na_migratie() -> None:
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(VELDEN, update=True)


def _risicos(doc) -> None:
	for r in doc.get("risicos") or []:
		r.score = flt(r.waarschijnlijkheid) * flt(r.blootstelling) * flt(r.effect)
		r.klasse = kam.klasse(r.score)


def _zonder_maatregel(doc) -> list[str]:
	return [r.onderwerp for r in doc.get("risicos") or [] if r.score > kam.KLASSEN[0][0] and not r.maatregel]


# --- CO2 --------------------------------------------------------------------------------------------------------


def reken_emissie(doc) -> None:
	veiligheid._vereis_bij(doc.bedrijf)
	scope, eenheid, factor = EMISSIES.get(doc.bron, ("3", "", 0.0))
	doc.scope = scope
	doc.eenheid = eenheid or doc.eenheid
	# De standaardfactor bij een nieuwe regel zonder factor, en opnieuw als de bron wisselt; een eigen factor blijft.
	if (not flt(doc.factor)) if doc.is_new() else doc.has_value_changed("bron"):
		doc.factor = factor
	if flt(doc.hoeveelheid) <= 0:
		frappe.throw(_("De hoeveelheid moet groter zijn dan nul"))
	if doc.bron == "Overig" and not doc.toelichting:
		frappe.throw(_("Zeg bij Overig in de toelichting wat het is en waar de factor vandaan komt"))
	doc.kg_co2 = round(flt(doc.hoeveelheid) * flt(doc.factor), 1)


def footprint(bedrijf: str, van, tot) -> dict:
	rijen = frappe.db.sql(
		"select scope, bron, sum(kg_co2) from `tabCO2 Emissie` where bedrijf = %s and datum between %s and %s group by scope, bron order by 3 desc", (bedrijf, van, tot)
	)
	per_scope = {"1": 0.0, "2": 0.0, "3": 0.0}
	for scope, _bron, kg in rijen:
		per_scope[scope] = per_scope.get(scope, 0.0) + flt(kg)
	return {
		"ton": round(sum(per_scope.values()) / 1000, 1),
		"scope": {s: round(kg / 1000, 1) for s, kg in per_scope.items()},
		"bronnen": [{"scope": s, "bron": b, "ton": round(flt(kg) / 1000, 1)} for s, b, kg in rijen],
	}


# --- V&G-plan en taakrisicoanalyse ------------------------------------------------------------------------------


def kennisgeving_nodig(doc) -> bool:
	"""Arbobesluit 2.27: meer dan 500 mandagen, of langer dan 30 werkdagen met meer dan 20 mensen tegelijk."""
	return cint(doc.mandagen) > 500 or (cint(doc.werkdagen) > 30 and cint(doc.max_personen) > 20)


def reken_vg_plan(doc) -> None:
	kam._bedrijf_van(doc)
	doc.titel = _("V&G-plan {0} ({1})").format(frappe.db.get_value("Project", doc.project, "project_name") or doc.project, _(doc.fase))
	doc.kennisgeving_nodig = int(kennisgeving_nodig(doc))
	_risicos(doc)
	if doc.status == "Vastgesteld":
		if not doc.coordinator:
			frappe.throw(_("Een vastgesteld V&G-plan heeft een coördinator"))
		if doc.kennisgeving_nodig and not doc.kennisgeving_op:
			frappe.throw(_("Dit werk moet gemeld worden bij de Arbeidsinspectie; vul in wanneer de kennisgeving is gedaan"))
		zonder = _zonder_maatregel(doc)
		if zonder:
			frappe.throw(_("Geef een maatregel bij elk risico boven Aanvaardbaar: {0}").format(", ".join(zonder)))


def reken_tra(doc) -> None:
	kam._bedrijf_van(doc)
	doc.titel = f"{doc.soort} · {doc.werkzaamheid}"
	_risicos(doc)
	if doc.soort == "LMRA":
		# De LMRA beslist zelf: alle vijf ja, anders niet beginnen.
		if doc.status != "Vervallen":
			doc.status = "Akkoord" if all(doc.get(v) for v in LMRA) else "Niet starten"
		return
	if doc.status == "Akkoord":
		zonder = _zonder_maatregel(doc)
		if zonder:
			frappe.throw(_("Geef een maatregel bij elk risico boven Aanvaardbaar: {0}").format(", ".join(zonder)))
		stoppen = [r.onderwerp for r in doc.get("risicos") or [] if r.klasse == kam.KLASSEN[-1][1]]
		if stoppen:
			frappe.throw(_("Met dit risico begint het werk niet; verlaag het eerst: {0}").format(", ".join(stoppen)))


# --- interne audits ---------------------------------------------------------------------------------------------


def reken_audit(doc) -> None:
	veiligheid._vereis_bij(doc.bedrijf)
	doc.titel = f"{doc.onderwerp} · {frappe.utils.formatdate(doc.datum)}"
	if doc.status == "Uitgevoerd":
		if getdate(doc.datum) > getdate(today()):
			frappe.throw(_("Een audit in de toekomst is nog niet uitgevoerd"))
		if not frappe.utils.strip_html(doc.bevindingen or "").strip():
			frappe.throw(_("Schrijf de bevindingen op voordat je de audit op Uitgevoerd zet"))
	if not doc.is_new():
		doc.afwijkingen = frappe.db.count("Non Conformance", {"xyz_bron_type": "Interne Audit", "xyz_bron": doc.name})


def audit_bijgewerkt(doc) -> None:
	"""Een uitgevoerde audit komt één keer als regel op het bedrijfscertificaat."""
	if doc.status != "Uitgevoerd" or not doc.bedrijfscertificaat or doc.op_certificaat:
		return
	certificaat = frappe.get_doc("Bedrijfscertificaat", doc.bedrijfscertificaat)
	certificaat.append(
		"audits",
		{"datum": doc.datum, "soort": "Intern", "auditor": doc.auditor, "uitkomst": "Kleine afwijkingen" if doc.afwijkingen else "Geen afwijkingen", "afwijkingen": doc.afwijkingen, "opmerking": doc.name},
	)
	certificaat.save(ignore_permissions=True)
	doc.db_set("op_certificaat", 1, update_modified=False)


@frappe.whitelist(methods=["POST"])
def afwijking_uit_audit(audit: str, onderwerp: str, details: str | None = None) -> str:
	"""Een bevinding als afwijking, met de audit als bron."""
	doc = frappe.get_doc("Interne Audit", audit)
	doc.check_permission("write")
	frappe.has_permission("Non Conformance", "create", throw=True)
	if not doc.procedure:
		frappe.throw(_("Kies eerst de procedure die is getoetst; een afwijking hoort bij een procedure"))
	nc = frappe.get_doc(
		{"doctype": "Non Conformance", "subject": onderwerp, "procedure": doc.procedure, "status": "Open", "details": details, "xyz_bedrijf": doc.bedrijf, "xyz_bron_type": "Interne Audit", "xyz_bron": doc.name}
	).insert()
	doc.save()
	return nc.name


# --- directiebeoordeling ----------------------------------------------------------------------------------------


def samenvatting(cijfers: dict) -> str:
	"""De KAM-cijfers als leesbare regels, voor in het verslag."""
	regels = [_("Periode {0} t/m {1}").format(frappe.utils.formatdate(cijfers["van"]), frappe.utils.formatdate(cijfers["tot"]))]
	for meting, waarde in cijfers["waarden"].items():
		regels.append(f"{_(meting)}: {'-' if waarde is None else f'{waarde:g}'}")
	return "\n".join(regels)


@frappe.whitelist(methods=["POST"])
def directiebeoordeling(bedrijf: str, jaar: int | str | None = None, datum: str | None = None) -> str:
	"""De directiebeoordeling van een jaar: een Quality Meeting met de vaste agenda en de cijfers van dat jaar. Bestaat
	hij al, dan krijg je die terug."""
	frappe.has_permission("Quality Meeting", "create", throw=True)
	jaar = cint(jaar) or getdate(today()).year
	bestaand = frappe.db.get_value("Quality Meeting", {"xyz_bedrijf": bedrijf, "xyz_soort": "Directiebeoordeling", "xyz_jaar": jaar}, "name")
	if bestaand:
		return bestaand
	veiligheid._vereis_bij(bedrijf)
	tot = min(getdate(today()), getdate(f"{jaar}-12-31"))
	doc = frappe.get_doc(
		{
			"doctype": "Quality Meeting",
			"status": "Open",
			"xyz_bedrijf": bedrijf,
			"xyz_soort": "Directiebeoordeling",
			"xyz_jaar": jaar,
			"xyz_datum": datum or today(),
			"xyz_cijfers": samenvatting(kam.meet(bedrijf, f"{jaar}-01-01", tot)),
			"agenda": [{"agenda": punt} for punt in agenda()],
		}
	)
	doc.insert()
	return doc.name


# --- leveranciers, klanten --------------------------------------------------------------------------------------


def oordeel(cijfer: float) -> str:
	return "Goedgekeurd" if cijfer >= 3.5 else "Voorwaardelijk" if cijfer >= 2.5 else "Afgekeurd"


def reken_leverancier(doc) -> None:
	veiligheid._vereis_bij(doc.bedrijf)
	gegeven = [cint(doc.get(v)) for v in CIJFERS if cint(doc.get(v))]
	if not gegeven:
		frappe.throw(_("Geef minstens één cijfer"))
	doc.cijfer = round(sum(gegeven) / len(gegeven), 1)
	doc.oordeel = oordeel(doc.cijfer)
	if doc.oordeel != "Goedgekeurd" and not doc.toelichting:
		frappe.throw(_("Leg uit waarom de leverancier niet zonder meer is goedgekeurd"))


def leverancier_bijgewerkt(doc) -> None:
	"""Het oordeel van de laatste beoordeling staat op de leverancier."""
	laatste = frappe.get_all("Leveranciersbeoordeling", filters={"leverancier": doc.leverancier}, fields=["oordeel", "datum"], order_by="datum desc, creation desc", limit=1)
	waarden = {"xyz_oordeel": laatste[0].oordeel, "xyz_beoordeeld_op": laatste[0].datum} if laatste else {"xyz_oordeel": None, "xyz_beoordeeld_op": None}
	frappe.db.set_value("Supplier", doc.leverancier, waarden, update_modified=False)


def vul_feedback(doc, method=None) -> None:
	"""Het gemiddelde cijfer van de klant, en het bedrijf uit het project."""
	if doc.get("xyz_project") and not doc.get("xyz_bedrijf"):
		doc.xyz_bedrijf = frappe.db.get_value("Project", doc.xyz_project, "company")
	gegeven = [cint(p.rating) for p in doc.get("parameters") or [] if cint(p.rating)]
	doc.xyz_cijfer = round(sum(gegeven) / len(gegeven), 1) if gegeven else None


# --- registers --------------------------------------------------------------------------------------------------


def reken_eis(doc) -> None:
	veiligheid._vereis_bij(doc.bedrijf)
	if doc.getoetst_op and not doc.volgende_toets:
		doc.volgende_toets = add_years(doc.getoetst_op, 1)
	if doc.status == "Voldoet" and not doc.hoe_voldaan:
		frappe.throw(_("Schrijf op hoe het bedrijf aan de eis voldoet"))


def reken_milieuaspect(doc) -> None:
	veiligheid._vereis_bij(doc.bedrijf)
	doc.score = cint(doc.ernst) * cint(doc.frequentie)
	doc.significant = int(doc.score >= SIGNIFICANT)
	if doc.significant and not doc.beheersmaatregel:
		frappe.throw(_("Een significant milieuaspect heeft een beheersmaatregel"))


def vib_verouderd(vib_datum, op=None) -> bool:
	return not vib_datum or getdate(add_years(vib_datum, VIB_JAREN)) < getdate(op or today())


def reken_stof(doc) -> None:
	veiligheid._vereis_bij(doc.bedrijf)
	doc.vib_verouderd = int(doc.status == "In gebruik" and vib_verouderd(doc.vib_datum))
	if doc.cmr and not doc.pbm:
		frappe.throw(_("Bij een kankerverwekkende, mutagene of reprotoxische stof hoort wat je draagt en hoe je blootstelling voorkomt"))


def bhvers(bedrijf: str) -> int:
	return cint(
		frappe.db.sql(
			"""select count(distinct c.medewerker) from `tabCertificaat` c join `tabEmployee` e on e.name = c.medewerker
			where e.company = %s and e.status = 'Active' and c.soort = 'BHV' and c.status != 'Verlopen'""",
			bedrijf,
		)[0][0]
	)


def reken_noodplan(doc) -> None:
	kam._bedrijf_van(doc)
	doc.titel = _("Noodplan {0}").format(doc.plek or doc.bedrijf)
	if doc.datum and not doc.herzien_op:
		doc.herzien_op = add_years(doc.datum, 1)
	doc.bhvers = bhvers(doc.bedrijf)
	if doc.status == "Vastgesteld" and not (doc.verzamelplaats and doc.noodnummers):
		frappe.throw(_("Een vastgesteld noodplan noemt de verzamelplaats en de noodnummers"))


def reken_oefening(doc) -> None:
	kam._bedrijf_van(doc)
	if doc.noodplan and not doc.bedrijf:
		doc.bedrijf = frappe.db.get_value("Noodplan", doc.noodplan, "bedrijf")
	if doc.status == "Gehouden":
		if getdate(doc.datum) > getdate(today()):
			frappe.throw(_("Een oefening in de toekomst is nog niet gehouden"))
		if not doc.bevindingen:
			frappe.throw(_("Schrijf op hoe de oefening ging voordat je hem op Gehouden zet"))


# --- meten ------------------------------------------------------------------------------------------------------


def meet(bedrijf: str, van, tot) -> dict:
	"""Wat dit deel aan de KAM-cijfers toevoegt: de waarden voor de doelstellingen en de lijsten voor het overzicht."""
	vandaag = getdate(today())
	co2 = footprint(bedrijf, van, tot)
	audits = frappe.get_all("Interne Audit", filters={"bedrijf": bedrijf, "datum": ("between", (van, getdate(f"{getdate(tot).year}-12-31")))}, fields=["name", "onderwerp", "datum", "status", "afwijkingen"], order_by="datum")
	uitgevoerd = [a for a in audits if a.status == "Uitgevoerd" and getdate(a.datum) <= getdate(tot)]
	for a in audits:
		a["te_laat"] = a.status == "Gepland" and getdate(a.datum) < vandaag
	tijd = (f"{van} 00:00:00", f"{tot} 23:59:59")
	klachten = frappe.db.count("Non Conformance", {"xyz_bedrijf": bedrijf, "xyz_soort": "Klacht", "creation": ("between", tijd)})
	tevreden = frappe.db.sql("select avg(xyz_cijfer), count(*) from `tabQuality Feedback` where xyz_bedrijf = %s and ifnull(xyz_cijfer, 0) > 0 and creation between %s and %s", (bedrijf, *tijd))[0]
	oefeningen = frappe.db.count("Noodoefening", {"bedrijf": bedrijf, "status": "Gehouden", "datum": ("between", (van, tot))})
	noodplan = frappe.get_all("Noodplan", filters={"bedrijf": bedrijf, "status": "Vastgesteld"}, fields=["name", "titel", "herzien_op"], order_by="datum desc", limit=1)
	eisen = frappe.get_all(
		"Wettelijke Eis",
		filters={"bedrijf": bedrijf, "status": ("!=", "Niet van toepassing")},
		or_filters={"status": ("in", ["Aandacht", "Voldoet niet"]), "volgende_toets": ("<", vandaag)},
		fields=["name", "onderwerp", "thema", "status", "volgende_toets"],
		order_by="volgende_toets",
	)
	stoffen = frappe.get_all("Gevaarlijke Stof", filters={"bedrijf": bedrijf, "status": "In gebruik"}, fields=["name", "stof", "cmr", "vib_datum"])
	for s in stoffen:
		s["verouderd"] = vib_verouderd(s.vib_datum)
	leveranciers = frappe.db.sql(
		"""select b.leverancier, s.supplier_name, b.oordeel, b.cijfer, b.datum from `tabLeveranciersbeoordeling` b join `tabSupplier` s on s.name = b.leverancier
		where b.bedrijf = %s and b.oordeel != 'Goedgekeurd' and b.datum = (select max(x.datum) from `tabLeveranciersbeoordeling` x where x.leverancier = b.leverancier and x.bedrijf = b.bedrijf)
		order by b.cijfer""",
		bedrijf,
		as_dict=True,
	)
	return {
		"waarden": {
			"CO2-uitstoot (ton)": co2["ton"] if co2["bronnen"] else None,
			"Interne audits": len(uitgevoerd),
			"Klachten": klachten,
			"Klanttevredenheid (1-5)": round(flt(tevreden[0]), 1) if tevreden[1] else None,
			"Noodoefeningen": oefeningen,
		},
		"co2": co2,
		"audits": audits,
		"feedback": cint(tevreden[1]),
		"noodplan": noodplan[0] if noodplan else None,
		"bhvers": bhvers(bedrijf),
		"eisen": eisen,
		"stoffen": {"aantal": len(stoffen), "cmr": sum(1 for s in stoffen if s.cmr), "verouderd": [s for s in stoffen if s["verouderd"]]},
		"leveranciers": leveranciers,
		"beoordeeld": frappe.db.count("Leveranciersbeoordeling", {"bedrijf": bedrijf, "datum": ("between", (van, tot))}),
	}


def dagelijks() -> None:
	"""De stand van het veiligheidsinformatieblad schuift mee, en wie Quality Manager is, hoort een week van tevoren
	dat er een interne audit komt."""
	if not veiligheid.aan():
		return
	for s in frappe.get_all("Gevaarlijke Stof", filters={"status": "In gebruik"}, fields=["name", "vib_datum", "vib_verouderd"]):
		if int(vib_verouderd(s.vib_datum)) != cint(s.vib_verouderd):
			frappe.db.set_value("Gevaarlijke Stof", s.name, "vib_verouderd", int(vib_verouderd(s.vib_datum)), update_modified=False)
	for a in frappe.get_all("Interne Audit", filters={"status": "Gepland"}, fields=["name", "titel", "datum"]):
		if date_diff(a.datum, today()) == 7:
			for gebruiker in kam._kwaliteitsmanagers():
				frappe.get_doc(
					{"doctype": "Notification Log", "for_user": gebruiker, "type": "Alert", "document_type": "Interne Audit", "document_name": a.name, "subject": _("Interne audit over een week: {0}").format(a.titel)}
				).insert(ignore_permissions=True)

