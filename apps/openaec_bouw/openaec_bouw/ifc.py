"""IFC lezen zonder afhankelijkheden: wat het beheer van een gebouw nodig heeft, niet de geometrie.

`lees(tekst)` geeft van een IFC-bestand (STEP, IFC 2x3 of IFC 4) de ruimtelijke boom (locatie, gebouw, bouwlaag,
ruimte), de elementen die erin staan, en per ding de eigenschappen, hoeveelheden, het type, de classificatie (NL/SfB)
en de zone. Alleen de regels van de soorten die daarvoor nodig zijn worden ontleed; de geometrie blijft tekst.

Ook hier: `rd_naar_wgs` en `wgs_naar_rd` (de benaderingsformules van het Rijksdriehoeksstelsel, goed tot op een meter)
en `globalid` (de 22 tekens waarin IFC een UUID schrijft).
"""

import re
import uuid

# Eén regel `#12=IFCWALL(...);`; tekst tussen aanhalingstekens mag haakjes en puntkomma's bevatten.
_REGEL = re.compile(r"#(\d+)\s*=\s*([A-Za-z0-9_]+)\s*\(((?:'(?:[^']|'')*'|[^';])*)\)\s*;")
_TEKEN = re.compile(
	r"\s*(?:(?P<tekst>'(?:[^']|'')*')|(?P<ref>#\d+)|(?P<leeg>[$*])|(?P<keuze>\.[A-Za-z0-9_]+\.)"
	r"|(?P<getal>[-+]?\d+\.?\d*(?:[eE][-+]?\d+)?)|(?P<naam>[A-Za-z0-9_]+)(?=\s*\()|(?P<open>\()|(?P<dicht>\))|(?P<komma>,))"
)
_X2 = re.compile(r"\\X2\\((?:[0-9A-Fa-f]{4})+)\\X0\\")
_X4 = re.compile(r"\\X4\\((?:[0-9A-Fa-f]{8})+)\\X0\\")
_X = re.compile(r"\\X\\([0-9A-Fa-f]{2})")
_S = re.compile(r"\\S\\(.)")

RUIMTELIJK = ("IFCSITE", "IFCBUILDING", "IFCBUILDINGSTOREY", "IFCSPACE")
# De schil van een gebouw: wel in het model, standaard geen beheerobject.
SCHIL = {
	"IFCWALL", "IFCWALLSTANDARDCASE", "IFCWALLELEMENTEDCASE", "IFCSLAB", "IFCSLABSTANDARDCASE", "IFCSLABELEMENTEDCASE",
	"IFCBEAM", "IFCBEAMSTANDARDCASE", "IFCCOLUMN", "IFCCOLUMNSTANDARDCASE", "IFCMEMBER", "IFCMEMBERSTANDARDCASE",
	"IFCPLATE", "IFCPLATESTANDARDCASE", "IFCROOF", "IFCCOVERING", "IFCFOOTING", "IFCPILE", "IFCSTAIR", "IFCSTAIRFLIGHT",
	"IFCRAMP", "IFCRAMPFLIGHT", "IFCRAILING", "IFCCURTAINWALL", "IFCBUILDINGELEMENTPROXY", "IFCBUILDINGELEMENTPART",
	"IFCREINFORCINGBAR", "IFCREINFORCINGMESH", "IFCOPENINGELEMENT", "IFCVIRTUALELEMENT", "IFCANNOTATION", "IFCGRID",
	"IFCELEMENTASSEMBLY", "IFCFURNISHINGELEMENT", "IFCFURNITURE", "IFCGEOGRAPHICELEMENT", "IFCBEARING", "IFCCHIMNEY",
	"IFCSHADINGDEVICE", "IFCMECHANICALFASTENER", "IFCFASTENER", "IFCDISCRETEACCESSORY", "IFCTENDON", "IFCTENDONANCHOR",
}


class Ref(int):
	"""Verwijzing naar een andere regel (`#12`)."""


class Keuze(str):
	"""Een keuzewaarde (`.ELEMENT.`), zonder de punten."""


def _tekst(ruw: str) -> str:
	t = ruw[1:-1].replace("''", "'")
	if "\\" not in t:
		return t
	t = _X2.sub(lambda m: "".join(chr(int(m.group(1)[i : i + 4], 16)) for i in range(0, len(m.group(1)), 4)), t)
	t = _X4.sub(lambda m: "".join(chr(int(m.group(1)[i : i + 8], 16)) for i in range(0, len(m.group(1)), 8)), t)
	t = _X.sub(lambda m: chr(int(m.group(1), 16)), t)
	t = _S.sub(lambda m: chr(ord(m.group(1)) + 128), t)
	return t.replace("\\\\", "\\")


def ontleed(argumenten: str) -> list:
	"""De argumenten van één regel als lijst. Een getypeerde waarde (`IFCLABEL('x')`) wordt de waarde zelf."""
	stapel, nu, pos, getypeerd = [], [], 0, []
	while pos < len(argumenten):
		m = _TEKEN.match(argumenten, pos)
		if not m:
			if argumenten[pos:].strip():
				raise ValueError(f"Onleesbare IFC-regel bij: {argumenten[pos : pos + 40]!r}")
			break
		pos = m.end()
		soort = m.lastgroup
		if soort == "tekst":
			nu.append(_tekst(m.group("tekst")))
		elif soort == "ref":
			nu.append(Ref(m.group("ref")[1:]))
		elif soort == "leeg":
			nu.append(None)
		elif soort == "keuze":
			k = m.group("keuze")[1:-1]
			nu.append({"T": True, "F": False, "U": None}.get(k, Keuze(k)))
		elif soort == "getal":
			g = m.group("getal")
			nu.append(float(g) if any(c in g for c in ".eE") else int(g))
		elif soort == "naam":
			getypeerd.append(len(stapel))
		elif soort == "open":
			stapel.append(nu)
			nu = []
		elif soort == "dicht":
			klaar, nu = nu, stapel.pop()
			if getypeerd and getypeerd[-1] == len(stapel):
				getypeerd.pop()
				nu.append(klaar[0] if klaar else None)
			else:
				nu.append(klaar)
	return nu


class Bestand:
	"""De regels van een IFC-bestand, per nummer en per soort; argumenten worden pas ontleed als ze gevraagd worden."""

	def __init__(self, tekst: str):
		kop, _, gegevens = tekst.partition("DATA;")
		m = re.search(r"FILE_SCHEMA\s*\(\s*\(\s*'([^']+)'", kop)
		self.schema = (m.group(1) if m else "").upper()
		self.ruw: dict[int, tuple[str, str]] = {}
		self.per_soort: dict[str, list[int]] = {}
		self._klaar: dict[int, list] = {}
		for m in _REGEL.finditer(gegevens):
			nr, soort = int(m.group(1)), m.group(2).upper()
			self.ruw[nr] = (soort, m.group(3))
			self.per_soort.setdefault(soort, []).append(nr)

	def soort(self, nr: int) -> str:
		return self.ruw[nr][0] if nr in self.ruw else ""

	def arg(self, nr: int) -> list:
		if nr not in self._klaar:
			self._klaar[nr] = ontleed(self.ruw[nr][1]) if nr in self.ruw else []
		return self._klaar[nr]

	def a(self, nr: int, i: int):
		"""Argument `i` van regel `nr`, of `None` als de regel korter is."""
		argumenten = self.arg(nr)
		return argumenten[i] if i < len(argumenten) else None

	def van(self, *soorten: str):
		for s in soorten:
			yield from self.per_soort.get(s, [])


def _graden(waarde) -> float | None:
	"""`(52, 30, 45, 123456)` (graden, minuten, seconden, miljoensten) als decimale graden."""
	if not isinstance(waarde, list) or not waarde:
		return None
	delen = [float(x or 0) for x in waarde] + [0, 0, 0]
	return round(delen[0] + delen[1] / 60 + delen[2] / 3600 + delen[3] / 3600e6, 7)


def _waarde(w):
	if isinstance(w, bool):
		return "ja" if w else "nee"
	if isinstance(w, float):
		return f"{w:.6g}"
	if isinstance(w, list):
		return ", ".join(_waarde(x) for x in w if x is not None)
	return "" if w is None else str(w)


def _eigenschappen(b: Bestand, definitie: int) -> list[dict]:
	"""De regels van één `IfcPropertySet` of `IfcElementQuantity`: set, naam, waarde."""
	soort, uit = b.soort(definitie), []
	set_naam = b.a(definitie, 2) or ""
	if soort == "IFCPROPERTYSET":
		for p in b.a(definitie, 4) or []:
			ps = b.soort(p)
			if ps == "IFCPROPERTYSINGLEVALUE":
				w = b.a(p, 2)
			elif ps == "IFCPROPERTYENUMERATEDVALUE":
				w = b.a(p, 2)
			elif ps == "IFCPROPERTYLISTVALUE":
				w = b.a(p, 2)
			elif ps == "IFCPROPERTYBOUNDEDVALUE":
				w = [b.a(p, 3), b.a(p, 2)]
			else:
				continue
			if w is None or w == []:
				continue
			uit.append({"set": set_naam, "naam": b.a(p, 0) or "", "waarde": _waarde(w), "ruw": w})
	elif soort == "IFCELEMENTQUANTITY":
		for q in b.a(definitie, 5) or []:
			if not b.soort(q).startswith("IFCQUANTITY"):
				continue
			w = b.a(q, 3)
			if w is None:
				continue
			uit.append({"set": set_naam, "naam": b.a(q, 0) or "", "waarde": _waarde(w), "ruw": w})
	return uit


def lees(tekst: str, schil: bool = False) -> dict:
	"""Leest een IFC-bestand. Geeft terug:

	- `schema`, `project` (globalid, naam), `kaart` (RD-coördinaten uit `IfcMapConversion`, als die er is);
	- `ruimtelijk`: locaties, gebouwen, bouwlagen en ruimten, ouders vóór kinderen, elk met `ouder` (globalid);
	- `elementen`: de dingen in het gebouw, elk met `in` (globalid van de ruimte of bouwlaag).

	Met `schil=True` ook wanden, vloeren, daken en dergelijke als element."""
	b = Bestand(tekst)
	if not b.ruw:
		raise ValueError("Dit is geen IFC-bestand (STEP): er staan geen regels in.")

	# Eigenschappen en hoeveelheden per ding; het type en de eigenschappen van het type.
	per_ding: dict[int, list[dict]] = {}
	for r in b.van("IFCRELDEFINESBYPROPERTIES"):
		definitie = b.a(r, 5)
		if not isinstance(definitie, Ref):
			continue
		regels = _eigenschappen(b, definitie)
		if regels:
			for ding in b.a(r, 4) or []:
				per_ding.setdefault(ding, []).extend(regels)
	type_van: dict[int, int] = {}
	for r in b.van("IFCRELDEFINESBYTYPE"):
		for ding in b.a(r, 4) or []:
			type_van[ding] = b.a(r, 5)
	type_eigenschappen: dict[int, list[dict]] = {}

	def van_type(t: int) -> list[dict]:
		if t not in type_eigenschappen:
			type_eigenschappen[t] = [e for d in (b.a(t, 5) or []) if isinstance(d, Ref) for e in _eigenschappen(b, d)]
		return type_eigenschappen[t]

	# Classificatie (NL/SfB en andere) per ding.
	classificatie: dict[int, list[dict]] = {}
	for r in b.van("IFCRELASSOCIATESCLASSIFICATION"):
		c = b.a(r, 5)
		if not isinstance(c, Ref) or b.soort(c) != "IFCCLASSIFICATIONREFERENCE":
			continue
		bron = b.a(c, 3)
		regel = {
			"code": b.a(c, 1) or "",
			"naam": b.a(c, 2) or "",
			"bron": (b.a(bron, 3) if b.soort(bron) == "IFCCLASSIFICATION" else "") or "" if isinstance(bron, Ref) else "",
		}
		for ding in b.a(r, 4) or []:
			classificatie.setdefault(ding, []).append(regel)

	# Zones: een ruimte hoort bij een `IfcZone`.
	zone: dict[int, str] = {}
	for r in b.van("IFCRELASSIGNSTOGROUP"):
		groep = b.a(r, 6)
		if isinstance(groep, Ref) and b.soort(groep) == "IFCZONE":
			for ding in b.a(r, 4) or []:
				zone[ding] = b.a(groep, 2) or ""

	# De boom: delen (`IfcRelAggregates`) en wat erin staat (`IfcRelContainedInSpatialStructure`).
	ouder: dict[int, int] = {}
	for r in b.van("IFCRELAGGREGATES"):
		geheel = b.a(r, 4)
		for deel in b.a(r, 5) or []:
			ouder[deel] = geheel
	staat_in: dict[int, int] = {}
	for r in b.van("IFCRELCONTAINEDINSPATIALSTRUCTURE"):
		plek = b.a(r, 5)
		for ding in b.a(r, 4) or []:
			staat_in[ding] = plek

	def adres(nr) -> dict:
		if not isinstance(nr, Ref) or b.soort(nr) != "IFCPOSTALADDRESS":
			return {}
		return {
			"straat": ", ".join(x for x in (b.a(nr, 4) or []) if x),
			"plaats": b.a(nr, 6) or "",
			"postcode": b.a(nr, 8) or "",
			"land": b.a(nr, 9) or "",
		}

	def basis(nr: int) -> dict:
		return {
			"nr": nr,
			"klasse": b.soort(nr),
			"globalid": b.a(nr, 0) or "",
			"naam": b.a(nr, 2) or "",
			"omschrijving": b.a(nr, 3) or "",
			"objecttype": b.a(nr, 4) or "",
			"eigenschappen": per_ding.get(nr, []),
			"classificatie": classificatie.get(nr, []),
		}

	def diepte(nr: int) -> int:
		d, gezien = 0, set()
		while nr in ouder and nr not in gezien:
			gezien.add(nr)
			nr = ouder[nr]
			d += 1
		return d

	ruimtelijk, nr_naar_id = [], {}
	for nr in sorted(b.van(*RUIMTELIJK), key=lambda n: (diepte(n), n)):
		ding = basis(nr)
		klasse = ding["klasse"]
		ding["lange_naam"] = b.a(nr, 7) or ""
		boven = ouder.get(nr)
		while boven is not None and b.soort(boven) not in RUIMTELIJK:
			boven = ouder.get(boven)
		ding["ouder"] = nr_naar_id.get(boven)
		if klasse == "IFCSITE":
			ding.update(breedte=_graden(b.a(nr, 9)), lengte=_graden(b.a(nr, 10)), hoogte=b.a(nr, 11), kadaster=b.a(nr, 12) or "", adres=adres(b.a(nr, 13)))
		elif klasse == "IFCBUILDING":
			ding["adres"] = adres(b.a(nr, 11))
		elif klasse == "IFCBUILDINGSTOREY":
			ding["peil"] = b.a(nr, 9)
		elif klasse == "IFCSPACE":
			ding["zone"] = zone.get(nr, "")
			soort = b.a(nr, 9)
			ding["soort"] = str(soort) if isinstance(soort, Keuze) and soort not in ("NOTDEFINED", "USERDEFINED", "INTERNAL", "EXTERNAL") else ""
		nr_naar_id[nr] = ding["globalid"]
		ruimtelijk.append(ding)

	elementen = []
	for nr, plek in staat_in.items():
		klasse = b.soort(nr)
		if not klasse or klasse in RUIMTELIJK or (not schil and klasse in SCHIL):
			continue
		ding = basis(nr)
		while plek is not None and b.soort(plek) not in RUIMTELIJK:
			plek = ouder.get(plek)
		ding["in"] = nr_naar_id.get(plek)
		ding["tag"] = b.a(nr, 7) if isinstance(b.a(nr, 7), str) and not isinstance(b.a(nr, 7), Keuze) else ""
		soort = b.a(nr, 8)
		ding["soort"] = str(soort) if isinstance(soort, Keuze) and soort not in ("NOTDEFINED", "USERDEFINED") else ""
		t = type_van.get(nr)
		ding["type"] = (b.a(t, 2) or "") if isinstance(t, Ref) else ""
		if isinstance(t, Ref):
			# Van het type: alles wat het ding zelf niet al zegt, en de classificatie als het ding er geen heeft.
			eigen = {(e["set"], e["naam"]) for e in ding["eigenschappen"]}
			ding["eigenschappen"] = ding["eigenschappen"] + [e for e in van_type(t) if (e["set"], e["naam"]) not in eigen]
			ding["classificatie"] = ding["classificatie"] or classificatie.get(t, [])
		elementen.append(ding)

	project = next(iter(b.van("IFCPROJECT")), None)
	kaart = None
	for nr in b.van("IFCMAPCONVERSION"):
		crs = b.a(nr, 1)
		kaart = {"x": b.a(nr, 2), "y": b.a(nr, 3), "hoogte": b.a(nr, 4), "crs": (b.a(crs, 0) or "") if isinstance(crs, Ref) else ""}
	return {
		"schema": b.schema,
		"project": {"globalid": b.a(project, 0) or "", "naam": b.a(project, 2) or b.a(project, 5) or ""} if project else {"globalid": "", "naam": ""},
		"kaart": kaart,
		"ruimtelijk": ruimtelijk,
		"elementen": elementen,
	}


def eigenschap(ding: dict, set_naam: str, *namen: str):
	"""De ruwe waarde van de eerste eigenschap met een van deze namen in deze set (set op het begin van de naam)."""
	for e in ding.get("eigenschappen", []):
		if e["set"].startswith(set_naam) and e["naam"] in namen:
			return e["ruw"]
	return None


# --- GlobalId --------------------------------------------------------------------------------------------------------

_TEKENS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"


def globalid(sleutel: str | uuid.UUID | None = None) -> str:
	"""Een IFC-GlobalId (22 tekens). Met een tekst als sleutel steeds dezelfde uitkomst; zonder een nieuwe."""
	u = sleutel if isinstance(sleutel, uuid.UUID) else (uuid.uuid5(uuid.NAMESPACE_URL, sleutel) if sleutel else uuid.uuid4())
	n = u.int
	return "".join(_TEKENS[(n >> (6 * i)) & 63] for i in range(21, -1, -1))


# --- Rijksdriehoeksstelsel ----------------------------------------------------------------------------------------

_K = {(0, 1): 3235.65389, (2, 0): -32.58297, (0, 2): -0.24750, (2, 1): -0.84978, (0, 3): -0.06550, (2, 2): -0.01709, (1, 0): -0.00738, (4, 0): 0.00530, (2, 3): -0.00039, (4, 1): 0.00033, (1, 1): -0.00012}
_L = {(1, 0): 5260.52916, (1, 1): 105.94684, (1, 2): 2.45656, (3, 0): -0.81885, (1, 3): 0.05594, (3, 1): -0.05607, (0, 1): 0.01199, (3, 2): -0.00256, (1, 4): 0.00128, (0, 2): 0.00022, (2, 0): -0.00022, (5, 0): 0.00026}
_R = {(0, 1): 190094.945, (1, 1): -11832.228, (2, 1): -114.221, (0, 3): -32.391, (1, 0): -0.705, (3, 1): -2.340, (1, 3): -0.608, (0, 2): -0.008, (2, 3): 0.148}
_T = {(1, 0): 309056.544, (0, 2): 3638.893, (2, 0): 73.077, (1, 2): -157.984, (3, 0): 59.788, (0, 1): 0.433, (2, 2): -6.439, (1, 1): -0.032, (0, 4): 0.092, (1, 4): -0.054}


def rd_naar_wgs(x: float, y: float) -> tuple[float, float]:
	"""RD (EPSG:28992) naar breedte en lengte (WGS 84), benadering tot op ongeveer een meter."""
	dx, dy = (x - 155000) * 1e-5, (y - 463000) * 1e-5
	breedte = 52.15517440 + sum(k * dx**p * dy**q for (p, q), k in _K.items()) / 3600
	lengte = 5.38720621 + sum(k * dx**p * dy**q for (p, q), k in _L.items()) / 3600
	return round(breedte, 7), round(lengte, 7)


def wgs_naar_rd(breedte: float, lengte: float) -> tuple[float, float]:
	"""Breedte en lengte (WGS 84) naar RD (EPSG:28992), benadering tot op ongeveer een meter."""
	df, dl = 0.36 * (breedte - 52.15517440), 0.36 * (lengte - 5.38720621)
	x = 155000 + sum(k * df**p * dl**q for (p, q), k in _R.items())
	y = 463000 + sum(k * df**p * dl**q for (p, q), k in _T.items())
	return round(x, 2), round(y, 2)
