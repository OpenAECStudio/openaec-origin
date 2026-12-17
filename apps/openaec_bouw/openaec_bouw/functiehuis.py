"""Functiehuis: van sector en cao naar functie en salarisschaal, en daaruit het loon in het arbeidscontract.

Zoveel mogelijk wat ERPNext en Frappe HR al hebben:

- **Functie** is de `Designation` van ERPNext. Daarbij in de laag: de cao en de functiegroep, de salarisschaal, en het
  functieprofiel (taken, verantwoordelijkheden, kwalificaties). De vaardigheden staan er in Frappe HR al bij.
- **Salarisschaal** is de `Employee Grade` van Frappe HR. Daarbij in de laag: de cao, de functiegroep en de **treden**
  met het maandloon bij voltijd. Het uurloon rekent de schaal zelf uit met de normuren van de cao.
- **Het contract** (`Arbeidscontract`) noemt al functie, schaal en trede. Met *Loon volgt de schaal* komen het
  maandloon (naar rato van de contractfactor) en het uurloon uit de trede; zonder schaal neemt het die van de functie.
- **Loonafspraak**: een verhoging uit de cao-periode (een percentage, een bedrag of beide) gaat in één keer over alle
  schalen van die cao, en daarna over de lopende contracten die de schaal volgen. Elke afspraak één keer.
- **Periodiek**: wie nog niet op de hoogste trede van zijn schaal staat, staat in het overzicht; de trede ophogen blijft
  een besluit van de werkgever (een nieuw contract of de trede aanpassen).

De sector staat op de cao (`Cao.sector`), zo ook voor de metaal en de techniek. Het rapport *Functiehuis* laat het
geheel zien: per functie of per medewerker.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, today

VOORVOEGSEL = "xyz_"
HR = {"HR Manager", "System Manager"}

VELDEN = {
	"Designation": [
		{"fieldname": "xyz_sectie_functiehuis", "fieldtype": "Section Break", "label": "Functiehuis", "insert_after": "description"},
		{"fieldname": "xyz_cao", "fieldtype": "Link", "options": "Cao", "label": "Cao", "insert_after": "xyz_sectie_functiehuis"},
		{"fieldname": "xyz_functiegroep", "fieldtype": "Data", "label": "Functiegroep", "insert_after": "xyz_cao", "description": "Zoals de cao de functie indeelt, bijvoorbeeld C of 5."},
		{"fieldname": "xyz_salarisschaal", "fieldtype": "Link", "options": "Employee Grade", "label": "Salarisschaal", "insert_after": "xyz_functiegroep"},
		{"fieldname": "xyz_kolom_functiehuis", "fieldtype": "Column Break", "insert_after": "xyz_salarisschaal"},
		{"fieldname": "xyz_kwalificaties", "fieldtype": "Small Text", "label": "Kwalificaties", "insert_after": "xyz_kolom_functiehuis", "description": "Opleiding, diploma's en certificaten die bij de functie horen."},
		{"fieldname": "xyz_sectie_profiel", "fieldtype": "Section Break", "label": "Functieprofiel", "insert_after": "xyz_kwalificaties"},
		{"fieldname": "xyz_taken", "fieldtype": "Text", "label": "Taken", "insert_after": "xyz_sectie_profiel"},
		{"fieldname": "xyz_kolom_profiel", "fieldtype": "Column Break", "insert_after": "xyz_taken"},
		{"fieldname": "xyz_verantwoordelijkheden", "fieldtype": "Text", "label": "Verantwoordelijkheden", "insert_after": "xyz_kolom_profiel"},
	],
	"Employee Grade": [
		{"fieldname": "xyz_sectie_schaal", "fieldtype": "Section Break", "label": "Salarisschaal", "insert_after": "currency"},
		{"fieldname": "xyz_cao", "fieldtype": "Link", "options": "Cao", "label": "Cao", "insert_after": "xyz_sectie_schaal"},
		{"fieldname": "xyz_kolom_schaal", "fieldtype": "Column Break", "insert_after": "xyz_cao"},
		{"fieldname": "xyz_functiegroep", "fieldtype": "Data", "label": "Functiegroep", "insert_after": "xyz_kolom_schaal"},
		{"fieldname": "xyz_sectie_treden", "fieldtype": "Section Break", "label": "Treden", "insert_after": "xyz_functiegroep",
			"description": "Het maandloon bij voltijd per trede. Het uurloon volgt uit de normuren van de cao."},
		{"fieldname": "xyz_treden", "fieldtype": "Table", "options": "Salaristrede", "label": "Treden", "insert_after": "xyz_sectie_treden"},
	],
}


def na_migratie() -> None:
	if not frappe.db.exists("DocType", "Employee Grade"):
		return
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(VELDEN, update=True)


def _vereis_hr() -> None:
	if not HR & set(frappe.get_roles()):
		frappe.throw(_("Alleen HR mag het functiehuis aanpassen."), frappe.PermissionError)


# --- de schaal ----------------------------------------------------------------------------------------------------


def normuren(cao: str | None, datum=None) -> float:
	"""De normuren per week van de cao op een datum (de eerste werknemersgroep met een periode), anders 40."""
	if cao:
		from openaec_bouw import personeel

		for groep in [r.groep for r in frappe.get_cached_doc("Cao", cao).werknemersgroepen]:
			periode = personeel.periode_op(cao, groep, datum or today())
			uren = flt(frappe.db.get_value("Cao Periode", periode, "normuren_per_week")) if periode else 0
			if uren:
				return uren
	return 40.0


def uurloon(maandloon: float, uren_per_week: float) -> float:
	"""Een maand is 13/3 week."""
	return flt(flt(maandloon) / (flt(uren_per_week) * 13 / 3), 2) if flt(uren_per_week) else 0.0


def reken_schaal(doc, method=None) -> None:
	"""Employee Grade opslaan: de treden op volgorde, elk nummer één keer, oplopend in loon, met het uurloon erbij."""
	treden = doc.get("xyz_treden") or []
	if not treden:
		return
	nummers = [cint(t.trede) for t in treden]
	if len(set(nummers)) != len(nummers):
		frappe.throw(_("Een trede staat twee keer in de schaal."))
	treden.sort(key=lambda t: cint(t.trede))
	uren = normuren(doc.get("xyz_cao"))
	vorig = None
	for i, t in enumerate(treden, start=1):
		t.idx = i
		if flt(t.maandloon) <= 0:
			frappe.throw(_("Trede {0} heeft geen maandloon.").format(t.trede))
		if vorig is not None and flt(t.maandloon) < vorig:
			frappe.throw(_("Trede {0} verdient minder dan de trede ervoor.").format(t.trede))
		vorig = flt(t.maandloon)
		t.uurloon = uurloon(t.maandloon, uren)


def trede_van(schaal: str, trede) -> frappe._dict | None:
	if not schaal or trede in (None, "") or not frappe.db.exists("Employee Grade", schaal):
		return None
	return frappe.db.get_value("Salaristrede", {"parent": schaal, "parenttype": "Employee Grade", "trede": cint(trede)}, ["trede", "maandloon", "uurloon"], as_dict=True)


# --- het contract -------------------------------------------------------------------------------------------------


def vul_contract(doc) -> None:
	"""Bij het opslaan van een arbeidscontract: de schaal van de functie als er geen staat, en met *Loon volgt de schaal*
	het loon uit de trede."""
	if doc.functie and not doc.schaal and frappe.db.has_column("Designation", "xyz_salarisschaal"):
		doc.schaal = frappe.db.get_value("Designation", doc.functie, "xyz_salarisschaal")
	if not doc.get("loon_volgt_schaal"):
		return
	if not doc.schaal or doc.trede in (None, ""):
		frappe.throw(_("Kies een schaal en een trede, of zet *Loon volgt de schaal* uit."))
	rij = trede_van(doc.schaal, doc.trede)
	if not rij:
		frappe.throw(_("Schaal {0} heeft geen trede {1}.").format(doc.schaal, doc.trede))
	doc.loon_per_maand = flt(flt(rij.maandloon) * (flt(doc.contractfactor) or 1), 2)
	doc.uurloon = rij.uurloon


def _lopende_contracten(schalen: list[str]) -> list[str]:
	if not schalen:
		return []
	return frappe.get_all("Arbeidscontract", filters={"loon_volgt_schaal": 1, "schaal": ("in", schalen), "status": ("in", ("Lopend", "Toekomstig"))}, pluck="name")


def herreken_contracten(schalen: list[str]) -> int:
	"""De lopende en toekomstige contracten die deze schalen volgen opnieuw rekenen."""
	gedaan = 0
	for naam in _lopende_contracten(schalen):
		doc = frappe.get_doc("Arbeidscontract", naam)
		oud = flt(doc.loon_per_maand)
		doc.save(ignore_permissions=True)
		if flt(doc.loon_per_maand) != oud:
			doc.add_comment("Info", _("Loon uit de schaal bijgewerkt: {0} → {1} per maand.").format(frappe.format(oud, "Currency"), frappe.format(doc.loon_per_maand, "Currency")))
			gedaan += 1
	return gedaan


# --- de loonafspraak ----------------------------------------------------------------------------------------------


@frappe.whitelist(methods=["POST"])
def pas_loonafspraak_toe(periode: str, regel: str) -> dict:
	"""Een loonafspraak van een cao-periode in alle schalen van die cao: elke trede maal (1 + percentage) plus het
	bedrag, op hele centen. Daarna de contracten die de schaal volgen. Elke afspraak gaat er één keer in."""
	_vereis_hr()
	p = frappe.get_doc("Cao Periode", periode)
	afspraak = next((r for r in p.loonafspraken if r.name == regel), None)
	if not afspraak:
		frappe.throw(_("Deze loonafspraak hoort niet bij periode {0}.").format(periode))
	if afspraak.toegepast_op:
		frappe.throw(_("Deze loonafspraak is al op {0} in de schalen verwerkt.").format(frappe.format(afspraak.toegepast_op, "Date")))
	if not flt(afspraak.percentage) and not flt(afspraak.bedrag):
		frappe.throw(_("Deze loonafspraak heeft geen percentage en geen bedrag."))
	schalen = frappe.get_all("Employee Grade", filters={"xyz_cao": p.cao}, pluck="name")
	if not schalen:
		frappe.throw(_("Cao {0} heeft nog geen salarisschalen.").format(p.cao))
	treden = 0
	for naam in schalen:
		schaal = frappe.get_doc("Employee Grade", naam)
		for t in schaal.get("xyz_treden") or []:
			t.maandloon = flt(flt(t.maandloon) * (1 + flt(afspraak.percentage) / 100) + flt(afspraak.bedrag), 2)
			treden += 1
		schaal.save(ignore_permissions=True)
		schaal.add_comment("Info", _("Loonafspraak van {0} verwerkt ({1}): {2}.").format(frappe.format(afspraak.datum, "Date"), periode, _omschrijving(afspraak)))
	frappe.db.set_value("Cao Loonafspraak", afspraak.name, "toegepast_op", today())
	return {"schalen": len(schalen), "treden": treden, "contracten": herreken_contracten(schalen)}


def _omschrijving(afspraak) -> str:
	delen = []
	if flt(afspraak.percentage):
		delen.append(f"{flt(afspraak.percentage):g}%")
	if flt(afspraak.bedrag):
		delen.append(frappe.format(afspraak.bedrag, "Currency"))
	return " + ".join(delen) + (f" ({afspraak.omschrijving})" if afspraak.omschrijving else "")


# --- het overzicht ------------------------------------------------------------------------------------------------


def _schalen() -> dict[str, frappe._dict]:
	uit = {}
	for s in frappe.get_all("Employee Grade", fields=["name", "xyz_cao", "xyz_functiegroep"]):
		treden = frappe.get_all("Salaristrede", filters={"parent": s.name, "parenttype": "Employee Grade"}, fields=["trede", "maandloon"], order_by="trede")
		s.laagste = flt(treden[0].maandloon) if treden else None
		s.hoogste = flt(treden[-1].maandloon) if treden else None
		s.max_trede = cint(treden[-1].trede) if treden else None
		uit[s.name] = s
	return uit


def functies(bedrijf: str | None = None) -> list[dict]:
	"""Per functie: cao, functiegroep, schaal met het laagste en hoogste maandloon, en het aantal medewerkers."""
	schalen = _schalen()
	filters = {"status": "Active", **({"company": bedrijf} if bedrijf else {})}
	aantal = {}
	for m in frappe.get_all("Employee", filters=filters, fields=["designation"]):
		aantal[m.designation] = aantal.get(m.designation, 0) + 1
	uit = []
	for f in frappe.get_all("Designation", fields=["name", "xyz_cao", "xyz_functiegroep", "xyz_salarisschaal"], order_by="name"):
		if not (f.xyz_cao or f.xyz_salarisschaal or aantal.get(f.name)):
			continue
		s = schalen.get(f.xyz_salarisschaal) or frappe._dict()
		sector = frappe.db.get_value("Cao", f.xyz_cao, "sector") if f.xyz_cao else None
		uit.append({"functie": f.name, "sector": sector, "cao": f.xyz_cao, "functiegroep": f.xyz_functiegroep, "schaal": f.xyz_salarisschaal, "laagste": s.laagste, "hoogste": s.hoogste, "medewerkers": aantal.get(f.name, 0)})
	return sorted(uit, key=lambda r: (r["sector"] or "~", r["cao"] or "~", r["functiegroep"] or "~", r["functie"]))


def medewerkers(bedrijf: str | None = None) -> list[dict]:
	"""Per lopend contract: functie, schaal, trede en loon, en of er nog een periodiek in de schaal zit."""
	schalen = _schalen()
	filters = {"status": "Lopend", **({"bedrijf": bedrijf} if bedrijf else {})}
	uit = []
	for c in frappe.get_all("Arbeidscontract", filters=filters, fields=["name", "medewerker", "medewerker_naam", "bedrijf", "functie", "schaal", "trede", "loon_per_maand", "uurloon", "loon_volgt_schaal"], order_by="medewerker_naam"):
		s = schalen.get(c.schaal)
		periodiek = bool(s and s.max_trede is not None and c.trede not in (None, "") and cint(c.trede) < s.max_trede)
		uit.append({**c, "max_trede": s.max_trede if s else None, "periodiek": periodiek})
	return uit
