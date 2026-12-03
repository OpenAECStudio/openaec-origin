"""De boom van mogelijkheden: alles wat XYZ kan, in takken, met per onderdeel of het aan staat.

De boom staat in `mogelijkheden.json`: takken (Financiën, Voorraad en inkoop, AI, ...) met onderdelen, en onderdelen
mogen zelf weer onderdelen hebben. Een onderdeel zegt zelf waar het vandaan komt; zonder zo'n bron volgt het zijn
ouder.

- `module`: een module van deze app (`modules/<id>.json`); de beheerder zet haar aan of uit.
- `altijd`: zit in de app en staat op elke omgeving aan.
- `app`: komt uit een andere app op de omgeving (Y-Next, Storage, CRM); aan als die app er staat.
- `gepland`: is er nog niet; de waarde is de versie of de stap uit de routekaart, of leeg.

Daarnaast `per_bedrijf` (een vinkje in de Bedrijfsinstellingen: het onderdeel geldt alleen voor bedrijven die het aan
hebben) en `open` (waar het onderdeel te vinden is).

Het scherm staat op `/desk/mogelijkheden`. Een nieuw onderdeel van de app hoort hier een regel te krijgen; de test
bewaakt dat elke module in de boom hangt.
"""

import json
from pathlib import Path

import frappe
from frappe import _

from openaec_bouw import profiel, start

BESTAND = Path(__file__).parent / "mogelijkheden.json"
BRONNEN = ("module", "altijd", "app", "gepland")
# De standen van een onderdeel, van de boom naar het scherm.
AAN, UIT, ALTIJD, ONTBREEKT, KOMT = "aan", "uit", "altijd", "ontbreekt", "komt"


def boom() -> list[dict]:
	"""De takken zoals ze in het bestand staan."""
	return json.loads(BESTAND.read_text(encoding="utf-8"))["takken"]


def loop(onderdelen: list[dict], pad: tuple[str, ...] = ()):
	"""Elk onderdeel met zijn pad (de id's van tak tot en met het onderdeel zelf)."""
	for onderdeel in onderdelen:
		eigen = (*pad, onderdeel["id"])
		yield eigen, onderdeel
		yield from loop(onderdeel.get("onderdelen") or [], eigen)


def _bron(onderdeel: dict) -> str | None:
	return next((b for b in BRONNEN if b in onderdeel), None)


def _stand(onderdeel: dict, ouder: str | None, gekozen: set[str], apps: set[str]) -> str:
	bron = _bron(onderdeel)
	if bron is None:
		return ouder or ALTIJD
	if bron == "gepland":
		return KOMT
	if bron == "altijd":
		return ALTIJD
	if bron == "app":
		return ALTIJD if onderdeel["app"] in apps else ONTBREEKT
	return AAN if onderdeel["module"] in gekozen else UIT


def _bedrijven(veld: str) -> list[dict]:
	"""Per bedrijf of het vinkje in de Bedrijfsinstellingen aan staat."""
	aan = set(frappe.get_all("Bedrijfsinstellingen", filters={veld: 1}, pluck="bedrijf"))
	return [{"naam": b, "aan": b in aan} for b in frappe.get_all("Company", pluck="name", order_by="name")]


def _beschrijf(onderdeel: dict, ouder: str | None, gekozen: set[str], apps: set[str], modules: dict, beheerder: bool) -> dict:
	stand = _stand(onderdeel, ouder, gekozen, apps)
	uit = {k: onderdeel.get(k) for k in ("id", "titel", "omschrijving", "icoon", "open") if onderdeel.get(k) is not None}
	uit["stand"] = stand
	if "gepland" in onderdeel:
		uit["gepland"] = onderdeel["gepland"]
	if "app" in onderdeel:
		uit["app"] = onderdeel["app"]
	if "module" in onderdeel:
		module = modules[onderdeel["module"]]
		uit["module"] = module["id"]
		uit["vereist"] = [a for a in module.get("vereist") or [] if a not in apps]
		uit["schakelbaar"] = beheerder and not uit["vereist"]
	if onderdeel.get("per_bedrijf") and stand == AAN:
		uit["bedrijven"] = _bedrijven(onderdeel["per_bedrijf"])
	# Wat uit staat of ontbreekt, is nergens te openen.
	if stand in (UIT, ONTBREEKT, KOMT):
		uit.pop("open", None)
	uit["onderdelen"] = [_beschrijf(o, stand, gekozen, apps, modules, beheerder) for o in onderdeel.get("onderdelen") or []]
	return uit


def _tel(onderdelen: list[dict], telling: dict) -> dict:
	for onderdeel in onderdelen:
		telling[onderdeel["stand"]] = telling.get(onderdeel["stand"], 0) + 1
		_tel(onderdeel["onderdelen"], telling)
	return telling


@frappe.whitelist()
def overzicht() -> dict:
	"""De boom met per onderdeel de stand op deze omgeving, voor wie in het bureaublad werkt."""
	if not start.mag_zien():
		frappe.throw(_("Niet toegestaan"), frappe.PermissionError)
	beheerder = "System Manager" in frappe.get_roles()
	gekozen, apps, modules = set(profiel.ingeschakeld() or []), set(frappe.get_installed_apps()), profiel.modules()
	takken = []
	for tak in boom():
		onderdelen = [_beschrijf(o, None, gekozen, apps, modules, beheerder) for o in tak["onderdelen"]]
		takken.append(
			{
				"id": tak["id"],
				"titel": tak["titel"],
				"omschrijving": tak.get("omschrijving"),
				"icoon": tak.get("icoon"),
				"telling": _tel(onderdelen, {}),
				"onderdelen": onderdelen,
			}
		)
	telling = {}
	for tak in takken:
		for stand, aantal in tak["telling"].items():
			telling[stand] = telling.get(stand, 0) + aantal
	return {"takken": takken, "telling": telling, "beheerder": beheerder}


def staat_aan(pad: str) -> bool:
	"""Of het onderdeel op dit pad (`voorraad/magazijn/scanner`) op deze omgeving te gebruiken is."""
	doel = tuple(pad.split("/"))
	gekozen, apps = set(profiel.ingeschakeld() or []), set(frappe.get_installed_apps())
	for tak in boom():
		if tak["id"] != doel[0]:
			continue
		onderdelen, stand = tak["onderdelen"], None
		for stap in doel[1:]:
			onderdeel = next((o for o in onderdelen if o["id"] == stap), None)
			if onderdeel is None:
				return False
			stand = _stand(onderdeel, stand, gekozen, apps)
			onderdelen = onderdeel.get("onderdelen") or []
		return stand in (AAN, ALTIJD)
	return False
