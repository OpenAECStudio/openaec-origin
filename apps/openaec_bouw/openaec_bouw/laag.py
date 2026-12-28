"""De laag van Origin op ERPNext. Ontwerp: `docs/y-en-z-in-xyz.md`, de velden per geval: `docs/velden-harmonisatie.md`.

Eronder ligt ERPNext zoals het is, met Frappe HR: wat ERPNext al kent (een referentie van de klant op de factuur,
het bedrijf van een postvak, een bankrekening, een betaalvoorwaarde), gebruikt Origin zoals ERPNext het
heeft. Daarbovenop legt Origin één laag:

- **eigen doctypes** in de module van Origin (Vergaderverslag, Borgingsplan, Bedrijfsinstellingen), zonder voorvoegsel;
- **eigen velden op standaard-doctypes**, allemaal met het voorvoegsel `xyz_`, zodat te zien is wat van Origin is en een
  nieuw veld van ERPNext nooit botst;
- **instellingen** (parameters) per bedrijf in Bedrijfsinstellingen, niet als velden op het bedrijf.

De velden staan per onderdeel in code (`VELDEN` in het onderdeel, `velden()` hier verzamelt ze); geen fixtures.
`zet_om` brengt een omgeving van vóór de laag erheen: hernoemen zonder te kopiëren, naar het standaardveld, of naar
Bedrijfsinstellingen. Het draait bij elke migratie als eerste, en doet niets meer als alles al omgezet is.
"""

import json
import os

import frappe

VOORVOEGSEL = "xyz_"

# (doctype, oude naam, nieuwe naam). Hernoemen houdt de kolom met de gegevens; er wordt niets gekopieerd.
HERNOEMD = [
	# X: velden die er zonder voorvoegsel op stonden.
	("Account", "rgs_code", "xyz_rgs_code"),
	("Sales Taxes and Charges Template", "btw_code", "xyz_btw_code"),
	("Purchase Taxes and Charges Template", "btw_code", "xyz_btw_code"),
	("Company", "kvk_nummer", "xyz_kvk_nummer"),
	("Company", "g_rekening", "xyz_g_rekening"),
	("Supplier", "g_rekening_iban", "xyz_g_rekening_iban"),
	("Supplier", "g_percentage", "xyz_g_percentage"),
	("Purchase Invoice", "g_bedrag", "xyz_g_bedrag"),
	("Purchase Invoice", "sepa_bestand", "xyz_sepa_bestand"),
	("Sales Invoice", "g_bedrag", "xyz_g_bedrag"),
	("Project", "aanneemsom", "xyz_aanneemsom"),
	("Item", "keurmerk", "xyz_keurmerk"),
	("Batch", "herkomst_land", "xyz_herkomst_land"),
	("Batch", "herkomst_gebied", "xyz_herkomst_gebied"),
	("Task", "zichtbaar_voor_klant", "xyz_zichtbaar_voor_klant"),
	("Leave Type", "in_uren", "xyz_in_uren"),
	("Leave Type", "negatief_in_uren", "xyz_negatief_in_uren"),
	("Leave Application", "uren", "xyz_uren"),
	("Employee", "huidig_contract", "xyz_huidig_contract"),
	("Employee", "cao", "xyz_cao"),
	("Employee", "bsn", "xyz_bsn"),
	("Warehouse", "bouw_project", "xyz_project"),
	("Warehouse", "bouw_standaardvoorraad", "xyz_standaardvoorraad"),
	("Stock Entry", "bouw_uit_scanner", "xyz_uit_scanner"),
	("Stock Entry", "bouw_scanner_melding", "xyz_scanner_melding"),
	# Y: de velden van `y_next/setup/custom_fields.json`.
	("Project", "custom_customer_reference", "xyz_klantreferentie"),
	("Project", "custom_project_manager", "xyz_projectleider"),
	("Project", "custom_project_manager_company", "xyz_projectleider_bedrijf"),
	("Project", "custom_address", "xyz_adres"),
	("Task", "custom_billing_type", "xyz_facturering"),
	("Task", "custom_project_manager", "xyz_projectleider"),
	("Timesheet Detail", "custom_subject", "xyz_onderwerp"),
	("Timesheet Detail", "custom_is_billed", "xyz_gefactureerd"),
	("Timesheet Detail", "custom_project_manager", "xyz_projectleider"),
	("Timesheet Detail", "custom_project_manager_company", "xyz_projectleider_bedrijf"),
	("Sales Invoice", "custom_date_paid", "xyz_betaaldatum"),
	("Quotation", "custom_description", "xyz_omschrijving"),
	("Sales Order", "custom_description", "xyz_omschrijving"),
	("Company", "disabled", "xyz_inactief"),
	("Travel Request", "custom_from_date", "xyz_van"),
	("Travel Request", "custom_to_date", "xyz_tot"),
	("Travel Request", "custom_total_distance", "xyz_afstand_totaal"),
	("Travel Itinerary", "custom_distance", "xyz_afstand"),
	("Travel Itinerary", "custom_travel_type", "xyz_soort_reis"),
	("Travel Itinerary", "custom_travel_cost", "xyz_reiskosten"),
	("Travel Itinerary", "custom_journey_type", "xyz_soort_rit"),
	("Communication", "custom_y_koppeling_doctype", "xyz_koppeling_doctype"),
	("Communication", "custom_y_koppeling_naam", "xyz_koppeling_naam"),
]

# (doctype, oud veld, standaardveld): de waarde gaat naar het veld dat ERPNext zelf heeft, als dat nog leeg is.
NAAR_STANDAARD = [
	("Sales Invoice", "custom_customer_reference", "po_no"),
	("Email Account", "custom_company", "company"),
]

# Oud veld op Company → veld in Bedrijfsinstellingen.
NAAR_BEDRIJFSINSTELLINGEN = {
	"custom_trade_name": "handelsnaam",
	"custom_signature_greeting": "groet",
	"custom_linkedin_url": "linkedin",
	"custom_brand_color_dark": "huisstijl_tekstkleur",
	"custom_brand_color_accent": "huisstijl_kleur",
}

# Opmaak zonder gegevens die met de velden hierboven meegaat.
VERVALT = [("Company", "custom_signature_section"), ("Company", "custom_signature_column")]


def per_onderdeel() -> dict:
	"""De velden die Origin op standaard-doctypes zet, per onderdeel en doctype."""
	from openaec_bouw import afdelingen, boekhouding, btw_verlegd, functiehuis, goedkeuring, handel, incasso, inhoudingen, inkoopgoedkeuring, iso9001, juridisch, kam, kam_systeem, nazorg, onderaanneming, peppol, personeel, portaal, scherm_y, uren, vastgoed, voorboeken, voorraad, werving, woning, z_naar_model

	return {
		"afdelingen": afdelingen.VELDEN,
		"boekhouding": boekhouding._velden(),
		"btw_verlegd": btw_verlegd.VELDEN,
		"functiehuis": functiehuis.VELDEN,
		"goedkeuring": goedkeuring.VELDEN,
		"handel": handel.VELDEN,
		"incasso": incasso.VELDEN,
		"inhoudingen": inhoudingen.VELDEN,
		"inkoopgoedkeuring": inkoopgoedkeuring.VELDEN,
		"iso9001": iso9001.VELDEN,
		"juridisch": juridisch.VELDEN,
		"kam": kam.VELDEN,
		"kam_systeem": kam_systeem.VELDEN,
		"nazorg": nazorg.VELDEN,
		"onderaanneming": onderaanneming.VELDEN,
		"peppol": peppol.VELDEN,
		"personeel": personeel.VELDEN,
		"portaal": portaal.VELDEN,
		"scherm_y": scherm_y.VELDEN,
		"uren": uren.VELDEN,
		"vastgoed": vastgoed.VELDEN,
		"voorboeken": voorboeken.VELDEN,
		"voorraad": voorraad.VELDEN,
		"werving": werving.VELDEN,
		"woning": woning.VELDEN,
		"z": z_naar_model.velden(),
	}


def velden() -> dict:
	"""Alle velden die Origin op standaard-doctypes zet, per doctype."""
	uit: dict[str, list] = {}
	for bron in per_onderdeel().values():
		for doctype, rijen in bron.items():
			uit.setdefault(doctype, []).extend(rijen)
	return uit


def zonder_voorvoegsel() -> list[str]:
	"""Velden van Origin zonder het voorvoegsel; hoort leeg te zijn."""
	return [f"{dt}.{v['fieldname']}" for dt, rijen in velden().items() for v in rijen if not v["fieldname"].startswith(VOORVOEGSEL)]


JSON = os.path.join(os.path.dirname(__file__), "data", "laag.json")


def als_json() -> str:
	"""De velden per onderdeel als JSON, voor wie ze zonder Python zet (de publicatieroute van het scherm van Y)."""
	return json.dumps(per_onderdeel(), indent=1, ensure_ascii=False, sort_keys=True) + "\n"


def schrijf_json() -> None:
	with open(JSON, "w", encoding="utf-8") as f:
		f.write(als_json())


def na_migratie() -> None:
	zet_om()


# --- omzetten --------------------------------------------------------------------------------------------------


def zet_om() -> None:
	"""Brengt de oude velden van X en Y naar de laag. Doet niets voor wat al omgezet is of niet bestaat."""
	for doctype, oud, nieuw in HERNOEMD:
		hernoem(doctype, oud, nieuw)
	_location_hernoemen()
	for doctype, oud, standaard in NAAR_STANDAARD:
		naar_standaard(doctype, oud, standaard)
	naar_bedrijfsinstellingen()
	for doctype, oud in VERVALT:
		weg(doctype, oud)


def _location_hernoemen() -> None:
	from openaec_bouw.vastgoed import PLEK

	for kort, lang in PLEK.items():
		hernoem("Location", kort, lang)


def zorg_voor(doctype: str, veld: str) -> bool:
	"""Zet één veld van de laag neer als het er nog niet is (een onderdeel maakt het anders pas later in de migratie)."""
	if kolom(doctype, veld):
		return True
	definitie = next((v for v in velden().get(doctype, []) if v["fieldname"] == veld), None)
	if not definitie or not frappe.db.exists("DocType", doctype):
		return False
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({doctype: [definitie]}, update=True)
	return kolom(doctype, veld)


def kolom(doctype: str, veld: str) -> bool:
	"""Of de kolom er nu staat, vers uit de database: een eerdere poging kan haar al hernoemd hebben (DDL is meteen
	vast) zonder dat het veld meeging, en de kolommen in de cache van Frappe lopen dan achter."""
	return bool(frappe.db.sql(
		"select 1 from information_schema.columns where table_schema = database() and table_name = %s and column_name = %s",
		(f"tab{doctype}", veld),
	))


def _eigen_veld(doctype: str, veld: str):
	return frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": veld}, ["name", "fieldtype", "options"], as_dict=True)


def hernoem(doctype: str, oud: str, nieuw: str) -> bool:
	"""Hernoemt een eigen veld met zijn kolom, zodat de gegevens blijven staan. Staat het nieuwe veld er al (een
	onderdeel maakte het eerder), dan gaan de waarden over waar het nieuwe leeg is en verdwijnt het oude."""
	veld = _eigen_veld(doctype, oud)
	if not veld:
		return False
	if _eigen_veld(doctype, nieuw):
		naar_standaard(doctype, oud, nieuw)
		return True
	if kolom(doctype, oud) and not kolom(doctype, nieuw):
		frappe.db.rename_column(doctype, oud, nieuw)
	# Van Origin voortaan: de fixture van de oude app neemt het niet meer mee.
	frappe.db.set_value("Custom Field", veld.name, {"fieldname": nieuw, "module": "OpenAEC Bouw"}, update_modified=False)
	# De naam volgt het veld (`<doctype>-<veld>`). Niets verwijst naar de naam van een Custom Field, dus een gewone
	# update; rename_doc zou alle dynamische links nalopen met de meta van vóór het hernoemen.
	if frappe.db.exists("Custom Field", f"{doctype}-{oud}") and not frappe.db.exists("Custom Field", f"{doctype}-{nieuw}"):
		frappe.db.sql("update `tabCustom Field` set name = %s where name = %s", (f"{doctype}-{nieuw}", f"{doctype}-{oud}"))
	frappe.db.commit()  # samen met de kolom vast, zodat veld en kolom niet uit elkaar lopen
	_verwijzingen(doctype, oud, nieuw, veld)
	frappe.clear_cache(doctype=doctype)
	return True


def _verwijzingen(doctype: str, oud: str, nieuw: str, veld) -> None:
	"""Wat naar het oude veld wijst: de volgorde van andere velden, eigenschappen, een dynamische koppeling en de rijen van een tabel."""
	for naam in frappe.get_all("Custom Field", filters={"dt": doctype, "insert_after": oud}, pluck="name"):
		frappe.db.set_value("Custom Field", naam, "insert_after", nieuw, update_modified=False)
	for naam in frappe.get_all("Property Setter", filters={"doc_type": doctype, "field_name": oud}, pluck="name"):
		frappe.db.set_value("Property Setter", naam, "field_name", nieuw, update_modified=False)
	# Een dynamische koppeling noemt in `options` het veld met de soort; die naam verandert mee.
	for naam in frappe.get_all("Custom Field", filters={"dt": doctype, "fieldtype": "Dynamic Link", "options": oud}, pluck="name"):
		frappe.db.set_value("Custom Field", naam, "options", nieuw, update_modified=False)
	if veld.fieldtype in ("Table", "Table MultiSelect") and veld.options:
		kind = frappe.qb.DocType(veld.options)
		frappe.qb.update(kind).set(kind.parentfield, nieuw).where((kind.parenttype == doctype) & (kind.parentfield == oud)).run()


def naar_standaard(doctype: str, oud: str, standaard: str) -> bool:
	"""Zet de waarde van een oud veld in een ander veld, waar dat nog leeg is, en haalt het oude veld weg."""
	if not _eigen_veld(doctype, oud):
		return False
	if kolom(doctype, oud) and kolom(doctype, standaard):
		# Als tekst vergelijken: dan is leeg voor elk soort veld hetzelfde (niets, "" of 0).
		frappe.db.sql(
			f"""update `tab{doctype}` set `{standaard}` = `{oud}`
			where coalesce(cast(`{standaard}` as char), '') in ('', '0') and coalesce(cast(`{oud}` as char), '') not in ('', '0')"""
		)
	weg(doctype, oud)
	return True


def naar_bedrijfsinstellingen() -> None:
	"""De huisstijl van de e-mailhandtekening van Y: van het bedrijf naar Bedrijfsinstellingen."""
	oud = [v for v in NAAR_BEDRIJFSINSTELLINGEN if frappe.db.has_column("Company", v)]
	if not oud:
		return
	from openaec_bouw import bedrijfsinstellingen

	for rij in frappe.db.sql(f"select name, {', '.join(f'`{v}`' for v in oud)} from tabCompany", as_dict=True):
		waarden = {NAAR_BEDRIJFSINSTELLINGEN[v]: rij[v] for v in oud if rij[v]}
		if not waarden:
			continue
		doc = bedrijfsinstellingen.voor(rij.name)
		for veld, waarde in waarden.items():
			if not doc.get(veld):
				doc.set(veld, waarde)
		doc.save(ignore_permissions=True)
	for veld in oud:
		weg("Company", veld)


def verwijder_veld(doctype: str, veld: str) -> None:
	"""Het Custom Field-record weg, met wat er aan instellingen op het veld stond. Rechtstreeks en niet met
	`delete_doc`: dat zet per veld een achtergrondtaak in de rij, en een omgeving met honderden oude velden loopt dan
	tegen de grens van de wachtrij aan ("Too many queued background jobs")."""
	frappe.db.delete("Property Setter", {"doc_type": doctype, "field_name": veld})
	frappe.db.delete("Custom Field", {"dt": doctype, "fieldname": veld})


def weg(doctype: str, veld: str) -> None:
	"""Haalt een eigen veld weg, met zijn kolom."""
	verwijder_veld(doctype, veld)
	if kolom(doctype, veld):
		frappe.db.commit()
		frappe.db.sql_ddl(f"alter table `tab{doctype}` drop column `{veld}`")
	frappe.clear_cache(doctype=doctype)
