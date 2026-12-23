"""De boom van mogelijkheden: alles wat Origin kan, in takken, met per onderdeel of het aan staat.

De boom staat in `mogelijkheden.json`: takken (Financiën, Voorraad en inkoop, AI, ...) met onderdelen, en onderdelen
mogen zelf weer onderdelen hebben. Een onderdeel zegt zelf waar het vandaan komt; zonder zo'n bron volgt het zijn
ouder.

- `module`: een module van deze app (`modules/<id>.json`); de beheerder zet haar aan of uit.
- `altijd`: zit in de app en staat op elke omgeving aan.
- `app`: komt uit een andere app op de omgeving (Y-Next, Storage, CRM); aan als die app er staat.
- `gepland`: is er nog niet; de waarde is de versie of de stap uit de routekaart, of leeg.

**Land.** De app is voor de bouw in elk land; een deel is Nederlands (de btw-aangifte, het rekeningschema met RGS, de
Wet ketenaansprakelijkheid, de Wkb, cao's). Zo'n onderdeel heeft `land` (een landcode, of een lijst) en geldt, met
alles eronder, alleen voor een bedrijf in dat land (het land van het bedrijf in ERPNext). Bij een ander bedrijf is de
stand `land`: het staat niet in het menu en `staat_aan` zegt nee. Een bedrijf zonder land telt overal mee.
`docs/lokalisaties.md` zegt wat gedeeld is en wat bij een land hoort.

**Stand per land.** `landen` in het bestand zegt hoe ver een land is: `compleet` (de eigen onderdelen van dat land
zijn er: btw, rekeningschema, loon) of, voor elk land dat er niet staat, `basis` (alles wat voor elk land geldt werkt;
wat per land verschilt komt uit standaard ERPNext). `overzicht` geeft het per land van de bedrijven mee
(`lokalisatie`), zodat een bedrijf buiten Nederland ziet waar het staat in plaats van alleen wat er niet is.

Daarnaast `per_bedrijf` (een vinkje in de Bedrijfsinstellingen: het onderdeel geldt alleen voor bedrijven die het aan
hebben) en `open` (waar het onderdeel te vinden is), en `menu` (de doctypes, pagina's en rapporten in het menu en het overzicht
Bouwbedrijf die bij het onderdeel horen).

**Per bedrijf.** Een omgeving is vaak een groep: een holding met dochters, en niet elk bedrijf gebruikt alles. Wat op
de omgeving aan staat, kan een bedrijf voor zichzelf uitzetten (`zet_bij_bedrijf`); dat staat als pad in de
Bedrijfsinstellingen (`mogelijkheden_uit`). Een onderdeel met `per_bedrijf` werkt andersom: uit tot het bedrijf het
aanzet. Wat bij een bedrijf uit staat, is daar met alles eronder uit. Er gaat niets weg: stamgegevens zijn van de hele
omgeving. `overzicht(bedrijf)` en `staat_aan(pad, bedrijf)` geven de stand bij één bedrijf.
Het menu en het overzicht Bouwbedrijf volgen het bedrijf van de gebruiker (`boot`, `werkruimte`): wat dat bedrijf uit
heeft staan, staat er niet in. Dat is alleen het menu; de rechten blijven zoals ze zijn.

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
AAN, UIT, ALTIJD, ONTBREEKT, KOMT, LAND = "aan", "uit", "altijd", "ontbreekt", "komt", "land"
# Het veld in de Bedrijfsinstellingen met wat een bedrijf uitzette: één pad per regel.
VELD_UIT = "mogelijkheden_uit"

# Een soort bedrijf zet in één keer uit wat zo'n bedrijf niet gebruikt (de rest blijft aan), en zet de vinkjes per
# bedrijf die erbij horen. Daarna kiest het bedrijf per onderdeel zelf verder; er gaat nooit iets weg.
_BOUWPLAATS = ["projecten/uitvoering", "projecten/aannemerij", "projecten/vergunningen", "projecten/kwaliteitsborging"]
# KAM hoort bij elk bedrijf met personeel (de RI&E is verplicht, ISO 9001 kan overal); een kantoor heeft alleen geen
# bouwplaats: daar gaan de inspecties, de toolboxen, het afval, het V&G-plan en de TRA uit.
_KANTOOR = ["projecten/veiligheid/inspecties", "projecten/veiligheid/toolbox", "projecten/veiligheid/afval", "projecten/veiligheid/vg-plan", "projecten/veiligheid/tra"]
BEDRIJFSTYPEN = {
	# Bouwt: bijna alles, behalve het ontwerpwerk van een bureau; houdt een magazijn bij.
	"Aannemer": {"uit": ["projecten/ontwerp"], "aan": ["voorraadbeheer"]},
	# Installeert in de werken van anderen: uitvoering en onderhanden werk, zonder eigen vergunningen of borging.
	"Installateur": {"uit": ["projecten/ontwerp", "projecten/aannemerij", "projecten/vergunningen", "projecten/kwaliteitsborging", "vastgoed/vastgoed"]},
	# Ontwerpt en vraagt vergunningen aan; staat niet op de bouwplaats.
	"Ingenieurs- of adviesbureau": {"uit": ["projecten/uitvoering", "projecten/aannemerij", "projecten/kwaliteitsborging", *_KANTOOR, "vastgoed/vastgoed"]},
	"Architect": {"uit": ["projecten/uitvoering", "projecten/aannemerij", "projecten/kwaliteitsborging", *_KANTOOR, "projecten/onderhanden-werk", "vastgoed/vastgoed"]},
	# Veldwerk per opdracht.
	"Geotechniek en sonderingen": {"uit": ["projecten/ontwerp", "projecten/aannemerij", "projecten/vergunningen", "projecten/kwaliteitsborging", "vastgoed/vastgoed", "website/portaal"]},
	# Verkoop, inkoop en het magazijn; geen bouwprojecten.
	"Handel": {"uit": ["projecten/ontwerp", *_BOUWPLAATS, "projecten/onderhanden-werk", "vastgoed/vastgoed"], "aan": ["voorraadbeheer"]},
	# Verhuur: geen bouwplaats, geen portaal.
	"Materieelverhuur": {"uit": ["projecten/ontwerp", *_BOUWPLAATS, "projecten/onderhanden-werk", "vastgoed/vastgoed", "website/portaal"]},
	# Bestuurt en rekent door: geen projecten, geen bouwplaats, geen klantenportaal. Wel de panden van de groep.
	"Holding": {"uit": ["projecten/projecten", "projecten/ontwerp", *_BOUWPLAATS, *_KANTOOR, "projecten/onderhanden-werk", "website/portaal"]},
}


# De stand van een land: de eigen onderdelen zijn er, of alleen wat voor elk land geldt.
COMPLEET, BASIS = "compleet", "basis"


def landen() -> dict[str, dict]:
	"""De landen met een eigen stand, op landcode; een land dat er niet staat, is `basis`."""
	return json.loads(BESTAND.read_text(encoding="utf-8")).get("landen") or {}


def stand_van_land(code: str) -> str:
	return (landen().get(code) or {}).get("stand") or BASIS


def _lokalisatie(o: "_Omgeving") -> list[dict]:
	"""Per land van de bedrijven (of van het gekozen bedrijf): hoe ver dat land is, hoeveel eigen onderdelen het heeft
	en wat andere landen wel hebben en dit land nog niet. Een bedrijf zonder land staat er niet in."""
	eigen: dict[str, list[str]] = {}
	for tak in boom():
		# Alleen de bovenste onderdelen met een land: wat eronder hangt, hoort erbij.
		def bovenste(onderdelen, geerfd):
			for onderdeel in onderdelen:
				land = _land(onderdeel, geerfd)
				# Wat nog komt, telt niet mee: een land is zo ver als wat er staat.
				if land and not geerfd and _bron(onderdeel) != "gepland":
					for code in land:
						eigen.setdefault(code, []).append(_(onderdeel["titel"]))
				bovenste(onderdeel.get("onderdelen") or [], land)

		bovenste(tak["onderdelen"], _land(tak))
	namen = {(c.code or "").upper(): c.name for c in frappe.get_all("Country", fields=["name", "code"])}
	bedrijven = [o.bedrijf] if o.bedrijf else o.bedrijven
	uit = []
	for code in sorted({o.landen.get(b) for b in bedrijven} - {"", None}):
		elders = sorted({titel for ander, titels in eigen.items() if ander != code for titel in titels} - set(eigen.get(code, [])))
		uit.append(
			{
				"land": code,
				"naam": _(namen.get(code, code)),
				"stand": stand_van_land(code),
				"bedrijven": [b for b in bedrijven if o.landen.get(b) == code],
				"eigen": len(eigen.get(code, [])),
				"elders": elders,
			}
		)
	return uit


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
		# Het land van elk bedrijf als code (NL, DE, BE); leeg als het bedrijf geen land heeft.
		codes = {c.name: (c.code or "").upper() for c in frappe.get_all("Country", fields=["name", "code"])}
		self.landen = {b.name: codes.get(b.country, "") for b in frappe.get_all("Company", fields=["name", "country"])}

	def in_land(self, land: tuple[str, ...], bedrijf: str | None = None) -> bool:
		"""Of een onderdeel van dit land geldt voor het bedrijf; zonder bedrijf: voor minstens één bedrijf van de
		omgeving. Een bedrijf zonder land telt overal mee."""
		if not land:
			return True
		bedrijven = [bedrijf] if bedrijf else self.bedrijven
		return any(not self.landen.get(b) or self.landen[b] in land for b in bedrijven)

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


def _land(onderdeel: dict, geerfd: tuple[str, ...] = ()) -> tuple[str, ...]:
	"""De landen waarvoor het onderdeel geldt: zijn eigen `land`, anders dat van zijn ouder; leeg is elk land."""
	eigen = onderdeel.get("land")
	return tuple(eigen) if isinstance(eigen, list) else (eigen,) if eigen else geerfd


def _beschrijf(onderdeel: dict, pad: tuple[str, ...], ouder: str | None, ouder_bij: dict, o: _Omgeving, land: tuple[str, ...] = ()) -> dict:
	stand = _stand(onderdeel, ouder, o.gekozen, o.apps)
	land = _land(onderdeel, land)
	uit = {k: onderdeel.get(k) for k in ("id", "icoon", "open") if onderdeel.get(k) is not None}
	if land:
		uit["land"] = list(land)
	# De boom is in het Nederlands geschreven; de gebruiker leest hem in zijn eigen taal (`vertaling.py`).
	uit.update({k: _(onderdeel[k]) for k in ("titel", "omschrijving") if onderdeel.get(k)})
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
	bij = {b: ouder_bij.get(b, True) and o.in_land(land, b) and o.aan_bij(onderdeel, pad, b) for b in o.bedrijven} if stand in (AAN, ALTIJD) else None
	if bij is not None and not o.in_land(land, o.bedrijf):
		# Een onderdeel van een ander land: niet uit te zetten en niet aan te zetten, het geldt hier niet.
		stand = LAND
	elif bij is not None and o.bedrijf:
		uit["bij_bedrijf"] = bij[o.bedrijf]
		uit["bedrijf_schakelbaar"] = o.beheerder and ouder_bij.get(o.bedrijf, True)
		if not bij[o.bedrijf]:
			stand = UIT
	elif bij is not None and (onderdeel.get("per_bedrijf") or (len(o.bedrijven) > 1 and not all(bij.values()))):
		uit["bedrijven"] = [{"naam": b, "aan": bij[b]} for b in o.bedrijven]
	uit["stand"] = stand
	# Wat uit staat of ontbreekt, is nergens te openen.
	if stand in (UIT, ONTBREEKT, KOMT, LAND):
		uit.pop("open", None)
	uit["onderdelen"] = [_beschrijf(k, (*pad, k["id"]), stand, bij or {}, o, land) for k in onderdeel.get("onderdelen") or []]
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
		onderdelen = [_beschrijf(k, (tak["id"], k["id"]), None, {}, o, _land(tak)) for k in tak["onderdelen"]]
		takken.append(
			{
				"id": tak["id"],
				"titel": _(tak["titel"]),
				"omschrijving": _(tak["omschrijving"]) if tak.get("omschrijving") else None,
				"icoon": tak.get("icoon"),
				"telling": _tel(onderdelen, {}),
				"onderdelen": onderdelen,
			}
		)
	telling = {}
	for tak in takken:
		for stand, aantal in tak["telling"].items():
			telling[stand] = telling.get(stand, 0) + aantal
	# Het soort bedrijf van het gekozen bedrijf, of van het enige bedrijf van de omgeving.
	doel = o.bedrijf or (o.bedrijven[0] if len(o.bedrijven) == 1 else None)
	soort = frappe.db.get_value("Bedrijfsinstellingen", doel, "bedrijfstype") if doel and frappe.db.has_column("Bedrijfsinstellingen", "bedrijfstype") else None
	return {
		"takken": takken, "telling": telling, "beheerder": o.beheerder, "bedrijven": o.bedrijven, "bedrijf": o.bedrijf, "land": o.landen.get(o.bedrijf) if o.bedrijf else None,
		"bedrijfstypen": list(BEDRIJFSTYPEN), "bedrijfstype": soort, "doel": doel, "lokalisatie": _lokalisatie(o),
	}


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
	o, stand, land = _Omgeving(bedrijf), None, ()
	stappen = _volg(pad)
	for eigen, onderdeel in stappen:
		stand = _stand(onderdeel, stand, o.gekozen, o.apps)
		land = _land(onderdeel, land)
		if not o.in_land(land, bedrijf):
			return False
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
	o, stand, land = _Omgeving(bedrijf), None, ()
	for eigen, onderdeel in stappen:
		stand = _stand(onderdeel, stand, o.gekozen, o.apps)
		land = _land(onderdeel, land)
		if not o.in_land(land, bedrijf):
			frappe.throw(_("{0} hoort bij een ander land dan dat van dit bedrijf").format(_(onderdeel["titel"])))
		if eigen != stappen[-1][0] and stand in (AAN, ALTIJD) and not o.aan_bij(onderdeel, eigen, bedrijf):
			frappe.throw(_("{0} staat bij dit bedrijf uit; zet dat eerst aan").format(_(onderdeel["titel"])))
	if stand not in (AAN, ALTIJD):
		frappe.throw(_("{0} staat op deze omgeving niet aan").format(_(stappen[-1][1]["titel"])))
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


def uit_voor_type(soort: str) -> list[str]:
	"""De onderdelen die bij dit soort bedrijf uit gaan, voor zover de boom ze kent."""
	bekend = {"/".join(pad) for tak in boom() for pad, _ in loop(tak["onderdelen"], (tak["id"],))}
	return sorted(p for p in BEDRIJFSTYPEN[soort]["uit"] if p in bekend)


@frappe.whitelist(methods=["POST"])
def kies_bedrijfstype(bedrijf: str, soort: str) -> dict:
	"""Zet het soort bedrijf en daarmee in één keer wat het bedrijf gebruikt: wat zo'n bedrijf niet nodig heeft gaat
	uit, de rest aan, en de vinkjes die erbij horen gaan aan. Een eerdere keuze per onderdeel wordt overschreven."""
	frappe.only_for("System Manager")
	if not frappe.db.exists("Company", bedrijf):
		frappe.throw(_("Bedrijf {0} bestaat niet").format(bedrijf))
	if soort not in BEDRIJFSTYPEN:
		frappe.throw(_("Onbekend soort bedrijf: {0}").format(soort))
	from openaec_bouw import bedrijfsinstellingen

	bedrijfsinstellingen.voor(bedrijf)
	paden = uit_voor_type(soort)
	waarden = {VELD_UIT: "\n".join(paden), "bedrijfstype": soort}
	waarden.update({veld: 1 for veld in BEDRIJFSTYPEN[soort].get("aan", []) if frappe.db.has_column("Bedrijfsinstellingen", veld)})
	frappe.db.set_value("Bedrijfsinstellingen", bedrijf, waarden)
	return {"bedrijf": bedrijf, "soort": soort, "uit": paden}


# --- het menu en het overzicht volgen het bedrijf ------------------------------------------------------------------

# De zijbalk en de werkruimte van deze app; die van ERPNext zelf blijven zoals ze zijn.
# Dit is de naam van het record; op het scherm heet het Origin (de vertaling zet de naam om).
MENU = "Bouwbedrijf"


def bedrijf_van_gebruiker() -> str | None:
	"""Het bedrijf waarin de gebruiker werkt: zijn standaardbedrijf (Sessie-standaarden), anders dat van de omgeving."""
	return frappe.defaults.get_user_default("Company")


def verborgen_menu(bedrijf: str) -> set[str]:
	"""Wat bij dit bedrijf niet in het menu hoort: de `menu`-regels van elk onderdeel dat het bedrijf uit heeft staan,
	met alles eronder. Wat op de hele omgeving uit staat, telt hier niet: dat menu blijft zoals het was."""
	o, weg = _Omgeving(bedrijf), set()

	def loop(onderdelen, pad, ouder, verborgen, land):
		for onderdeel in onderdelen:
			eigen = (*pad, onderdeel["id"])
			stand = _stand(onderdeel, ouder, o.gekozen, o.apps)
			hier_land = _land(onderdeel, land)
			# Uitgezet door het bedrijf, of van een ander land dan dat van het bedrijf.
			hier = verborgen or (stand in (AAN, ALTIJD) and not (o.in_land(hier_land, bedrijf) and o.aan_bij(onderdeel, eigen, bedrijf)))
			if hier:
				weg.update(onderdeel.get("menu") or [])
			loop(onderdeel.get("onderdelen") or [], eigen, stand, hier, hier_land)

	for tak in boom():
		loop(tak["onderdelen"], (tak["id"],), None, False, ())
	return weg


def _filter_menu(regels: list[dict], weg: set[str]) -> list[dict]:
	"""De regels zonder wat weg moet; een kopje waar niets meer onder staat, gaat mee weg."""
	blijft = [r for r in regels if not (r.get("type") == "Link" and r.get("link_to") in weg)]
	uit = []
	for i, regel in enumerate(blijft):
		if regel.get("type") == "Section Break" and not (i + 1 < len(blijft) and blijft[i + 1].get("child")):
			continue
		uit.append(regel)
	return uit


def boot(bootinfo) -> None:
	"""`extend_bootinfo`: het menu Bouwbedrijf toont alleen wat het bedrijf van de gebruiker aan heeft. Een fout hier
	mag het bureaublad niet tegenhouden."""
	try:
		zijbalk = (bootinfo.get("module_sidebars") or {}).get(MENU)
		bedrijf = bedrijf_van_gebruiker()
		if not zijbalk or not bedrijf:
			return
		weg = verborgen_menu(bedrijf)
		if weg:
			zijbalk["items"] = _filter_menu(zijbalk["items"], weg)
	except Exception:
		frappe.log_error(title="OpenAEC Bouw: menu per bedrijf mislukt")


@frappe.whitelist()
def werkruimte(page: str):
	"""Vervangt `frappe.desk.desktop.get_desktop_page`: het overzicht Bouwbedrijf zonder de snelkoppelingen en links
	van wat het bedrijf van de gebruiker uit heeft staan. Elke andere werkruimte gaat ongewijzigd door."""
	from frappe.desk.desktop import get_desktop_page

	uit = get_desktop_page(page)
	try:
		if uit and frappe.parse_json(page).get("name") == MENU:
			# De teller op een snelkoppeling ("{} Lopend") is tekst van deze app: hij volgt de taal van de gebruiker.
			for snelkoppeling in (uit.get("shortcuts") or {}).get("items") or []:
				if snelkoppeling.get("format"):
					snelkoppeling["format"] = _(snelkoppeling["format"])
		bedrijf = bedrijf_van_gebruiker()
		if not uit or not bedrijf or frappe.parse_json(page).get("name") != MENU:
			return uit
		weg = verborgen_menu(bedrijf)
		if weg:
			uit["shortcuts"]["items"] = [s for s in uit["shortcuts"]["items"] if s.get("link_to") not in weg]
			for kaart in uit["cards"]["items"]:
				kaart["links"] = [k for k in kaart.get("links") or [] if k.get("link_to") not in weg]
			uit["cards"]["items"] = [k for k in uit["cards"]["items"] if k.get("links")]
	except Exception:
		frappe.log_error(title="OpenAEC Bouw: overzicht per bedrijf mislukt")
	return uit
