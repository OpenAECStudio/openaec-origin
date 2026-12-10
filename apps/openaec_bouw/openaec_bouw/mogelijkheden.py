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

**Per bedrijf.** Een omgeving is vaak een groep: een holding met dochters, en niet elk bedrijf gebruikt alles. Wat op
de omgeving aan staat, kan een bedrijf voor zichzelf uitzetten (`zet_bij_bedrijf`); dat staat als pad in de
Bedrijfsinstellingen (`mogelijkheden_uit`). Een onderdeel met `per_bedrijf` werkt andersom: uit tot het bedrijf het
aanzet. Wat bij een bedrijf uit staat, is daar met alles eronder uit. Er gaat niets weg: stamgegevens zijn van de hele
omgeving. `overzicht(bedrijf)` en `staat_aan(pad, bedrijf)` geven de stand bij één bedrijf.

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
# Het veld in de Bedrijfsinstellingen met wat een bedrijf uitzette: één pad per regel.
VELD_UIT = "mogelijkheden_uit"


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


def uit_bij(bedrijf: str) -> set[str]:
	"""De paden (`tak/onderdeel`) die bij dit bedrijf uit staan."""
	return _paden(frappe.db.get_value("Bedrijfsinstellingen", bedrijf, VELD_UIT))


def _paden(waarde: str | None) -> set[str]:
	return {regel.strip() for regel in (waarde or "").splitlines() if regel.strip()}


class _Omgeving:
	"""Wat de stand van een onderdeel bepaalt: de modules en apps van de omgeving, en per bedrijf wat er uit staat."""

	def __init__(self, bedrijf: str | None = None):
		self.gekozen = set(profiel.ingeschakeld() or [])
		self.apps = set(frappe.get_installed_apps())
		self.modules = profiel.modules()
		self.beheerder = "System Manager" in frappe.get_roles()
		self.bedrijf = bedrijf
		self.bedrijven = frappe.get_all("Company", pluck="name", order_by="name")
		self.uit = {r.name: _paden(r.get(VELD_UIT)) for r in frappe.get_all("Bedrijfsinstellingen", fields=["name", VELD_UIT])}
		self._vinkjes = {}

	def vinkje(self, veld: str) -> set[str]:
		"""De bedrijven waar dit vinkje in de Bedrijfsinstellingen aan staat."""
		if veld not in self._vinkjes:
			self._vinkjes[veld] = set(frappe.get_all("Bedrijfsinstellingen", filters={veld: 1}, pluck="bedrijf"))
		return self._vinkjes[veld]

	def aan_bij(self, onderdeel: dict, pad: tuple[str, ...], bedrijf: str) -> bool:
		"""Of het bedrijf dit onderdeel zelf aan heeft; de ouder telt hier niet mee. Een onderdeel met een eigen vinkje
		(`per_bedrijf`) gaat per bedrijf aan; al het andere staat aan tot het bedrijf het uitzet."""
		if onderdeel.get("per_bedrijf"):
			return bedrijf in self.vinkje(onderdeel["per_bedrijf"])
		return "/".join(pad) not in self.uit.get(bedrijf, set())


def _beschrijf(onderdeel: dict, pad: tuple[str, ...], ouder: str | None, ouder_bij: dict, o: _Omgeving) -> dict:
	stand = _stand(onderdeel, ouder, o.gekozen, o.apps)
	uit = {k: onderdeel.get(k) for k in ("id", "titel", "omschrijving", "icoon", "open") if onderdeel.get(k) is not None}
	uit["pad"] = "/".join(pad)
	if "gepland" in onderdeel:
		uit["gepland"] = onderdeel["gepland"]
	if "app" in onderdeel:
		uit["app"] = onderdeel["app"]
	if "module" in onderdeel:
		module = o.modules[onderdeel["module"]]
		uit["module"] = module["id"]
		uit["vereist"] = [a for a in module.get("vereist") or [] if a not in o.apps]
		# De module zelf gaat voor de hele omgeving aan of uit; dat doe je in het overzicht van de groep.
		uit["schakelbaar"] = o.beheerder and not uit["vereist"] and not o.bedrijf
	# Per bedrijf: alleen wat op de omgeving aan staat, kan een bedrijf uitzetten. Wat bij de ouder uit staat, is uit.
	bij = {b: ouder_bij.get(b, True) and o.aan_bij(onderdeel, pad, b) for b in o.bedrijven} if stand in (AAN, ALTIJD) else None
	if bij is not None and o.bedrijf:
		uit["bij_bedrijf"] = bij[o.bedrijf]
		uit["bedrijf_schakelbaar"] = o.beheerder and ouder_bij.get(o.bedrijf, True)
		if not bij[o.bedrijf]:
			stand = UIT
	elif bij is not None and (onderdeel.get("per_bedrijf") or (len(o.bedrijven) > 1 and not all(bij.values()))):
		uit["bedrijven"] = [{"naam": b, "aan": bij[b]} for b in o.bedrijven]
	uit["stand"] = stand
	# Wat uit staat of ontbreekt, is nergens te openen.
	if stand in (UIT, ONTBREEKT, KOMT):
		uit.pop("open", None)
	uit["onderdelen"] = [_beschrijf(k, (*pad, k["id"]), stand, bij or {}, o) for k in onderdeel.get("onderdelen") or []]
	return uit


def _tel(onderdelen: list[dict], telling: dict) -> dict:
	for onderdeel in onderdelen:
		telling[onderdeel["stand"]] = telling.get(onderdeel["stand"], 0) + 1
		_tel(onderdeel["onderdelen"], telling)
	return telling


@frappe.whitelist()
def overzicht(bedrijf: str | None = None) -> dict:
	"""De boom met per onderdeel de stand, voor wie in het bureaublad werkt. Zonder bedrijf: de omgeving (de groep), met
	bij een onderdeel dat niet overal aan staat de bedrijven erbij. Met een bedrijf: wat dat bedrijf aan heeft."""
	if not start.mag_zien():
		frappe.throw(_("Niet toegestaan"), frappe.PermissionError)
	if bedrijf and not frappe.db.exists("Company", bedrijf):
		frappe.throw(_("Bedrijf {0} bestaat niet").format(bedrijf))
	o = _Omgeving(bedrijf or None)
	takken = []
	for tak in boom():
		onderdelen = [_beschrijf(k, (tak["id"], k["id"]), None, {}, o) for k in tak["onderdelen"]]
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
	return {"takken": takken, "telling": telling, "beheerder": o.beheerder, "bedrijven": o.bedrijven, "bedrijf": o.bedrijf}


def _volg(pad: str):
	"""Elk onderdeel op weg naar dit pad, met zijn eigen pad; niets als het pad niet bestaat."""
	doel = tuple(pad.split("/"))
	tak = next((t for t in boom() if t["id"] == doel[0]), None)
	onderdelen, gevonden = (tak or {}).get("onderdelen") or [], []
	for diepte, stap in enumerate(doel[1:], start=2):
		onderdeel = next((k for k in onderdelen if k["id"] == stap), None)
		if onderdeel is None:
			return []
		gevonden.append((doel[:diepte], onderdeel))
		onderdelen = onderdeel.get("onderdelen") or []
	return gevonden


def staat_aan(pad: str, bedrijf: str | None = None) -> bool:
	"""Of het onderdeel op dit pad (`voorraad/magazijn/scanner`) te gebruiken is: op deze omgeving, en met een bedrijf
	erbij ook bij dat bedrijf."""
	o, stand = _Omgeving(bedrijf), None
	stappen = _volg(pad)
	for eigen, onderdeel in stappen:
		stand = _stand(onderdeel, stand, o.gekozen, o.apps)
		if bedrijf and stand in (AAN, ALTIJD) and not o.aan_bij(onderdeel, eigen, bedrijf):
			return False
	return bool(stappen) and stand in (AAN, ALTIJD)


@frappe.whitelist(methods=["POST"])
def zet_bij_bedrijf(bedrijf: str, pad: str, aan: int | str | bool = 1) -> dict:
	"""Zet een onderdeel bij één bedrijf aan of uit. Er gaat niets weg: het bedrijf gebruikt het onderdeel alleen niet
	(meer). Wat op de omgeving uit staat, zet je daar eerst aan."""
	frappe.only_for("System Manager")
	if not frappe.db.exists("Company", bedrijf):
		frappe.throw(_("Bedrijf {0} bestaat niet").format(bedrijf))
	stappen = _volg(pad)
	if not stappen:
		frappe.throw(_("Onbekend onderdeel {0}").format(pad))
	wil_aan = frappe.utils.cint(aan) == 1
	o, stand = _Omgeving(bedrijf), None
	for eigen, onderdeel in stappen:
		stand = _stand(onderdeel, stand, o.gekozen, o.apps)
		if eigen != stappen[-1][0] and stand in (AAN, ALTIJD) and not o.aan_bij(onderdeel, eigen, bedrijf):
			frappe.throw(_("{0} staat bij dit bedrijf uit; zet dat eerst aan").format(onderdeel["titel"]))
	if stand not in (AAN, ALTIJD):
		frappe.throw(_("{0} staat op deze omgeving niet aan").format(stappen[-1][1]["titel"]))
	from openaec_bouw import bedrijfsinstellingen

	bedrijfsinstellingen.voor(bedrijf)
	veld = stappen[-1][1].get("per_bedrijf")
	if veld:
		frappe.db.set_value("Bedrijfsinstellingen", bedrijf, veld, 1 if wil_aan else 0)
	else:
		paden = uit_bij(bedrijf)
		paden.discard(pad) if wil_aan else paden.add(pad)
		frappe.db.set_value("Bedrijfsinstellingen", bedrijf, VELD_UIT, "\n".join(sorted(paden)))
	return {"bedrijf": bedrijf, "pad": pad, "aan": wil_aan}
