"""Garantie en nazorg: na de oplevering een gebrek melden, per woning de termijnen, en de melding volgen tot zij af is.

Een melding is een gewone **Issue** van ERPNext, met de woning erbij (`xyz_bouwnummer`), de plek in de woning, wie
meldde en hoe (door het bedrijf, in het portaal of via de meldlink). Wie nazorg doet, werkt in het rapport
**Nazorgmeldingen** (`overzicht`, `melding`): de meldingen bij de woningen die hij mag zien, met doorzetten en
oplossen. Dat vraagt geen rechten op de Issues van ERPNext: de rechten van de woning (het bouwnummer) bepalen wat
iemand ziet, zodat de klantenservice van het bedrijf niet voor de hele kopersbegeleiding open hoeft. Wie de rol
Support Team heeft, kan een melding ook als Issue openen; het overzicht per woning staat op het bouwnummer.

- **Termijnen** (`termijnen`): de onderhoudstermijn van de woning uit de getekende oplevering (`oplevering.py`), de
  **garantietermijnen** van het project (doctype Garantietermijn: het onderdeel, het aantal maanden vanaf de
  oplevering en wie de garantie geeft) en de garantie van de installaties op de plek van de woning (`garantie_tot` op
  het gebouwelement). Een melding krijgt bij het aanmaken waar zij onder valt: de onderhoudstermijn, een
  garantietermijn, of buiten de termijnen. Dat is een aanwijzing uit de datums, geen oordeel over het gebrek.
- **Melden in het portaal** (`portaal_meld`): de koper die is ingelogd, meldt bij zijn eigen woning en ziet daar zijn
  meldingen terug.
- **Melden zonder account** (`maak_meldlink`, `meld`): per woning een link met een niet te raden sleutel, ook als
  QR-code. Van de sleutel wordt alleen de hash bewaard: de link is alleen bij het maken te zien, en een nieuwe link
  maakt de oude ongeldig. Wie de link heeft, kan alleen een melding aanmaken: de pagina toont niets van de woning en
  geeft niets terug. Het aantal meldingen per woning per dag en het aantal open meldingen zijn begrensd, en per
  adres op het internet geldt een grens per uur.
- **Doorzetten** (`zet_door`): de melding gaat naar een onderaannemer met een datum waarop het hersteld moet zijn,
  desgewenst met een e-mail aan de onderaannemer. `los_op` legt de oplossing vast; sluiten doet het bedrijf in de
  Issue zelf.
"""

import hashlib
import secrets

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import add_days, add_months, cint, date_diff, escape_html, formatdate, get_url, getdate, now_datetime, today, validate_email_address

from openaec_bouw import kopers

SOORT = "Nazorg"  # de Issue Type van een melding
OPEN = ("Open", "Replied", "On Hold")
AF = ("Resolved", "Closed")
BEHEER = kopers.BEGELEIDEN | {"Support Team", "Projects User"}
MAX_PER_DAG = 5  # meldingen via de meldlink per woning per dag
MAX_OPEN = 25  # open meldingen per woning
MAX_TEKST = 2000
TOEGESTAAN = {"image/jpeg", "image/png", "image/webp", "image/heic", "application/pdf"}
MAX_BESTAND = 8 * 1024 * 1024

VELDEN = {
	"Issue": [
		{"fieldname": "xyz_sectie_nazorg", "fieldtype": "Section Break", "label": "Garantie en nazorg", "insert_after": "issue_type", "collapsible": 1, "collapsible_depends_on": "xyz_bouwnummer"},
		{"fieldname": "xyz_bouwnummer", "fieldtype": "Link", "label": "Bouwnummer", "insert_after": "xyz_sectie_nazorg", "options": "Bouwnummer", "in_standard_filter": 1, "search_index": 1},
		{"fieldname": "xyz_ruimte", "fieldtype": "Data", "label": "Plek in de woning", "insert_after": "xyz_bouwnummer"},
		{"fieldname": "xyz_termijn", "fieldtype": "Select", "label": "Valt onder", "insert_after": "xyz_ruimte", "options": "\nOnderhoudstermijn\nGarantietermijn\nBuiten de termijnen\nNog niet opgeleverd", "read_only": 1,
		 "description": "Uit de datum van de oplevering en de termijnen van het project, op de dag van de melding."},
		{"fieldname": "xyz_melder", "fieldtype": "Data", "label": "Naam van de melder", "insert_after": "xyz_termijn"},
		{"fieldname": "xyz_melder_telefoon", "fieldtype": "Data", "label": "Telefoon van de melder", "insert_after": "xyz_melder"},
		{"fieldname": "xyz_kolom_nazorg", "fieldtype": "Column Break", "insert_after": "xyz_melder_telefoon"},
		{"fieldname": "xyz_bron", "fieldtype": "Select", "label": "Gemeld via", "insert_after": "xyz_kolom_nazorg", "options": "\nBedrijf\nPortaal\nMeldlink", "read_only": 1},
		{"fieldname": "xyz_onderaannemer", "fieldtype": "Link", "label": "Doorgezet naar", "insert_after": "xyz_bron", "options": "Supplier"},
		{"fieldname": "xyz_doorgezet_op", "fieldtype": "Date", "label": "Doorgezet op", "insert_after": "xyz_onderaannemer", "read_only": 1},
		{"fieldname": "xyz_herstel_voor", "fieldtype": "Date", "label": "Herstel vóór", "insert_after": "xyz_doorgezet_op"},
	]
}


def na_migratie() -> None:
	if "erpnext" not in frappe.get_installed_apps():
		return
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(VELDEN, update=True)
	if frappe.db.exists("DocType", "Issue Type") and not frappe.db.exists("Issue Type", SOORT):
		frappe.get_doc({"doctype": "Issue Type", "__newname": SOORT, "description": "Een gebrek dat na de oplevering is gemeld."}).insert(ignore_permissions=True)


def _vereis() -> None:
	if frappe.session.user == "Guest" or not BEHEER & set(frappe.get_roles()):
		frappe.throw(_("Je mag dit niet in de nazorg."), frappe.PermissionError)


# --- de termijnen -----------------------------------------------------------------------------------------------


def reken_termijn(doc) -> None:
	"""Garantietermijn (validate)."""
	if cint(doc.maanden) <= 0:
		frappe.throw(_("Een garantietermijn duurt minstens een maand"))
	if doc.garantiegever == "Eigen bedrijf":
		doc.onderaannemer = None


def _woning(bouwnummer: str) -> frappe._dict:
	return frappe.db.get_value("Bouwnummer", bouwnummer, ["name", "nummer", "project", "koper", "adres", "locatie", "kopersbegeleider", "opgeleverd_op", "onderhoudstermijn_tot", "nazorg_link_op"], as_dict=True)


def termijnen(bouwnummer: str, op=None) -> list[dict]:
	"""De termijnen van een woning op een dag: de onderhoudstermijn, de garantietermijnen van het project vanaf de
	oplevering, en de garantie van de installaties op de plek van de woning. Leeg zolang de woning niet is opgeleverd
	(de installaties met een eigen datum staan er dan wel)."""
	dag, bn = getdate(op or today()), _woning(bouwnummer)
	uit = []

	def rij(soort, onderdeel, tot, garantiegever=None, onderaannemer=None, element=None):
		tot = getdate(tot)
		uit.append({"soort": soort, "onderdeel": onderdeel, "tot": tot, "lopend": tot >= dag, "dagen": date_diff(tot, dag), "garantiegever": garantiegever, "onderaannemer": onderaannemer, "element": element})

	if bn.opgeleverd_op:
		if bn.onderhoudstermijn_tot:
			rij("Onderhoudstermijn", _("Onderhoudstermijn"), bn.onderhoudstermijn_tot, "Eigen bedrijf")
		for g in frappe.get_all("Garantietermijn", filters={"project": bn.project}, fields=["onderdeel", "maanden", "garantiegever", "onderaannemer"], order_by="maanden asc, onderdeel asc"):
			rij("Garantietermijn", g.onderdeel, add_days(add_months(getdate(bn.opgeleverd_op), cint(g.maanden)), -1), g.garantiegever, g.onderaannemer)
	if bn.locatie:
		for e in frappe.get_all("Gebouwelement", filters={"locatie": bn.locatie, "garantie_tot": ("is", "set")}, fields=["name", "naam", "garantie_tot"], order_by="garantie_tot asc", limit=100):
			rij("Installatie", e.naam, e.garantie_tot, "Fabrikant", element=e.name)
	return uit


def valt_onder(bouwnummer: str, op=None) -> str:
	"""Waar een melding op deze dag onder valt, uit de datums alleen."""
	if not frappe.db.get_value("Bouwnummer", bouwnummer, "opgeleverd_op"):
		return "Nog niet opgeleverd"
	lopend = {t["soort"] for t in termijnen(bouwnummer, op) if t["lopend"]}
	return "Onderhoudstermijn" if "Onderhoudstermijn" in lopend else "Garantietermijn" if lopend else "Buiten de termijnen"


# --- de melding -------------------------------------------------------------------------------------------------


def issue(doc, method=None) -> None:
	"""Issue (validate): een melding bij een woning krijgt het project, de koper en waar zij onder valt; doorzetten
	zet de datum."""
	if not doc.meta.has_field("xyz_bouwnummer") or not doc.get("xyz_bouwnummer"):
		return
	if doc.is_new() or doc.has_value_changed("xyz_bouwnummer"):
		bn = _woning(doc.xyz_bouwnummer)
		doc.project = bn.project
		doc.customer = doc.customer or bn.koper
		doc.company = doc.company or frappe.db.get_value("Project", bn.project, "company")
		doc.xyz_termijn = valt_onder(doc.xyz_bouwnummer, doc.opening_date)
		doc.xyz_bron = doc.xyz_bron or "Bedrijf"
		if not doc.issue_type and frappe.db.exists("Issue Type", SOORT):
			doc.issue_type = SOORT
	if doc.xyz_onderaannemer:
		doc.xyz_doorgezet_op = doc.xyz_doorgezet_op or today()
	else:
		doc.xyz_doorgezet_op = doc.xyz_herstel_voor = None


def _stand(m) -> str:
	return "Opgelost" if m.status in AF else "Doorgezet" if m.xyz_onderaannemer else "Nieuw"


def meldingen(bouwnummer: str) -> list[frappe._dict]:
	"""De meldingen van een woning, de nieuwste eerst, met de stand: Nieuw, Doorgezet of Opgelost."""
	if not frappe.db.has_column("Issue", "xyz_bouwnummer"):
		return []
	rijen = frappe.get_all(
		"Issue", filters={"xyz_bouwnummer": bouwnummer},
		fields=["name", "subject", "status", "opening_date", "xyz_ruimte", "xyz_termijn", "xyz_bron", "xyz_onderaannemer", "xyz_doorgezet_op", "xyz_herstel_voor"], order_by="creation desc", limit=200,
	)
	for m in rijen:
		m.stand = _stand(m)
		m.te_laat = m.stand == "Doorgezet" and bool(m.xyz_herstel_voor) and getdate(m.xyz_herstel_voor) < getdate(today())
	return rijen


def _maak(bn: frappe._dict, omschrijving: str, bron: str, ruimte: str | None = None, melder: str | None = None, telefoon: str | None = None, email: str | None = None):
	tekst = " ".join((omschrijving or "").split())
	if len(tekst) < 5:
		frappe.throw(_("Beschrijf wat er aan de hand is."))
	if frappe.db.count("Issue", {"xyz_bouwnummer": bn.name, "status": ("in", OPEN)}) >= MAX_OPEN:
		frappe.throw(_("Er staan voor deze woning al veel meldingen open. Neem contact op met het bedrijf."))
	alineas = "".join(f"<p>{escape_html(regel.strip())}</p>" for regel in (omschrijving or "")[:MAX_TEKST].splitlines() if regel.strip())
	doc = frappe.get_doc(
		{
			"doctype": "Issue",
			"subject": tekst[:120],
			"description": alineas,
			"xyz_bouwnummer": bn.name,
			"xyz_ruimte": (ruimte or "").strip()[:140] or None,
			"xyz_melder": (melder or "").strip()[:140] or None,
			"xyz_melder_telefoon": (telefoon or "").strip()[:40] or None,
			"xyz_bron": bron,
			# Zonder adres vult ERPNext de gebruiker in; een gast is geen adres.
			"raised_by": email or None,
		}
	)
	doc.insert(ignore_permissions=True)
	for gebruiker in {bn.kopersbegeleider} - {None, frappe.session.user}:
		frappe.get_doc({"doctype": "Notification Log", "for_user": gebruiker, "type": "Alert", "document_type": "Issue", "document_name": doc.name,
			"subject": _("Melding bij bouwnummer {0}: {1}").format(bn.nummer, doc.subject)[:250]}).insert(ignore_permissions=True)
	return doc


@frappe.whitelist(methods=["POST"])
def meld_bij_woning(bouwnummer: str, omschrijving: str, ruimte: str | None = None, melder: str | None = None, telefoon: str | None = None, email: str | None = None) -> str:
	"""Het bedrijf legt zelf een melding vast (de bewoner belde)."""
	_vereis()
	frappe.has_permission("Bouwnummer", "read", doc=bouwnummer, throw=True)
	bn = _woning(bouwnummer)
	return _maak(bn, omschrijving, "Bedrijf", ruimte, melder, telefoon, validate_email_address(email or "") or None).name


@frappe.whitelist(methods=["POST"])
def portaal_meld(bouwnummer: str, omschrijving: str, ruimte: str | None = None) -> dict:
	"""De koper meldt een gebrek bij zijn eigen woning, in het portaal."""
	from openaec_bouw import woning

	w = woning._wie(bouwnummer)
	doc = _maak(_woning(bouwnummer), omschrijving, "Portaal", ruimte, frappe.utils.get_fullname(frappe.session.user), None, frappe.session.user if w.soort == "klant" else None)
	return {"gemeld": True, "onderwerp": doc.subject}


def voor_portaal(bouwnummer: str) -> dict | None:
	"""Wat de koper in het portaal van de nazorg ziet: de termijnen en zijn meldingen met de stand. `None` zolang de
	woning niet is opgeleverd."""
	bn = _woning(bouwnummer)
	if not bn or not bn.opgeleverd_op:
		return None
	return {
		"opgeleverd_op": bn.opgeleverd_op,
		"termijnen": [{"onderdeel": t["onderdeel"], "tot": t["tot"], "lopend": t["lopend"]} for t in termijnen(bouwnummer)],
		"meldingen": [{"onderwerp": m.subject, "datum": m.opening_date, "stand": m.stand, "ruimte": m.xyz_ruimte} for m in meldingen(bouwnummer)],
	}


# --- melden zonder account --------------------------------------------------------------------------------------


def _hash(sleutel: str) -> str:
	return hashlib.sha256(sleutel.encode()).hexdigest()


@frappe.whitelist(methods=["POST"])
def maak_meldlink(bouwnummer: str) -> dict:
	"""Een link (en QR-code) waarmee de bewoner zonder account een gebrek meldt. De sleutel is alleen nu te zien; een
	nieuwe link maakt de vorige ongeldig."""
	from openaec_bouw import codes

	_vereis()
	frappe.has_permission("Bouwnummer", "write", doc=bouwnummer, throw=True)
	sleutel = secrets.token_urlsafe(32)
	frappe.db.set_value("Bouwnummer", bouwnummer, {"nazorg_sleutel_hash": _hash(sleutel), "nazorg_link_op": now_datetime()}, update_modified=False)
	url = get_url(f"/nazorg/{sleutel}")
	return {"url": url, "qr": codes.qr_svg(url)}


@frappe.whitelist(methods=["POST"])
def trek_meldlink_in(bouwnummer: str) -> dict:
	_vereis()
	frappe.has_permission("Bouwnummer", "write", doc=bouwnummer, throw=True)
	frappe.db.set_value("Bouwnummer", bouwnummer, {"nazorg_sleutel_hash": None, "nazorg_link_op": None}, update_modified=False)
	return {"ingetrokken": True}


def woning_bij_sleutel(sleutel: str | None) -> frappe._dict | None:
	"""De woning bij een geldige meldsleutel, anders `None`."""
	if not sleutel or len(sleutel) < 20 or not frappe.db.has_column("Bouwnummer", "nazorg_sleutel_hash"):
		return None
	naam = frappe.db.get_value("Bouwnummer", {"nazorg_sleutel_hash": _hash(sleutel)}, "name")
	return _woning(naam) if naam else None


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=3600)
def meld(sleutel: str, omschrijving: str, naam: str | None = None, telefoon: str | None = None, email: str | None = None, ruimte: str | None = None, bestandsnaam: str | None = None, inhoud: str | None = None) -> dict:
	"""De bewoner meldt een gebrek met de meldlink van zijn woning: wat er is, waar, wie hij is en eventueel een foto
	(base64, hoogstens 8 MB). Er komt alleen een melding bij; het antwoord zegt niets over de woning."""
	import base64
	import binascii
	import mimetypes

	bn = woning_bij_sleutel(sleutel)
	if not bn:
		raise frappe.PermissionError(_("Deze link is niet geldig"))
	if not (naam or "").strip() or not ((telefoon or "").strip() or (email or "").strip()):
		frappe.throw(_("Vul uw naam in en een telefoonnummer of e-mailadres, zodat we u kunnen bereiken."))
	adres = None
	if (email or "").strip():
		adres = validate_email_address(email.strip())
		if not adres:
			frappe.throw(_("Dit e-mailadres klopt niet."))
	if frappe.db.count("Issue", {"xyz_bouwnummer": bn.name, "xyz_bron": "Meldlink", "creation": (">", add_days(now_datetime(), -1))}) >= MAX_PER_DAG:
		frappe.throw(_("Er zijn vandaag al meerdere meldingen gedaan. Neem voor een nieuwe melding contact op met het bedrijf."))
	data = None
	if inhoud:
		if mimetypes.guess_type(bestandsnaam or "")[0] not in TOEGESTAAN:
			frappe.throw(_("Alleen een foto (jpg, png, webp, heic) of een pdf"))
		try:
			data = base64.b64decode(str(inhoud).split(",", 1)[-1], validate=True)
		except (binascii.Error, ValueError):
			frappe.throw(_("Het bestand is niet te lezen."))
		if len(data) > MAX_BESTAND:
			frappe.throw(_("Het bestand is groter dan 8 MB"))
	doc = _maak(bn, omschrijving, "Meldlink", ruimte, naam, telefoon, adres)
	if data:
		frappe.get_doc({"doctype": "File", "file_name": f"melding-{doc.name}-{frappe.scrub(bestandsnaam)[-40:]}", "attached_to_doctype": "Issue", "attached_to_name": doc.name, "is_private": 1, "content": data}).insert(ignore_permissions=True)
	return {"ontvangen": True}


# --- het bedrijf ------------------------------------------------------------------------------------------------


@frappe.whitelist()
def woning(bouwnummer: str) -> dict:
	"""Voor het bedrijf: de oplevering, de termijnen en de meldingen van één woning."""
	_vereis()
	frappe.has_permission("Bouwnummer", "read", doc=bouwnummer, throw=True)
	bn = _woning(bouwnummer)
	lijst = meldingen(bouwnummer)
	namen = {m.xyz_onderaannemer for m in lijst if m.xyz_onderaannemer} | {t["onderaannemer"] for t in termijnen(bouwnummer) if t["onderaannemer"]}
	leveranciers = dict(frappe.get_all("Supplier", filters={"name": ("in", list(namen) or [""])}, fields=["name", "supplier_name"], as_list=True))
	return {
		"bouwnummer": bn.name,
		"nummer": bn.nummer,
		"opgeleverd_op": bn.opgeleverd_op,
		"onderhoudstermijn_tot": bn.onderhoudstermijn_tot,
		"meldlink_op": bn.nazorg_link_op,
		"termijnen": [{**t, "onderaannemer_naam": leveranciers.get(t["onderaannemer"])} for t in termijnen(bouwnummer)],
		"meldingen": [{**m, "onderaannemer_naam": leveranciers.get(m.xyz_onderaannemer)} for m in lijst],
		"mag_issue": mag_issue(),
		"open": sum(m.stand != "Opgelost" for m in lijst),
		"te_laat": sum(m.te_laat for m in lijst),
	}


def _melding(naam: str):
	_vereis()
	doc = frappe.get_doc("Issue", naam)
	if not doc.get("xyz_bouwnummer"):
		frappe.throw(_("Deze melding hoort niet bij een woning."))
	frappe.has_permission("Bouwnummer", "read", doc=doc.xyz_bouwnummer, throw=True)
	return doc


@frappe.whitelist(methods=["POST"])
def zet_door(melding: str, onderaannemer: str, herstel_voor: str | None = None, stuur: int | str = 0) -> dict:
	"""Zet de melding door naar een onderaannemer, met de datum waarop het hersteld moet zijn. Met `stuur` gaat er een
	e-mail naar het adres van de onderaannemer (alleen de plek, de omschrijving en de datum; niet wie de bewoner is)."""
	doc = _melding(melding)
	if doc.status in AF:
		frappe.throw(_("Deze melding is al opgelost."))
	if not frappe.db.exists("Supplier", onderaannemer):
		frappe.throw(_("Kies de onderaannemer."))
	if herstel_voor and getdate(herstel_voor) < getdate(today()):
		frappe.throw(_("De datum van herstel ligt in het verleden"))
	doc.update({"xyz_onderaannemer": onderaannemer, "xyz_doorgezet_op": today(), "xyz_herstel_voor": herstel_voor or None})
	doc.save(ignore_permissions=True)
	naam = frappe.db.get_value("Supplier", onderaannemer, "supplier_name")
	doc.add_comment("Info", _("Doorgezet naar {0}").format(naam) + (_(", herstel vóór {0}").format(formatdate(herstel_voor)) if herstel_voor else ""))
	gestuurd = False
	adres = frappe.db.get_value("Supplier", onderaannemer, "email_id") if cint(stuur) else None
	if adres:
		bn = _woning(doc.xyz_bouwnummer)
		try:
			frappe.sendmail(
				recipients=[adres],
				subject=_("Herstel gevraagd: {0}").format(doc.subject),
				message="".join(
					f"<p>{escape_html(regel)}</p>"
					for regel in (
						_("Bij bouwnummer {0} ({1}) is na de oplevering het volgende gemeld:").format(bn.nummer, bn.adres or frappe.db.get_value("Project", bn.project, "project_name")),
						f"{doc.subject}" + (f" ({doc.xyz_ruimte})" if doc.xyz_ruimte else ""),
						_("Graag hersteld vóór {0}.").format(formatdate(herstel_voor)) if herstel_voor else _("Laat ons weten wanneer het hersteld wordt."),
					)
				),
				reference_doctype="Issue",
				reference_name=doc.name,
			)
			gestuurd = True
		except frappe.OutgoingEmailError:
			# Geen uitgaande mail op deze omgeving: de melding is wel doorgezet.
			frappe.clear_last_message()
	return {"melding": doc.name, "stand": _stand(doc), "gestuurd": gestuurd}


@frappe.whitelist(methods=["POST"])
def los_op(melding: str, oplossing: str) -> dict:
	"""De melding is opgelost: wat er gedaan is. Sluiten (na het akkoord van de bewoner) doet het bedrijf in de Issue."""
	doc = _melding(melding)
	if not (oplossing or "").strip():
		frappe.throw(_("Zeg wat er gedaan is."))
	doc.update({"status": "Resolved", "resolution_details": f"<p>{escape_html(oplossing.strip()[:MAX_TEKST])}</p>"})
	doc.save(ignore_permissions=True)
	return {"melding": doc.name, "stand": _stand(doc)}


def mag_issue(gebruiker: str | None = None) -> bool:
	"""Of de gebruiker de Issues van ERPNext zelf mag openen (de rol Support Team); anders werkt hij in het rapport."""
	return bool(frappe.has_permission("Issue", "read", user=gebruiker or frappe.session.user))


def route(melding: str, bouwnummer: str | None = None, gebruiker: str | None = None) -> str:
	"""Waar een melding opent: de Issue voor wie dat mag, anders het rapport Nazorgmeldingen bij die woning."""
	if mag_issue(gebruiker):
		return f"/desk/issue/{melding}"
	return "/desk/query-report/Nazorgmeldingen" + (f"?bouwnummer={frappe.utils.quote(bouwnummer)}&stand=Alle" if bouwnummer else "")


def overzicht(filters: dict | None = None) -> list[frappe._dict]:
	"""Voor het rapport Nazorgmeldingen: de meldingen bij de woningen die de gebruiker mag lezen (de rechten van het
	bouwnummer, ook de beperking tot een project of bedrijf), de nieuwste eerst. `stand`: Open (nieuw en doorgezet),
	Nieuw, Doorgezet, Opgelost of Alle; `mijn`: alleen de woningen waar de gebruiker de kopersbegeleider van is."""
	_vereis()
	filters = frappe._dict(filters or {})
	if not frappe.db.has_column("Issue", "xyz_bouwnummer"):
		return []
	voorwaarden = {k: filters[k] for k in ("project",) if filters.get(k)}
	if filters.get("bouwnummer"):
		voorwaarden["name"] = filters.bouwnummer
	if cint(filters.get("mijn")):
		voorwaarden["kopersbegeleider"] = frappe.session.user
	# `get_list` past de rechten van de gebruiker op het bouwnummer toe; de Issues zelf lezen we daarna voor hem.
	woningen = {w.name: w for w in frappe.get_list("Bouwnummer", filters=voorwaarden, fields=["name", "nummer", "project", "adres"], limit=100000)}
	if not woningen:
		return []
	rijen = frappe.get_all(
		"Issue", filters={"xyz_bouwnummer": ("in", list(woningen))},
		fields=["name", "subject", "status", "opening_date as gemeld_op", "xyz_bouwnummer as bouwnummer", "xyz_ruimte as ruimte", "xyz_termijn as termijn", "xyz_bron as bron", "xyz_onderaannemer", "xyz_herstel_voor as herstel_voor"],
		order_by="opening_date desc, creation desc", limit=2000,
	)
	leveranciers = dict(frappe.get_all("Supplier", filters={"name": ("in", list({r.xyz_onderaannemer for r in rijen if r.xyz_onderaannemer}) or [""])}, fields=["name", "supplier_name"], as_list=True))
	wil, uit = filters.get("stand") or "Open", []
	for r in rijen:
		r.stand = _stand(r)
		if wil not in ("Alle", r.stand) and not (wil == "Open" and r.stand != "Opgelost"):
			continue
		r.te_laat = cint(r.stand == "Doorgezet" and bool(r.herstel_voor) and getdate(r.herstel_voor) < getdate(today()))
		r.project = woningen[r.bouwnummer].project
		r.onderaannemer_naam = leveranciers.get(r.xyz_onderaannemer)
		uit.append(r)
	return uit


@frappe.whitelist()
def melding(melding: str) -> dict:
	"""Eén melding voor wie de woning mag zien: wat er gemeld is, door wie, de stand en de oplossing."""
	doc = _melding(melding)
	bn = _woning(doc.xyz_bouwnummer)
	stand = _stand(doc)
	return {
		"name": doc.name,
		"subject": doc.subject,
		"omschrijving": frappe.utils.strip_html(doc.description or "").strip(),
		"bouwnummer": bn.name,
		"nummer": bn.nummer,
		"adres": bn.adres,
		"ruimte": doc.xyz_ruimte,
		"stand": stand,
		"te_laat": stand == "Doorgezet" and bool(doc.xyz_herstel_voor) and getdate(doc.xyz_herstel_voor) < getdate(today()),
		"gemeld_op": doc.opening_date,
		"termijn": doc.xyz_termijn,
		"melder": doc.xyz_melder,
		"telefoon": doc.xyz_melder_telefoon,
		"onderaannemer": doc.xyz_onderaannemer,
		"onderaannemer_naam": frappe.db.get_value("Supplier", doc.xyz_onderaannemer, "supplier_name") if doc.xyz_onderaannemer else None,
		"herstel_voor": doc.xyz_herstel_voor,
		"oplossing": frappe.utils.strip_html(doc.resolution_details or "").strip(),
		"mag_issue": mag_issue(),
	}


def open_voor(gebruiker: str, rollen: set[str]) -> list:
	"""De open meldingen voor de lijst nog te doen: voor wie de nazorg doet (Support Team) alle, voor een
	kopersbegeleider die van zijn woningen. `bouwnummer` gaat mee voor de route (`route`)."""
	if not frappe.db.has_column("Issue", "xyz_bouwnummer"):
		return []
	rijen = frappe.db.sql(
		"""select i.name, i.subject, i.opening_date, i.xyz_onderaannemer, i.xyz_herstel_voor, i.xyz_bouwnummer as bouwnummer, b.nummer, b.kopersbegeleider
		from `tabIssue` i join `tabBouwnummer` b on b.name = i.xyz_bouwnummer
		where i.status in %s order by i.opening_date limit 200""",
		(OPEN,),
		as_dict=True,
	)
	alles = bool({"Support Team", "System Manager"} & rollen) or gebruiker == "Administrator"
	return [r for r in rijen if alles or r.kopersbegeleider == gebruiker]
