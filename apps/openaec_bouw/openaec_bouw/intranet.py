"""Intranet per bedrijf (`/intranet`): nieuws, collega's, kalender, wat voor jou klaarstaat en snelkoppelingen.

Ontwerp: `docs/website-portaal-intranet.md`. Het intranet is een pagina van de omgeving, onder de website van het
bedrijf, voor wie daar in dienst is.

- **Toegang.** Een medewerker (een actieve `Employee` met dit account) ziet het intranet van zijn eigen bedrijf. Wie
  de rol "Intranet alle bedrijven" heeft, en HR en de beheerder, zien elk intranet en kiezen. Een ander komt er niet
  in: een klant uit het portaal ook niet.
- **Nieuws** (`Intranetbericht`) hoort bij één bedrijf; een bericht "voor de hele groep" staat op elk intranet.
- **Huisstijl** (`huisstijl`): logo en kleur uit de Bedrijfsinstellingen, ook voor het klantenportaal.

De pagina's lezen alleen via dit bestand, dat al heeft gefilterd wat deze bezoeker mag zien. Van een collega staat er
wat op een smoelenbord hoort: naam, functie, afdeling, zakelijke mail en telefoon, en van een verjaardag alleen de dag.
"""

import re

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, formatdate, getdate, sanitize_html, today

from openaec_bouw import profiel

ROL_ALLE = "Intranet alle bedrijven"
ZIET_ALLES = {ROL_ALLE, "System Manager", "HR Manager"}
MAX_NIEUWS = 12
MAX_KALENDER = 8
NIEUW_DAGEN = 60
JARIG_DAGEN = 14
KLEUR = re.compile(r"^#[0-9a-fA-F]{3,8}$")


def na_migratie():
	if not frappe.db.exists("Role", ROL_ALLE):
		frappe.get_doc({"doctype": "Role", "role_name": ROL_ALLE, "desk_access": 0}).insert(ignore_permissions=True)


# --- toegang ----------------------------------------------------------------------------------------------------


def medewerker(gebruiker: str | None = None) -> frappe._dict | None:
	"""De actieve medewerker bij dit account."""
	gebruiker = gebruiker or frappe.session.user
	if gebruiker == "Guest":
		return None
	return frappe.db.get_value(
		"Employee",
		{"user_id": gebruiker, "status": "Active"},
		["name", "employee_name", "first_name", "company", "designation", "department"],
		as_dict=True,
	)


def ziet_alles(gebruiker: str | None = None) -> bool:
	gebruiker = gebruiker or frappe.session.user
	return gebruiker == "Administrator" or bool(ZIET_ALLES & set(frappe.get_roles(gebruiker)))


def bedrijven(gebruiker: str | None = None) -> list[str]:
	"""De bedrijven waarvan deze gebruiker het intranet mag zien; het eigen bedrijf eerst."""
	gebruiker = gebruiker or frappe.session.user
	if gebruiker == "Guest":
		return []
	m = medewerker(gebruiker)
	eigen = [m.company] if m else []
	if not ziet_alles(gebruiker):
		return eigen
	return eigen + [b for b in frappe.get_all("Company", pluck="name", order_by="lft asc, name asc") if b not in eigen]


def toegang(bedrijf: str | None = None) -> frappe._dict:
	"""Het intranet dat deze bezoeker opent. PermissionError voor wie nergens bij hoort of een ander bedrijf vraagt."""
	mag = bedrijven()
	if not mag or (bedrijf and bedrijf not in mag):
		raise frappe.PermissionError(_("Het intranet is voor medewerkers van het bedrijf."))
	return frappe._dict(bedrijf=bedrijf or mag[0], bedrijven=mag, medewerker=medewerker())


# --- huisstijl --------------------------------------------------------------------------------------------------


def _openbaar(pad: str | None) -> str | None:
	"""Alleen een bestand dat iedereen mag ophalen: een afgeschermd bestand geeft de bezoeker een kapot plaatje."""
	return pad if pad and not pad.startswith("/private/") else None


def huisstijl(bedrijf: str | None) -> frappe._dict:
	"""Naam, logo en kleur van een bedrijf, voor het klantenportaal en het intranet."""
	if not bedrijf:
		return frappe._dict(naam=None, logo=None, kleur=None)
	c = frappe.db.get_value("Company", bedrijf, ["company_name", "company_logo"], as_dict=True) or frappe._dict()
	i = frappe.db.get_value("Bedrijfsinstellingen", bedrijf, ["huisstijl_logo", "huisstijl_kleur"], as_dict=True) or frappe._dict()
	kleur = (i.huisstijl_kleur or "").strip()
	return frappe._dict(
		naam=c.company_name or bedrijf,
		logo=_openbaar(i.huisstijl_logo) or _openbaar(c.company_logo),
		# De kleur komt in een style-attribuut: alleen een kleurcode, niets anders.
		kleur=kleur if KLEUR.match(kleur) else None,
	)


# --- inhoud -----------------------------------------------------------------------------------------------------


def nieuws(bedrijf: str, limiet: int = MAX_NIEUWS) -> list[frappe._dict]:
	"""De berichten van dit intranet: van het bedrijf zelf en voor de hele groep; vastgezet eerst, dan nieuw naar oud."""
	berichten = frappe.get_all(
		"Intranetbericht",
		filters={"gepubliceerd": 1, "datum": ("<=", today())},
		or_filters=[["bedrijf", "=", bedrijf], ["voor_groep", "=", 1]],
		fields=["name", "titel", "bedrijf", "voor_groep", "datum", "tot", "vastgepind", "samenvatting", "afbeelding", "auteur"],
		order_by="vastgepind desc, datum desc, creation desc",
		limit=cint(limiet) * 2,
	)
	vandaag = getdate(today())
	uit = [b for b in berichten if not b.tot or getdate(b.tot) >= vandaag][: cint(limiet)]
	for b in uit:
		b.afbeelding = _openbaar(b.afbeelding)
		b.van_groep = bool(b.voor_groep and b.bedrijf != bedrijf)
	return uit


def bericht(naam: str, bedrijf: str) -> frappe._dict:
	"""Eén bericht, als het op dit intranet staat."""
	b = frappe.db.get_value(
		"Intranetbericht",
		naam,
		["name", "titel", "bedrijf", "voor_groep", "datum", "tot", "gepubliceerd", "tekst", "afbeelding", "auteur", "samenvatting"],
		as_dict=True,
	)
	vandaag = getdate(today())
	if (
		not b
		or not b.gepubliceerd
		or getdate(b.datum) > vandaag
		or (b.tot and getdate(b.tot) < vandaag)
		or not (b.bedrijf == bedrijf or b.voor_groep)
	):
		raise frappe.PermissionError(_("Dit bericht staat niet op dit intranet."))
	b.tekst = sanitize_html(b.tekst or "")
	b.afbeelding = _openbaar(b.afbeelding)
	return b


def _verjaardag_over(geboren, vandaag) -> int | None:
	"""Over hoeveel dagen iemand jarig is; 29 februari viert in een gewoon jaar op de 28e."""
	if not geboren:
		return None
	geboren = getdate(geboren)
	for jaar in (vandaag.year, vandaag.year + 1):
		try:
			dag = geboren.replace(year=jaar)
		except ValueError:
			dag = geboren.replace(year=jaar, day=28)
		if dag >= vandaag:
			return (dag - vandaag).days
	return None


def collegas(bedrijf: str) -> list[frappe._dict]:
	"""De actieve medewerkers van het bedrijf, op naam. Geen geboortejaar, geen privégegevens."""
	vandaag = getdate(today())
	rijen = frappe.get_all(
		"Employee",
		filters={"company": bedrijf, "status": "Active"},
		fields=["name", "employee_name", "designation", "department", "company_email", "cell_number", "image", "date_of_joining", "date_of_birth"],
		order_by="employee_name asc",
	)
	uit = []
	for r in rijen:
		over = _verjaardag_over(r.date_of_birth, vandaag)
		letters = "".join(deel[0] for deel in (r.employee_name or "?").split()[:1] + (r.employee_name or "").split()[-1:] if deel)[:2].upper()
		uit.append(
			frappe._dict(
				naam=r.employee_name,
				functie=r.designation,
				afdeling=(r.department or "").rsplit(" - ", 1)[0] or None,
				mail=r.company_email,
				telefoon=r.cell_number,
				foto=_openbaar(r.image),
				letters=letters,
				nieuw=bool(r.date_of_joining and 0 <= (vandaag - getdate(r.date_of_joining)).days <= NIEUW_DAGEN),
				jarig_over=over if over is not None and over <= JARIG_DAGEN else None,
				jarig_op=formatdate(add_days(vandaag, over), "d MMMM") if over is not None and over <= JARIG_DAGEN else None,
			)
		)
	return uit


def kalender(bedrijf: str, limiet: int = MAX_KALENDER) -> list[frappe._dict]:
	"""De eerstvolgende dagen uit de vastgestelde bedrijfskalenders: feestdagen, collectieve dagen, bedrijfsdagen."""
	vandaag = getdate(today())
	kalenders = frappe.get_all(
		"Bedrijfskalender", filters={"bedrijf": bedrijf, "status": "Vastgesteld", "jaar": (">=", vandaag.year)}, pluck="name"
	)
	if not kalenders:
		return []
	dagen = frappe.get_all(
		"Bedrijfskalender Dag",
		filters={"parent": ("in", kalenders), "parenttype": "Bedrijfskalender", "datum": (">=", vandaag)},
		fields=["datum", "omschrijving", "soort"],
		order_by="datum asc",
	)
	# Een bedrijf met meer werknemersgroepen heeft meer kalenders met dezelfde feestdagen.
	gezien, uit = set(), []
	for d in dagen:
		sleutel = (d.datum, d.omschrijving)
		if sleutel not in gezien:
			gezien.add(sleutel)
			uit.append(d)
	return uit[: cint(limiet)]


def voor_jou(m: frappe._dict | None) -> frappe._dict | None:
	"""Wat voor deze medewerker klaarstaat: verlofsaldo in uren en open taken."""
	if not m:
		return None
	from openaec_bouw import personeel

	saldo = [frappe._dict(soort=soort, uren=flt(uren, 1)) for soort, uren in sorted(personeel.saldo(m.name).items()) if uren]
	taken = frappe.db.count("ToDo", {"allocated_to": frappe.session.user, "status": "Open"})
	return frappe._dict(saldo=saldo, taken=taken)


def _veilig_adres(adres: str | None) -> str | None:
	"""Een adres op de omgeving of een volledig webadres; geen javascript: of iets anders dat in een link kan."""
	adres = (adres or "").strip()
	if adres.startswith("/") and not adres.startswith("//"):
		return adres
	return adres if adres.startswith("https://") else None


def snelkoppelingen(bedrijf: str) -> list[frappe._dict]:
	"""Wat de omgeving heeft en deze gebruiker mag, en daarna wat het bedrijf er zelf bij zette."""
	rollen = set(frappe.get_roles())
	apps = set(frappe.get_installed_apps())
	werkt_in_bureaublad = frappe.session.user == "Administrator" or frappe.db.get_value("User", frappe.session.user, "user_type") == "System User"
	uit = []
	if werkt_in_bureaublad and "y_next" in apps:
		uit.append(frappe._dict(titel=_("Uren en projecten"), adres="/y-next"))
	if werkt_in_bureaublad and "hrms" in apps:
		uit.append(frappe._dict(titel=_("Verlof aanvragen"), adres="/desk/leave-application/new"))
	if "voorraad" in (profiel.ingeschakeld() or []):
		from openaec_bouw import voorraad

		if voorraad.SCANNEN & rollen and bedrijf in voorraad.bedrijven():
			uit.append(frappe._dict(titel=_("Scanner van het magazijn"), adres="/magazijn"))
	if werkt_in_bureaublad:
		uit.append(frappe._dict(titel=_("Werkscherm"), adres="/desk"))
	if frappe.db.exists("Bedrijfsinstellingen", bedrijf):
		for rij in frappe.get_all(
			"Intranet Snelkoppeling",
			filters={"parent": bedrijf, "parenttype": "Bedrijfsinstellingen"},
			fields=["titel", "adres"],
			order_by="idx asc",
		):
			adres = _veilig_adres(rij.adres)
			if adres:
				uit.append(frappe._dict(titel=rij.titel, adres=adres, eigen=True))
	return uit


def gegevens(t: frappe._dict) -> frappe._dict:
	"""Alles wat de voorpagina van het intranet toont, voor deze bezoeker en dit bedrijf."""
	from openaec_bouw import handboek

	mensen = collegas(t.bedrijf)
	return frappe._dict(
		bedrijf=t.bedrijf,
		bedrijven=[frappe._dict(naam=b, titel=frappe.db.get_value("Company", b, "company_name") or b) for b in t.bedrijven],
		huisstijl=huisstijl(t.bedrijf),
		welkom=frappe.db.get_value("Bedrijfsinstellingen", t.bedrijf, "intranet_welkom"),
		medewerker=t.medewerker,
		eigen_bedrijf=bool(t.medewerker and t.medewerker.company == t.bedrijf),
		nieuws=nieuws(t.bedrijf),
		collegas=mensen,
		jarig=sorted((m for m in mensen if m.jarig_over is not None), key=lambda m: m.jarig_over),
		nieuw=[m for m in mensen if m.nieuw],
		kalender=kalender(t.bedrijf),
		voor_jou=voor_jou(t.medewerker) if t.medewerker and t.medewerker.company == t.bedrijf else None,
		snelkoppelingen=snelkoppelingen(t.bedrijf),
		handboek=handboek.hoofdstukken(t.bedrijf),
		mag_handboek_schrijven=frappe.has_permission("Handboekpagina", "create"),
		mag_schrijven=frappe.has_permission("Intranetbericht", "create"),
	)
