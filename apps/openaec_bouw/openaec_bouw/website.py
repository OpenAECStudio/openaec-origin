"""Website per bedrijf, en een eigen variant van het sjabloon.

Elk bedrijf van een omgeving kan een eigen website tonen: een voorpagina met de subpagina's eronder, in de huisstijl
van het bedrijf (Bedrijfsinstellingen), met het klantenportaal en het intranet in het menu.

- **Pagina's** zijn records (`Websitepagina`): titel, tekst, afbeelding, wel of niet in het menu. Eén pagina per
  bedrijf is de voorpagina; die toont de andere als tegels.
- **Het adres** is `/w/<naam>` en `/w/<naam>/<pagina>`. De naam staat in de Bedrijfsinstellingen; een bedrijf zonder
  website of een pagina die niet is gepubliceerd, bestaat voor een bezoeker niet. Een **eigen domein** moet in de
  SuperCloud naar de omgeving wijzen en daar op `/w/<naam>` uitkomen; de app onthoudt het domein voor de links.
- **Het sjabloon** is één HTML-bestand met Jinja en één stylesheet. De app levert een standaard
  (`templates/website/`). Een **eigen variant** (`Websitevariant`) vervangt die voor één bedrijf.
- **Publiceren** (`publiceer`): de Git-server stuurt na een push het sjabloon en de stijl in, met de sleutel van de
  variant. Het sjabloon wordt eerst op proef getoond met voorbeeldgegevens; geeft dat een fout, dan wordt de publicatie
  geweigerd en blijft de vorige versie staan.

Een sjabloon van buiten is code van een ander. Het draait daarom in een afgesloten Jinja-omgeving: het krijgt alleen
de gegevens van de pagina (`gegevens`), geen toegang tot Frappe of de database, en alles wat het toont wordt als
tekst behandeld, behalve de tekst van de pagina zelf (die is bij het opslaan al schoongemaakt). Geeft een variant bij
het tonen toch een fout, dan valt de pagina terug op het standaardsjabloon en staat de fout bij de variant.

    POST /api/method/openaec_bouw.website.publiceer
    {"sleutel": "…", "sjabloon": "<html>…", "stijl": "body { … }", "versie": "<commit>"}
"""

import re
from pathlib import Path

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, now_datetime
from frappe.website.page_renderers.base_renderer import BaseRenderer
from markupsafe import Markup

from openaec_bouw import bedrijfsinstellingen
from openaec_bouw.intranet import KLEUR, _openbaar, huisstijl

MAP = Path(__file__).parent / "templates" / "website"
VOORVOEGSEL = "w"
MAX_SJABLOON = 200_000
NAAM = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
DOMEIN = re.compile(r"(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}")


def als_naam(tekst: str | None) -> str:
	"""Een stuk adres: kleine letters, cijfers en streepjes."""
	import unicodedata

	plat = unicodedata.normalize("NFKD", str(tekst or "")).encode("ascii", "ignore").decode().lower()
	return re.sub(r"[^a-z0-9]+", "-", plat).strip("-")[:60]


# --- inrichten --------------------------------------------------------------------------------------------------


def instellingen(doc, method=None) -> None:
	"""Bij het opslaan van de Bedrijfsinstellingen: het adres en het domein van de website nakijken."""
	if doc.get("website_code") or doc.get("website_aan"):
		doc.website_code = als_naam(doc.website_code or frappe.db.get_value("Company", doc.name, "company_name") or doc.name)
		if not doc.website_code:
			frappe.throw(_("Geef de website een adres van letters en cijfers."))
		if frappe.db.exists("Bedrijfsinstellingen", {"website_code": doc.website_code, "name": ("!=", doc.name)}):
			frappe.throw(_("Het adres {0} is al van een ander bedrijf.").format(doc.website_code))
	if doc.get("website_domein"):
		doc.website_domein = doc.website_domein.strip().lower().removeprefix("https://").removeprefix("http://").strip("/")
		if not DOMEIN.fullmatch(doc.website_domein):
			frappe.throw(_("Het eigen domein klopt niet. Verwacht: een naam zoals www.voorbeeld.nl."))


def reken_pagina(doc) -> None:
	if doc.voorpagina:
		doc.adres = ""
		ander = frappe.db.get_value("Websitepagina", {"bedrijf": doc.bedrijf, "voorpagina": 1, "name": ("!=", doc.name or "")}, "titel")
		if ander:
			frappe.throw(_("{0} heeft al een voorpagina: {1}.").format(doc.bedrijf, ander))
	else:
		doc.adres = als_naam(doc.adres or doc.titel)
		if not doc.adres:
			frappe.throw(_("Geef de pagina een adres van letters en cijfers."))
		if frappe.db.exists("Websitepagina", {"bedrijf": doc.bedrijf, "adres": doc.adres, "name": ("!=", doc.name or "")}):
			frappe.throw(_("Er is al een pagina met het adres {0}.").format(doc.adres))
	if doc.afbeelding and not _openbaar(doc.afbeelding):
		frappe.msgprint(_("De afbeelding is een afgeschermd bestand; een bezoeker ziet haar niet."), indicator="orange", alert=True)


def reken_variant(doc) -> None:
	if not doc.sleutel:
		doc.sleutel = frappe.generate_hash(length=40)
	if doc.sjabloon:
		fout = proef(doc.sjabloon, doc.stijl)
		if fout:
			frappe.throw(_("Het sjabloon geeft een fout: {0}").format(fout))


# --- tonen ------------------------------------------------------------------------------------------------------


def _omgeving():
	from jinja2.sandbox import SandboxedEnvironment

	return SandboxedEnvironment(autoescape=True, trim_blocks=True, lstrip_blocks=True)


def schone_stijl(stijl: str | None) -> Markup:
	"""De stylesheet voor in een `<style>`: zonder iets waarmee zij daaruit kan breken."""
	return Markup(re.sub(r"<\s*/?\s*(style|script)", "", str(stijl or "")[:MAX_SJABLOON], flags=re.I))


def standaard() -> tuple[str, str]:
	return (MAP / "standaard.html").read_text(encoding="utf-8"), (MAP / "standaard.css").read_text(encoding="utf-8")


def toon(sjabloon: str, stijl: str | None, g: dict) -> str:
	"""Het sjabloon met de gegevens van een pagina, in de afgesloten omgeving."""
	return _omgeving().from_string(sjabloon).render(**g, stijl=schone_stijl(stijl))


def voorbeeld() -> dict:
	"""Gegevens om een sjabloon op proef mee te tonen."""
	return {
		"taal": "nl",
		"adres": "https://www.voorbeeld.test/w/voorbeeld",
		"start": "/w/voorbeeld",
		"bedrijf": {"naam": "Voorbeeld Bouw BV", "logo": None, "kleur": "#1f4e79", "tekstkleur": "#ffffff", "kop": "Bouwen met aandacht", "contact": "Dorpsstraat 1\n1234 AB Voorbeeld"},
		"menu": [{"titel": "Diensten", "url": "/w/voorbeeld/diensten", "actief": False}],
		"pagina": {"titel": "Welkom", "samenvatting": "Een korte zin.", "inhoud": Markup("<p>Tekst van de pagina.</p>"), "afbeelding": None, "voorpagina": True},
		"paginas": [{"titel": "Diensten", "url": "/w/voorbeeld/diensten", "samenvatting": "Wat we doen.", "afbeelding": None}],
		"portaal_url": "/portaal",
		"intranet_url": "/intranet",
		"tekst": {"portaal": "Klantenportaal", "intranet": "Intranet", "contact": "Contact", "meer": "Lees verder"},
	}


def proef(sjabloon: str, stijl: str | None) -> str | None:
	"""Toon het sjabloon met voorbeeldgegevens. Geeft de fout, of niets als het goed gaat."""
	if len(sjabloon or "") > MAX_SJABLOON or len(stijl or "") > MAX_SJABLOON:
		return _("Het sjabloon is te groot.")
	try:
		uit = toon(sjabloon, stijl, voorbeeld())
	except Exception as fout:
		return f"{type(fout).__name__}: {fout}"[:500]
	return None if uit.strip() else _("Het sjabloon toont niets.")


def bedrijf_bij(naam: str) -> str | None:
	"""Het bedrijf bij een adres, als het zijn website toont."""
	if not NAAM.fullmatch(naam or ""):
		return None
	return frappe.db.get_value("Bedrijfsinstellingen", {"website_code": naam, "website_aan": 1}, "name")


def gegevens(bedrijf: str, adres: str = "") -> dict | None:
	"""Alles wat het sjabloon van één pagina krijgt; niets als de pagina er voor een bezoeker niet is."""
	inst = frappe.db.get_value("Bedrijfsinstellingen", bedrijf, ["website_code", "website_domein", "website_kop", "website_contact", "huisstijl_tekstkleur"], as_dict=True)
	filters = {"bedrijf": bedrijf, "gepubliceerd": 1, **({"adres": adres} if adres else {"voorpagina": 1})}
	pagina = frappe.db.get_value("Websitepagina", filters, ["name", "titel", "samenvatting", "inhoud", "afbeelding", "voorpagina"], as_dict=True)
	if not inst or not pagina:
		return None
	start = f"/{VOORVOEGSEL}/{inst.website_code}"
	andere = frappe.get_all("Websitepagina", filters={"bedrijf": bedrijf, "gepubliceerd": 1, "voorpagina": 0}, fields=["titel", "adres", "samenvatting", "afbeelding", "in_menu"], order_by="volgorde asc, titel asc", limit=100)
	stijl = huisstijl(bedrijf)
	tekstkleur = (inst.huisstijl_tekstkleur or "").strip()
	basis = f"https://{inst.website_domein}" if inst.website_domein else frappe.utils.get_url().rstrip("/")
	return {
		"taal": (frappe.local.lang or "nl")[:2],
		"adres": basis + start + (f"/{adres}" if adres else ""),
		"start": start,
		"bedrijf": {"naam": stijl.naam, "logo": stijl.logo, "kleur": stijl.kleur, "tekstkleur": tekstkleur if KLEUR.match(tekstkleur) else None, "kop": inst.website_kop, "contact": inst.website_contact},
		"menu": [{"titel": p.titel, "url": f"{start}/{p.adres}", "actief": p.adres == adres} for p in andere if p.in_menu],
		# De tekst is bij het opslaan door Frappe schoongemaakt; al het andere toont het sjabloon als tekst.
		"pagina": {"titel": pagina.titel, "samenvatting": pagina.samenvatting, "inhoud": Markup(pagina.inhoud or ""), "afbeelding": _openbaar(pagina.afbeelding), "voorpagina": bool(pagina.voorpagina)},
		"paginas": [{"titel": p.titel, "url": f"{start}/{p.adres}", "samenvatting": p.samenvatting, "afbeelding": _openbaar(p.afbeelding)} for p in andere],
		"portaal_url": "/portaal",
		"intranet_url": "/intranet",
		"tekst": {"portaal": _("Klantenportaal"), "intranet": _("Intranet"), "contact": _("Contact"), "meer": _("Lees verder")},
	}


def html(bedrijf: str, adres: str = "") -> str | None:
	"""De pagina als HTML: met de variant van het bedrijf als die er is, anders met het standaardsjabloon."""
	g = gegevens(bedrijf, adres)
	if not g:
		return None
	variant = frappe.db.get_value("Websitevariant", {"bedrijf": bedrijf, "actief": 1}, ["name", "sjabloon", "stijl"], as_dict=True)
	if variant and variant.sjabloon:
		try:
			return toon(variant.sjabloon, variant.stijl, g)
		except Exception as fout:
			frappe.db.set_value("Websitevariant", variant.name, "melding", f"{now_datetime():%Y-%m-%d %H:%M} {type(fout).__name__}: {fout}"[:500], update_modified=False)
			_bewaar()
	return toon(*standaard(), g)


def _bewaar() -> None:
	"""Een melding bij de variant moet blijven staan, ook als het verzoek daarna wordt teruggedraaid."""
	if not frappe.in_test:
		frappe.db.commit()


class Renderer(BaseRenderer):
	"""`/w/<naam>` en `/w/<naam>/<pagina>`: de website van een bedrijf, buiten het gewone paginasjabloon van Frappe om."""

	def can_render(self) -> bool:
		delen = self.path.split("/")
		if delen[0] != VOORVOEGSEL or len(delen) not in (2, 3):
			return False
		bedrijf = bedrijf_bij(delen[1])
		adres = delen[2] if len(delen) == 3 else ""
		if not bedrijf or (adres and not NAAM.fullmatch(adres)):
			return False
		self.pagina = html(bedrijf, adres)
		return self.pagina is not None

	def render(self):
		return self.build_response(self.pagina, headers={"Content-Security-Policy": "default-src 'self' https: data:; script-src 'none'; style-src 'self' 'unsafe-inline' https:; frame-ancestors 'self'"})


# --- publiceren -------------------------------------------------------------------------------------------------


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=60)
def publiceer(sleutel: str, sjabloon: str, stijl: str | None = None, versie: str | None = None) -> dict:
	"""De Git-server publiceert het sjabloon van een bedrijf. Een sjabloon dat op proef een fout geeft, wordt
	geweigerd; de vorige versie blijft staan."""
	naam = frappe.db.get_value("Websitevariant", {"sleutel": sleutel}, "name") if sleutel and len(sleutel) >= 32 else None
	if not naam:
		frappe.throw(_("Onbekende sleutel."), frappe.PermissionError)
	fout = proef(sjabloon, stijl)
	if fout:
		frappe.db.set_value("Websitevariant", naam, "melding", f"{now_datetime():%Y-%m-%d %H:%M} {_('Publicatie geweigerd')}: {fout}"[:500], update_modified=False)
		_bewaar()
		frappe.throw(_("Het sjabloon geeft een fout: {0}").format(fout))
	frappe.db.set_value("Websitevariant", naam, {"sjabloon": sjabloon, "stijl": stijl or "", "versie": str(versie or "")[:60], "gepubliceerd_op": now_datetime(), "melding": None})
	return {"bedrijf": naam, "versie": str(versie or "")[:60]}


@frappe.whitelist()
def standaardsjabloon() -> dict:
	"""Het sjabloon van de app, als begin voor een eigen variant."""
	frappe.only_for(["Website Manager", "System Manager"])
	pagina, stijl = standaard()
	return {"sjabloon": pagina, "stijl": stijl}


@frappe.whitelist()
def adres_van(bedrijf: str) -> dict:
	"""Waar de website van een bedrijf staat, en of zij te zien is."""
	frappe.has_permission("Websitepagina", "read", throw=True)
	inst = bedrijfsinstellingen.voor(bedrijf)
	return {"aan": bool(cint(inst.get("website_aan"))), "adres": f"/{VOORVOEGSEL}/{inst.website_code}" if inst.get("website_code") else None, "domein": inst.get("website_domein")}
