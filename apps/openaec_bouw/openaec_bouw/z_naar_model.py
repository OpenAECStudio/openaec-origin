"""Z op het model: waar elk veld van Z heen gaat. Ontwerp: `docs/velden-harmonisatie.md`, `docs/y-en-z-in-xyz.md`.

Z (`z_next`) zette 370 eigen velden op standaard-doctypes, als fixture. Ze gaan naar:

- **het standaardveld** van ERPNext of Frappe HR, waar dat bestaat (opmerkingen, titel, lead, vestiging, projecttype,
  voortgang, adres, contactpersoon, bankrekening, betaalvoorwaarde, tarieven per uursoort);
- **een veld van X of Y** dat hetzelfde betekent (`xyz_aanneemsom`, `xyz_klantreferentie`, `xyz_kvk_nummer`);
- **Bedrijfsinstellingen**, voor de 93 velden op het bedrijf (`bedrijfsinstellingen.neem_z_over`);
- **de laag van Origin** (`xyz_…`) voor wat geen standaard heeft. De definities staan in `data/velden_z.json`, één
  keer gemaakt uit de fixture van Z en sindsdien van Origin;
- of ze blijven nog even staan: de velden van een **klantmodule** (Bouw7, de overgang uit Exact en Basecone, de
  correcties voor Power BI, de map in Dropbox) en die op de **eigen doctypes van Z**, die in 0.15 met hun doctype
  meeverhuizen.

`zet_om` draait na `laag.zet_om` bij elke migratie, alleen op een omgeving waar velden van Z staan. Eerst gaan de
waarden over, pas daarna verdwijnt het oude veld; gaat iets mis, dan blijft het staan en komt er een opmerking.
"""

import json
import os

import frappe
from frappe.utils import cint, flt

from openaec_bouw import laag
from openaec_bouw.laag import VOORVOEGSEL

# Naar het standaardveld van ERPNext: (doctype, veld van Z) → standaardveld.
STANDAARD = {
	("Customer", "zapp_lead"): "lead_name",
	("Customer", "zapp_opmerkingen"): "customer_details",
	("Supplier", "zapp_opmerkingen"): "supplier_details",
	("Sales Invoice", "zapp_opmerkingen"): "remarks",
	("Purchase Invoice", "zapp_opmerking"): "remarks",
	("Project", "zapp_omschrijving"): "notes",
	("Quotation", "custom_title"): "title",
}

# Naar een veld van X of Y dat hetzelfde betekent.
ZELFDE = {
	("Project", "zapp_aanneemsom"): "xyz_aanneemsom",
	("Project", "zapp_referentie"): "xyz_klantreferentie",
	("Project", "custom_address"): "xyz_adres",
	("Customer", "zapp_kvk"): "xyz_kvk_nummer",
	("Supplier", "zapp_kvk"): "xyz_kvk_nummer",
	("Customer", "zapp_g_rekening_pct"): "xyz_g_percentage",
	("Supplier", "zapp_g_rekening_pct"): "xyz_g_percentage",
	("Employee", "zapp_bsn"): "xyz_bsn",
	("Quotation", "custom_description_quotation"): "xyz_omschrijving",
}

# Een andere naam in de laag dan `xyz_` plus de naam zonder `zapp_`.
NAAM = {
	("Project", "custom_financial_progress"): "xyz_financiele_voortgang",
	("Project", "custom_progress_by"): "xyz_voortgang_door",
	("Project", "custom_progress_updated"): "xyz_voortgang_op",
	("Quotation", "custom_acquisitie_status"): "xyz_acquisitie_status",
	("Quotation", "custom_actie_status"): "xyz_actie_status",
	("Quotation", "custom_bedrag_uit_calculatie"): "xyz_bedrag_uit_calculatie",
	("Quotation", "custom_project_titel"): "xyz_projecttitel",
	("Quotation", "custom_scoringskans"): "xyz_scoringskans",
	("Quotation", "custom_vervolgactie_op"): "xyz_vervolgactie_op",
	("Employee", "custom_gross_hourly_rate"): "xyz_bruto_uurloon",
	("User", "zapp_ui_thema"): "xyz_thema_z",
}

# Een vestiging is in ERPNext een `Branch`; Z had een keuzelijst zonder keuzes.
VESTIGING = {"Project", "Quotation", "Department"}

# Wordt een record van ERPNext in plaats van een veld (zie de functies onderaan).
ADRES_PROJECT = ("zapp_straatnaam", "zapp_huisnummer", "zapp_postcode", "zapp_plaats", "zapp_land", "zapp_werkadres")
CONTACT_PROJECT = ("zapp_voornaam_contactpersoon", "zapp_achternaam_contactpersoon", "zapp_email_contactpersoon")
CONTACT_RELATIE = ("zapp_email", "zapp_telefoon", "zapp_mobiel")
WERKWEEK = {"zapp_ww_ma": "Maandag", "zapp_ww_di": "Dinsdag", "zapp_ww_wo": "Woensdag", "zapp_ww_do": "Donderdag", "zapp_ww_vr": "Vrijdag", "zapp_ww_za": "Zaterdag", "zapp_ww_zo": "Zondag"}
# Uursoort → (kostprijs, verkoopprijs) op de medewerker.
TARIEVEN = {"Werk": ("zapp_tarief_werk_kp", "zapp_tarief_werk_vp"), "Meerwerk": ("zapp_tarief_meerwerk_kp", "zapp_tarief_meerwerk_vp"), "Reizen": ("zapp_tarief_reis_kp", "zapp_tarief_reis_vp")}
OMGEZET = {
	("Project", "zapp_projectleider"), ("Project", "zapp_categorie"), ("Project", "zapp_voortgang"), ("Project", "custom_physical_progress"),
	("Employee", "zapp_filiaal"), ("Employee", "zapp_adres"), ("Employee", "zapp_postcode"), ("Employee", "zapp_plaats"),
	("Employee", "zapp_extern"), ("Employee", "zapp_bedrijfsnaam"), ("Employee", "zapp_kostprijs_uurtarief"), ("Employee", "zapp_verkoop_uurtarief"),
	("Customer", "zapp_iban"), ("Supplier", "zapp_iban"), ("Customer", "zapp_vervaltijd"), ("Supplier", "zapp_vervaltijd"),
	*(("Project", v) for v in ADRES_PROJECT + CONTACT_PROJECT),
	*((dt, v) for dt in ("Customer", "Supplier") for v in CONTACT_RELATIE),
	*(("Employee", v) for v in WERKWEEK),
	*(("Employee", v) for paar in TARIEVEN.values() for v in paar),
}

# Blijft nog staan.
KLANTMODULE_VELDEN = (
	"zapp_exact", "zapp_basecone", "zapp_correctie_begroting_powerbi", "zapp_correctie_werkelijke_marge_powerbi",
	"zapp_jaar1", "zapp_jaar1percentage", "zapp_jaar2", "zapp_jaar2percentage", "zapp_kroonprinses", "zapp_bwm_project", "zapp_admin_links",
)
EIGEN_DOCTYPES_VAN_Z = {"Zapp Planitem", "Z-App Bewakingscode", "OA Contract"}
BREUKEN = ("Section Break", "Column Break", "Tab Break")

VELDEN_JSON = os.path.join(os.path.dirname(__file__), "data", "velden_z.json")


def blijft(doctype: str, veld: str) -> bool:
	"""Klantmodule, eigen doctype van Z, of het bedrijf (dat doet Bedrijfsinstellingen)."""
	return (
		doctype == "Company"
		or doctype in EIGEN_DOCTYPES_VAN_Z
		or veld.startswith("custom_bouw7_")
		or veld in KLANTMODULE_VELDEN
		or doctype == "File"  # de map in Dropbox en de opmerkingen per pagina
	)


def nieuwe_naam(doctype: str, veld: str) -> str | None:
	"""De naam in de laag, of None als het veld niet in de laag komt."""
	if blijft(doctype, veld) or (doctype, veld) in STANDAARD or (doctype, veld) in ZELFDE or (doctype, veld) in OMGEZET:
		return None
	if (doctype, veld) in NAAM:
		return NAAM[(doctype, veld)]
	kort = veld.removeprefix("zapp_").removeprefix("custom_")
	return VOORVOEGSEL + ("vestiging" if kort == "filiaal" else kort)


# --- de definities -----------------------------------------------------------------------------------------------


def maak_velden_json(fixture: str) -> dict:
	"""Eén keer: de velden van de laag uit de fixture van Z, met de nieuwe namen en verwijzingen."""
	rijen = json.load(open(fixture, encoding="utf-8"))
	per: dict[str, list] = {}
	for r in rijen:
		per.setdefault(r["dt"], []).append(r)
	sleutels = (
		"label", "fieldtype", "options", "insert_after", "depends_on", "fetch_from", "fetch_if_empty", "description", "default",
		"read_only", "hidden", "in_list_view", "in_standard_filter", "reqd", "allow_on_submit", "precision", "collapsible",
		"bold", "no_copy", "ignore_user_permissions", "mandatory_depends_on", "read_only_depends_on", "print_hide", "unique",
	)
	uit: dict[str, list] = {}
	for doctype, velden in per.items():
		namen = {v["fieldname"]: nieuwe_naam(doctype, v["fieldname"]) for v in velden}
		vorige = {v["fieldname"]: v.get("insert_after") for v in velden}
		for v in velden:
			nieuw = namen[v["fieldname"]]
			if not nieuw:
				continue
			d = {k: v[k] for k in sleutels if v.get(k) not in (None, "", 0)}
			d["fieldname"] = nieuw
			# Achter het eerste veld dat er nog is: een veld van de laag, of een standaardveld.
			na = v.get("insert_after")
			while na in namen and not namen[na]:
				na = vorige.get(na)
			d["insert_after"] = namen.get(na) or na
			for k in ("depends_on", "fetch_from", "mandatory_depends_on", "read_only_depends_on"):
				if d.get(k):
					for oud, n in namen.items():
						if n:
							d[k] = d[k].replace(oud, n)
			if d["fieldtype"] == "Dynamic Link" and d.get("options") in namen:
				d["options"] = namen[d["options"]]
			if doctype in VESTIGING and v["fieldname"] == "zapp_filiaal":
				d.update(fieldtype="Link", options="Branch", label="Vestiging")
			uit.setdefault(doctype, []).append(d)
	return uit


# Erbij, voor wat een record van ERPNext werd en vanaf het project bereikbaar moet blijven.
EXTRA = {
	"Project": [{"fieldname": "xyz_contactpersoon", "label": "Contactpersoon", "fieldtype": "Link", "options": "Contact", "insert_after": "xyz_klantreferentie"}],
}


def velden() -> dict:
	with open(VELDEN_JSON, encoding="utf-8") as f:
		uit = json.load(f)
	for doctype, rijen in EXTRA.items():
		uit.setdefault(doctype, []).extend(rijen)
	return uit


def schrijf_velden_json(fixture: str) -> None:
	with open(VELDEN_JSON, "w", encoding="utf-8") as f:
		f.write(json.dumps(maak_velden_json(fixture), indent=1, ensure_ascii=False, sort_keys=True) + "\n")


def zet_velden() -> None:
	"""De velden van de laag voor Z; alleen waar Z staat, want ze wijzen naar doctypes van Z (tot 0.15)."""
	if "z_next" not in frappe.get_installed_apps():
		return
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({dt: v for dt, v in velden().items() if frappe.db.exists("DocType", dt)}, update=True)


# --- omzetten ----------------------------------------------------------------------------------------------------


def na_migratie() -> None:
	zet_om()
	zet_velden()


def zet_om() -> None:
	"""Zet elk veld van Z dat er nog staat over. Doet niets op een omgeving zonder Z."""
	eigen = frappe.get_all("Custom Field", filters={"fieldname": ("like", "zapp\\_%")}, fields=["dt", "fieldname"])
	eigen += frappe.get_all("Custom Field", filters={"fieldname": ("in", [v for _dt, v in (*NAAM, *STANDAARD, *ZELFDE, *OMGEZET) if v.startswith("custom_")])}, fields=["dt", "fieldname"])
	if not eigen:
		return
	aanwezig = {(r.dt, r.fieldname) for r in eigen}
	for (doctype, oud), standaard in STANDAARD.items():
		if (doctype, oud) in aanwezig:
			laag.naar_standaard(doctype, oud, standaard)
	for (doctype, oud), naar in ZELFDE.items():
		if (doctype, oud) in aanwezig and laag.zorg_voor(doctype, naar):
			laag.naar_standaard(doctype, oud, naar)
	for doctype, oud in sorted(aanwezig):
		nieuw = nieuwe_naam(doctype, oud)
		if nieuw and frappe.db.exists("DocType", doctype):
			laag.hernoem(doctype, oud, nieuw)
	_vestiging_als_link()
	zet_velden()
	for stap in (_projectleider, _projecttype, _voortgang, _vestiging_medewerker, _adres_project, _contact_project,
		_relaties, _medewerkers):
		_veilig(stap, aanwezig)


def _veilig(stap, aanwezig) -> None:
	frappe.db.savepoint("z_naar_model")
	try:
		stap(aanwezig)
	except Exception:
		frappe.db.rollback(save_point="z_naar_model")
		frappe.log_error(title=f"Z naar het model: {stap.__name__}")


def _waarden(doctype: str, velden, aanwezig) -> list:
	"""De rijen met minstens één van de velden gevuld, met de velden die er nog zijn."""
	velden = [v for v in velden if (doctype, v) in aanwezig and frappe.db.has_column(doctype, v)]
	if not velden:
		return []
	gevuld = " or ".join(f"coalesce(cast(`{v}` as char), '') not in ('', '0')" for v in velden)
	return frappe.db.sql(f"select name, {', '.join(f'`{v}`' for v in velden)} from `tab{doctype}` where {gevuld}", as_dict=True)


def _klaar(doctype: str, *velden) -> None:
	for v in velden:
		laag.weg(doctype, v)


def _projectleider(aanwezig) -> None:
	"""De projectleider van Z is een gebruiker; in het model is het de medewerker van die gebruiker."""
	for r in _waarden("Project", ["zapp_projectleider"], aanwezig):
		mw = frappe.db.get_value("Employee", {"user_id": r.zapp_projectleider}, "name")
		if mw and not frappe.db.get_value("Project", r.name, "xyz_projectleider"):
			frappe.db.set_value("Project", r.name, "xyz_projectleider", mw, update_modified=False)
		elif not mw:
			_opmerking("Project", r.name, f"Projectleider uit Z: {r.zapp_projectleider} (geen medewerker bij deze gebruiker)")
	_klaar("Project", "zapp_projectleider")


def _projecttype(aanwezig) -> None:
	"""De categorie van Z is het projecttype van ERPNext."""
	for r in _waarden("Project", ["zapp_categorie"], aanwezig):
		soort = r.zapp_categorie.strip()[:140]
		if not frappe.db.exists("Project Type", soort):
			frappe.get_doc({"doctype": "Project Type", "project_type": soort}).insert(ignore_permissions=True)
		if not frappe.db.get_value("Project", r.name, "project_type"):
			frappe.db.set_value("Project", r.name, "project_type", soort, update_modified=False)
	_klaar("Project", "zapp_categorie")


def _voortgang(aanwezig) -> None:
	"""De voortgang die Z met de hand bijhield: `percent_complete`, met de methode Handmatig."""
	for r in _waarden("Project", ["zapp_voortgang", "custom_physical_progress"], aanwezig):
		pct = flt(r.get("custom_physical_progress")) or flt(r.get("zapp_voortgang"))
		frappe.db.set_value("Project", r.name, {"percent_complete": pct, "percent_complete_method": "Manual"}, update_modified=False)
	_klaar("Project", "zapp_voortgang", "custom_physical_progress")


def _vestiging(naam: str) -> str:
	naam = naam.strip()[:140]
	if not frappe.db.exists("Branch", naam):
		frappe.get_doc({"doctype": "Branch", "branch": naam}).insert(ignore_permissions=True)
	return naam


def _vestiging_medewerker(aanwezig) -> None:
	"""Het filiaal van een medewerker is `branch` van ERPNext. Op project, offerte en afdeling wordt het
	`xyz_vestiging`, een link naar dezelfde vestigingen."""
	for r in _waarden("Employee", ["zapp_filiaal"], aanwezig):
		if not frappe.db.get_value("Employee", r.name, "branch"):
			frappe.db.set_value("Employee", r.name, "branch", _vestiging(r.zapp_filiaal), update_modified=False)
	_klaar("Employee", "zapp_filiaal")


def _vestiging_als_link() -> None:
	"""Het filiaal op project, offerte en afdeling was een keuzelijst; nu een link naar `Branch`. De kolom blijft
	dezelfde tekst; eerst bestaat elke vestiging, dan wordt het veld een link. Frappe staat die wissel bij het
	bijwerken van een veld niet toe, vandaar rechtstreeks."""
	for doctype in VESTIGING:
		naam = frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": "xyz_vestiging", "fieldtype": "Select"}, "name")
		if not naam:
			continue
		for waarde in frappe.db.sql_list(f"select distinct xyz_vestiging from `tab{doctype}` where coalesce(xyz_vestiging, '') != ''"):
			_vestiging(waarde)
		frappe.db.set_value("Custom Field", naam, {"fieldtype": "Link", "options": "Branch"}, update_modified=False)
		frappe.clear_cache(doctype=doctype)


def _adres_project(aanwezig) -> None:
	"""Het werkadres van Z (losse velden) wordt een adres van ERPNext, gekoppeld aan het project."""
	for r in _waarden("Project", ADRES_PROJECT, aanwezig):
		if frappe.db.get_value("Project", r.name, "xyz_adres"):
			continue
		straat = " ".join(filter(None, [r.get("zapp_straatnaam"), r.get("zapp_huisnummer")])) or r.get("zapp_werkadres")
		_adres(r.name, straat, r.get("zapp_postcode"), r.get("zapp_plaats"), r.get("zapp_land"))
	_klaar("Project", *ADRES_PROJECT)


def _adres(project: str, straat, postcode, plaats, land=None) -> str:
	"""Een adres van ERPNext bij het project, vastgelegd in `xyz_adres`."""
	adres = frappe.get_doc({
		"doctype": "Address", "address_title": project, "address_type": "Other", "address_line1": (straat or project)[:240],
		"pincode": postcode, "city": plaats or "-", "country": _land(land),
		"links": [{"link_doctype": "Project", "link_name": project}],
	}).insert(ignore_permissions=True)
	frappe.db.set_value("Project", project, "xyz_adres", adres.name, update_modified=False)
	return adres.name


def _land(waarde) -> str:
	return waarde if waarde and frappe.db.exists("Country", waarde) else "Netherlands"


def _contact_project(aanwezig) -> None:
	"""De contactpersoon van Z op het project wordt een contact van ERPNext, gekoppeld aan project en klant."""
	for r in _waarden("Project", CONTACT_PROJECT, aanwezig):
		klant = frappe.db.get_value("Project", r.name, "customer")
		contact = _contact(r.get("zapp_voornaam_contactpersoon"), r.get("zapp_achternaam_contactpersoon"), r.get("zapp_email_contactpersoon"), None, None,
			[("Project", r.name), *([("Customer", klant)] if klant else [])])
		if not frappe.db.get_value("Project", r.name, "xyz_contactpersoon"):
			frappe.db.set_value("Project", r.name, "xyz_contactpersoon", contact, update_modified=False)
	_klaar("Project", *CONTACT_PROJECT)


def _contact(voornaam, achternaam, email, telefoon, mobiel, links) -> str:
	if email and (bestaand := frappe.db.get_value("Contact Email", {"email_id": email}, "parent")):
		doc = frappe.get_doc("Contact", bestaand)
	else:
		doc = frappe.get_doc({"doctype": "Contact", "first_name": voornaam or (email or "Contact").split("@")[0], "last_name": achternaam})
		if email:
			doc.append("email_ids", {"email_id": email, "is_primary": 1})
		if telefoon:
			doc.append("phone_nos", {"phone": telefoon, "is_primary_phone": 1})
		if mobiel:
			doc.append("phone_nos", {"phone": mobiel, "is_primary_mobile_no": 1})
	for soort, naam in links:
		if not any(l.link_doctype == soort and l.link_name == naam for l in doc.links):
			doc.append("links", {"link_doctype": soort, "link_name": naam})
	doc.save(ignore_permissions=True)
	return doc.name


def _relaties(aanwezig) -> None:
	"""Klant en leverancier: e-mail en telefoon als contact, het IBAN als bankrekening, de vervaltijd als
	betaalvoorwaarde."""
	for doctype, veld_contact in (("Customer", "customer_primary_contact"), ("Supplier", "supplier_primary_contact")):
		for r in _waarden(doctype, CONTACT_RELATIE, aanwezig):
			contact = _contact(None, None, r.get("zapp_email"), r.get("zapp_telefoon"), r.get("zapp_mobiel"), [(doctype, r.name)])
			if not frappe.db.get_value(doctype, r.name, veld_contact):
				frappe.db.set_value(doctype, r.name, veld_contact, contact, update_modified=False)
		for r in _waarden(doctype, ["zapp_iban"], aanwezig):
			_bankrekening(doctype, r.name, r.zapp_iban)
		for r in _waarden(doctype, ["zapp_vervaltijd"], aanwezig):
			if not frappe.db.get_value(doctype, r.name, "payment_terms"):
				frappe.db.set_value(doctype, r.name, "payment_terms", _betaalvoorwaarde(cint(r.zapp_vervaltijd)), update_modified=False)
		_klaar(doctype, *CONTACT_RELATIE, "zapp_iban", "zapp_vervaltijd")


def _bankrekening(doctype: str, naam: str, iban: str) -> None:
	"""Het IBAN van een relatie als bankrekening van ERPNext; een rekening die er al is, blijft."""
	from openaec_bouw import bedrijfsinstellingen

	iban = iban.replace(" ", "").upper()
	if frappe.db.exists("Bank Account", {"iban": iban, "party_type": doctype, "party": naam}):
		return
	bank = bedrijfsinstellingen.BANKEN.get(iban[4:8], iban[4:8] or "Bank")
	if not frappe.db.exists("Bank", bank):
		frappe.get_doc({"doctype": "Bank", "bank_name": bank}).insert(ignore_permissions=True)
	frappe.get_doc({"doctype": "Bank Account", "account_name": naam[:100], "bank": bank, "iban": iban,
		"party_type": doctype, "party": naam, "is_default": 1}).insert(ignore_permissions=True)


def _betaalvoorwaarde(dagen: int) -> str:
	naam = f"{dagen} dagen"
	regel = {"invoice_portion": 100, "due_date_based_on": "Day(s) after invoice date", "credit_days": dagen}
	if not frappe.db.exists("Payment Term", naam):
		frappe.get_doc({"doctype": "Payment Term", "payment_term_name": naam, **regel}).insert(ignore_permissions=True)
	if not frappe.db.exists("Payment Terms Template", naam):
		frappe.get_doc({"doctype": "Payment Terms Template", "template_name": naam, "terms": [{"payment_term": naam, **regel}]}).insert(ignore_permissions=True)
	return naam


def _medewerkers(aanwezig) -> None:
	"""Medewerker: adres, inhuur, werkweek en tarieven naar Frappe HR, ERPNext en het arbeidscontract."""
	for r in _waarden("Employee", ["zapp_adres", "zapp_postcode", "zapp_plaats"], aanwezig):
		if not frappe.db.get_value("Employee", r.name, "current_address"):
			tekst = "\n".join(filter(None, [r.get("zapp_adres"), " ".join(filter(None, [r.get("zapp_postcode"), r.get("zapp_plaats")]))]))
			frappe.db.set_value("Employee", r.name, "current_address", tekst, update_modified=False)
	for r in _waarden("Employee", ["zapp_extern", "zapp_bedrijfsnaam"], aanwezig):
		if cint(r.get("zapp_extern")) and frappe.db.exists("Employment Type", "Inhuur (zzp of uitzend)"):
			frappe.db.set_value("Employee", r.name, "employment_type", "Inhuur (zzp of uitzend)", update_modified=False)
		if r.get("zapp_bedrijfsnaam"):
			_opmerking("Employee", r.name, f"Ingehuurd via {r.zapp_bedrijfsnaam} (uit Z). Leg dit vast in het arbeidscontract met soort Inhuur.")
	for r in _waarden("Employee", list(WERKWEEK), aanwezig):
		uren = {dag: flt(r.get(v)) for v, dag in WERKWEEK.items()}
		contract = frappe.db.get_value("Employee", r.name, "xyz_huidig_contract")
		if not (contract and _werkpatroon(contract, uren)):
			_opmerking("Employee", r.name, "Werkweek uit Z: " + ", ".join(f"{d} {u:g}" for d, u in uren.items() if u))
	alle = [v for paar in TARIEVEN.values() for v in paar] + ["zapp_kostprijs_uurtarief", "zapp_verkoop_uurtarief"]
	for r in _waarden("Employee", alle, aanwezig):
		for soort, (kp, vp) in TARIEVEN.items():
			kost = flt(r.get(kp)) or (flt(r.get("zapp_kostprijs_uurtarief")) if soort == "Werk" else 0)
			verkoop = flt(r.get(vp)) or (flt(r.get("zapp_verkoop_uurtarief")) if soort == "Werk" else 0)
			if kost or verkoop:
				_tarief(r.name, soort, kost, verkoop)
	_klaar("Employee", "zapp_adres", "zapp_postcode", "zapp_plaats", "zapp_extern", "zapp_bedrijfsnaam", *WERKWEEK, *alle)


def _werkpatroon(contract: str, uren: dict) -> bool:
	doc = frappe.get_doc("Arbeidscontract", contract)
	if not doc.meta.has_field("werkpatroon") or doc.get("werkpatroon"):
		return bool(doc.get("werkpatroon"))
	doc.set("werkpatroon", [{"weekdag": d, "uren": u} for d, u in uren.items()])
	doc.save(ignore_permissions=True)
	return True


def _tarief(medewerker: str, soort: str, kost: float, verkoop: float) -> None:
	"""Een tarief per medewerker en uursoort is `Activity Cost` van ERPNext."""
	if not frappe.db.exists("Activity Type", soort):
		frappe.get_doc({"doctype": "Activity Type", "activity_type": soort}).insert(ignore_permissions=True)
	if frappe.db.exists("Activity Cost", {"employee": medewerker, "activity_type": soort}):
		return
	frappe.get_doc({"doctype": "Activity Cost", "employee": medewerker, "activity_type": soort, "costing_rate": kost, "billing_rate": verkoop}).insert(ignore_permissions=True)


def _opmerking(doctype: str, naam: str, tekst: str) -> None:
	frappe.get_doc(doctype, naam).add_comment("Comment", tekst)
