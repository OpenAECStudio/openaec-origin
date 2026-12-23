"""De teksten van de app, om te vertalen.

De app is in het Nederlands geschreven: dat is de brontaal. Frappe vertaalt elke tekst die door `_()` of `__()` gaat,
en elk label van een doctype, naar de taal van de gebruiker; voor het Engels staat de vertaling in
`translations/en.csv`. Staat ERPNext op Nederlands, dan blijft de brontekst staan.

`teksten()` verzamelt alles wat vertaald hoort te zijn: de aanroepen van `_()` en `__()` in de code, de labels,
omschrijvingen en keuzes van de doctypes en van de eigen velden op ERPNext, de namen van doctypes, pagina's, rapporten en werkruimten, het menu, de boom
van mogelijkheden, de modules en de scanner van het magazijn. De test bewaakt dat `en.csv` ze allemaal kent, met dezelfde invulplekken (`{0}`).

    bench --site <site> execute openaec_bouw.vertaling.ontbreekt

geeft wat nog geen Engelse vertaling heeft.
"""

import csv
import json
import re
from pathlib import Path

APP = Path(__file__).parent
CSV = APP / "translations" / "en.csv"

# `_("...")` in Python en in sjablonen, `__("...")` in JavaScript; met dubbele of enkele aanhalingstekens.
_AANROEP = re.compile(r"""(?<![A-Za-z0-9_.])_{1,2}\(\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')""")
_INVUL = re.compile(r"\{\d*\}")
# Bibliotheken van derden en de tests vertalen we niet.
_SLA_OVER = ("/public/js/lib/", "/tests/", "/node_modules/")


def _uit_code() -> set[str]:
	uit = set()
	for patroon in ("*.py", "*.js", "*.html"):
		for bestand in APP.rglob(patroon):
			if any(deel in bestand.as_posix() for deel in _SLA_OVER) or bestand.name.endswith(".min.js"):
				continue
			for a, b in _AANROEP.findall(bestand.read_text(encoding="utf-8")):
				tekst = a or b
				uit.add(tekst.encode().decode("unicode_escape").encode("latin-1").decode() if "\\" in tekst else tekst)
	return uit


# De scanner van het magazijn is een losse pagina zonder de vertaalfunctie van Frappe: zijn teksten gaan door `t("...")`.
_SCANNER = APP / "public" / "magazijn" / "scanner.js"
_T = re.compile(r"""(?<![A-Za-z0-9_.])t\(\s*"((?:[^"\\]|\\.)*)\"""")


def scanner_teksten() -> list[str]:
	"""De teksten van de scanner; `www/magazijn.py` geeft hun vertaling mee aan de pagina."""
	return sorted(set(_T.findall(_SCANNER.read_text(encoding="utf-8"))))


def _uit_doctypes() -> set[str]:
	uit = set()
	for bestand in (APP / "openaec_bouw" / "doctype").glob("*/*.json"):
		d = json.loads(bestand.read_text(encoding="utf-8"))
		uit.add(d["name"])
		for veld in d.get("fields") or []:
			uit.update(veld[k] for k in ("label", "description") if veld.get(k))
			if veld.get("fieldtype") == "Select":
				uit.update(o for o in (veld.get("options") or "").split("\n") if o.strip())
	return uit


def _uit_laag() -> set[str]:
	"""De eigen velden op de doctypes van ERPNext (`data/laag.json`): labels, omschrijvingen en keuzes."""
	uit = set()

	def loop(x):
		if isinstance(x, dict):
			for sleutel, waarde in x.items():
				if sleutel in ("label", "description") and isinstance(waarde, str):
					uit.add(waarde)
				elif sleutel == "options" and isinstance(waarde, str) and x.get("fieldtype") == "Select":
					uit.update(o for o in waarde.split("\n") if o.strip())
				else:
					loop(waarde)
		elif isinstance(x, list):
			for y in x:
				loop(y)

	loop(json.loads((APP / "data" / "laag.json").read_text(encoding="utf-8")))
	return uit


def _uit_schermen() -> set[str]:
	"""Pagina's, rapporten, werkruimten, het menu en de cijferkaarten."""
	uit = set()
	for map_, sleutels in (("page", ("title",)), ("report", ("name",)), ("number_card", ("label",)), ("dashboard_chart", ("chart_name",))):
		for bestand in (APP / "openaec_bouw" / map_).glob("*/*.json"):
			d = json.loads(bestand.read_text(encoding="utf-8"))
			uit.update(d[k] for k in sleutels if d.get(k))
	for bestand in (APP / "openaec_bouw" / "workspace").glob("*/*.json"):
		d = json.loads(bestand.read_text(encoding="utf-8"))
		uit.update(x for x in (d.get("label"), d.get("title")) if x)
		for lijst in ("shortcuts", "links", "number_cards", "charts"):
			uit.update(r["label"] for r in d.get(lijst) or [] if r.get("label"))
		# De teller op een snelkoppeling ("{} Lopend") en de kopjes in de indeling.
		uit.update(r["format"] for r in d.get("shortcuts") or [] if r.get("format"))
		for blok in json.loads(d.get("content") or "[]"):
			if blok.get("type") == "header":
				uit.add(re.sub(r"<[^>]+>", "", blok["data"].get("text") or "").strip())
	for bestand in (APP / "openaec_bouw" / "sidebar").glob("*/*.json"):
		d = json.loads(bestand.read_text(encoding="utf-8"))
		uit.add(d["title"])
		uit.update(r["label"] for r in d.get("items") or [] if r.get("label"))
	return uit


def _uit_boom() -> set[str]:
	"""De boom van mogelijkheden en de modules: titels en omschrijvingen."""
	uit = set()

	def loop(onderdelen):
		for o in onderdelen:
			uit.update(o[k] for k in ("titel", "omschrijving") if o.get(k))
			loop(o.get("onderdelen") or [])

	loop(json.loads((APP / "mogelijkheden.json").read_text(encoding="utf-8"))["takken"])
	for bestand in (APP / "modules").glob("*.json"):
		m = json.loads(bestand.read_text(encoding="utf-8"))
		uit.update(m[k] for k in ("titel", "omschrijving") if m.get(k))
	return uit


def teksten() -> list[str]:
	"""Alles wat vertaald hoort te zijn, gesorteerd."""
	alle = _uit_code() | _uit_doctypes() | _uit_laag() | _uit_schermen() | _uit_boom() | set(scanner_teksten())
	return sorted(t for t in alle if t.strip())


def vertaald() -> dict[str, str]:
	"""Brontekst → Engels, uit `translations/en.csv`."""
	if not CSV.exists():
		return {}
	with CSV.open(encoding="utf-8", newline="") as f:
		return {rij[0]: rij[1] for rij in csv.reader(f) if len(rij) >= 2}


def invulplekken(tekst: str) -> list[str]:
	return sorted(_INVUL.findall(tekst))


def ontbreekt() -> list[str]:
	bekend = vertaald()
	return [t for t in teksten() if t not in bekend]


def schrijf(nieuw: dict[str, str] | None = None) -> int:
	"""Schrijf `en.csv` opnieuw: wat er stond plus `nieuw`, zonder wat niet meer in de app staat, op volgorde."""
	bekend = {**vertaald(), **(nieuw or {})}
	rijen = [(t, bekend[t]) for t in teksten() if t in bekend]
	CSV.parent.mkdir(exist_ok=True)
	with CSV.open("w", encoding="utf-8", newline="") as f:
		schrijver = csv.writer(f, quoting=csv.QUOTE_ALL, lineterminator="\n")
		for bron, engels in rijen:
			schrijver.writerow([bron, engels, ""])
	return len(rijen)


# --- de Nederlandse vertaling van ERPNext ---------------------------------------------------------------------------
#
# Frappe, ERPNext en Frappe HR zijn in het Engels geschreven; hun Nederlandse vertaling is onvolledig en wisselend
# ("Asset" is daar "aanwinst", "Timesheet" "Rooster"). `translations/nl.csv` vult dat aan en verbetert het: Frappe
# laadt de vertalingen van de apps in de volgorde waarin ze zijn geïnstalleerd, dus die van Origin gaan voor die van
# ERPNext. Het bestand heeft Engelse bronteksten; de eigen teksten van Origin zijn al Nederlands en staan er niet in.

NL_CSV = APP / "translations" / "nl.csv"
NL_APPS = ("frappe", "erpnext", "hrms")


def nl_vertaald() -> dict[str, str]:
	"""Engelse brontekst van ERPNext → Nederlands, uit `translations/nl.csv`."""
	if not NL_CSV.exists():
		return {}
	with NL_CSV.open(encoding="utf-8", newline="") as f:
		return {rij[0].replace("\\n", "\n"): rij[1].replace("\\n", "\n") for rij in csv.reader(f) if len(rij) >= 2}


def nl_schrijf(nieuw: dict[str, str]) -> int:
	"""Schrijf `nl.csv` opnieuw: wat er stond plus `nieuw`, op volgorde. Een regeleinde wordt `\\n`, zoals Frappe
	het leest."""
	alle = {**nl_vertaald(), **nieuw}
	with NL_CSV.open("w", encoding="utf-8", newline="") as f:
		schrijver = csv.writer(f, quoting=csv.QUOTE_ALL, lineterminator="\n")
		for bron in sorted(alle):
			schrijver.writerow([bron.replace("\n", "\\n"), alle[bron].replace("\n", "\\n"), ""])
	return len(alle)


def nl_ontbreekt() -> list[str]:
	"""De teksten van frappe, erpnext en hrms die op deze site nog geen Nederlandse vertaling hebben (ook niet in
	`nl.csv`). Na een update van ERPNext: vertalen en met `nl_schrijf` toevoegen.

	    bench --site <site> execute openaec_bouw.vertaling.nl_ontbreekt
	"""
	import frappe
	from frappe.translate import get_all_translations, get_messages_for_app

	nl = get_all_translations("nl")
	uit, gezien = [], set()
	for app in NL_APPS:
		if app not in frappe.get_installed_apps():
			continue
		for bericht in get_messages_for_app(app):
			tekst = bericht[1]
			context = bericht[2] if len(bericht) > 2 else None
			if not isinstance(tekst, str) or not tekst.strip() or tekst in gezien:
				continue
			gezien.add(tekst)
			if tekst not in nl and (not context or f"{tekst}:{context}" not in nl):
				uit.append(tekst)
	return uit
