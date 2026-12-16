"""Vormen uit een IFC-bestand, voor de eenvoudige 3D-weergave in het werkscherm Vastgoed.

`vormen(tekst)` geeft per ding in het model (wand, vloer, ruimte, lamp) een net van driehoeken in de coördinaten van het
model, in meters, met de kleur uit het model, het `GlobalId` en de bouwlaag waar het bij hoort. Eigen code, zonder
afhankelijkheden, net als `ifc.py`.

Dit is geen volledige geometriekern. Getekend worden: uitgetrokken profielen (`IfcExtrudedAreaSolid` met een rechthoek,
cirkel of gesloten lijn; staalprofielen als hun omhullende rechthoek), vlakkenmodellen (`IfcFacetedBrep`,
`IfcTriangulatedFaceSet`, `IfcPolygonalFaceSet`, de oppervlaktemodellen) en herhaalde vormen (`IfcMappedItem`). Van een
uitsnijding (`IfcBooleanResult`) wordt de vorm zonder de uitsnijding getekend; gaten in een profiel of vlak, bogen en
gebogen oppervlakken niet. Wat niet getekend kon worden telt mee in `niet_getekend`.
"""

import math

from .ifc import Bestand, Ref

# Meer dan dit wordt niet naar de browser gestuurd; de rest telt als niet getekend.
MAX_DRIEHOEKEN = 600_000

EEN = ((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0))

# Zonder kleur in het model: een rustige tint per soort.
TINT = {
	"IFCSPACE": ((0.62, 0.78, 0.90), 0.65),
	"IFCWALL": ((0.86, 0.82, 0.76), 0.0),
	"IFCWALLSTANDARDCASE": ((0.86, 0.82, 0.76), 0.0),
	"IFCCURTAINWALL": ((0.70, 0.84, 0.90), 0.6),
	"IFCWINDOW": ((0.70, 0.84, 0.90), 0.6),
	"IFCPLATE": ((0.70, 0.84, 0.90), 0.6),
	"IFCDOOR": ((0.60, 0.45, 0.32), 0.0),
	"IFCSLAB": ((0.75, 0.75, 0.73), 0.0),
	"IFCROOF": ((0.45, 0.30, 0.26), 0.0),
	"IFCBEAM": ((0.55, 0.57, 0.60), 0.0),
	"IFCCOLUMN": ((0.55, 0.57, 0.60), 0.0),
}
STANDAARD = ((0.80, 0.80, 0.80), 0.0)
NIET_TEKENEN = {"IFCOPENINGELEMENT", "IFCSITE", "IFCBUILDING", "IFCBUILDINGSTOREY", "IFCVIRTUALELEMENT", "IFCGRID", "IFCANNOTATION"}
# Staalprofielen als rechthoek: (index van de breedte, index van de hoogte).
OMHULLEND = {"IFCISHAPEPROFILEDEF": (3, 4), "IFCASYMMETRICISHAPEPROFILEDEF": (3, 4), "IFCUSHAPEPROFILEDEF": (4, 3), "IFCLSHAPEPROFILEDEF": (4, 3), "IFCTSHAPEPROFILEDEF": (4, 3), "IFCCSHAPEPROFILEDEF": (4, 3), "IFCZSHAPEPROFILEDEF": (4, 3)}


# --- rekenen ---------------------------------------------------------------------------------------------------------


def _maal(a, b):
	"""Eerst `b`, dan `a` (beide 3 × 4)."""
	return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) + (a[i][3] if j == 3 else 0.0) for j in range(4)) for i in range(3))


def _op(m, p):
	return (
		m[0][0] * p[0] + m[0][1] * p[1] + m[0][2] * p[2] + m[0][3],
		m[1][0] * p[0] + m[1][1] * p[1] + m[1][2] * p[2] + m[1][3],
		m[2][0] * p[0] + m[2][1] * p[1] + m[2][2] * p[2] + m[2][3],
	)


def _norm(v):
	lengte = math.sqrt(sum(c * c for c in v))
	return tuple(c / lengte for c in v) if lengte > 1e-12 else None


def _kruis(a, b):
	return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _stelsel(oorsprong, z, x, schaal=1.0):
	"""Een assenstelsel als matrix: de z-as en de richting van de x-as, loodrecht gemaakt."""
	z = _norm(z or (0.0, 0.0, 1.0)) or (0.0, 0.0, 1.0)
	x = x or (1.0, 0.0, 0.0)
	langs = sum(a * b for a, b in zip(x, z, strict=True))
	x = _norm(tuple(a - langs * b for a, b in zip(x, z, strict=True))) or _norm(_kruis((0.0, 1.0, 0.0), z)) or (1.0, 0.0, 0.0)
	y = _kruis(z, x)
	return tuple((x[i] * schaal, y[i] * schaal, z[i] * schaal, oorsprong[i]) for i in range(3))


def _binnen(p, a, b, c) -> bool:
	d1 = (p[0] - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (p[1] - b[1])
	d2 = (p[0] - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (p[1] - c[1])
	d3 = (p[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (p[1] - a[1])
	return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


def driehoeken(p: list) -> list[tuple[int, int, int]]:
	"""Een veelhoek in het platte vlak (lijst van (x, y)) in driehoeken, linksom; ook als hij niet bol is."""
	n = len(p)
	if n < 3:
		return []
	oppervlak = sum(p[i][0] * p[(i + 1) % n][1] - p[(i + 1) % n][0] * p[i][1] for i in range(n))
	rij = list(range(n)) if oppervlak > 0 else list(range(n - 1, -1, -1))
	uit, wacht = [], 0
	while len(rij) > 3 and wacht < len(rij):
		a, b, c = rij[0], rij[1], rij[2]
		hoek = (p[b][0] - p[a][0]) * (p[c][1] - p[a][1]) - (p[b][1] - p[a][1]) * (p[c][0] - p[a][0])
		if hoek > 1e-12 and not any(_binnen(p[q], p[a], p[b], p[c]) for q in rij[3:]):
			uit.append((a, b, c))
			del rij[1]
			wacht = 0
		else:
			rij.append(rij.pop(0))
			wacht += 1
	# Wat overblijft (de laatste driehoek, of een veelhoek die zichzelf snijdt) als waaier.
	uit.extend((rij[0], rij[i], rij[i + 1]) for i in range(1, len(rij) - 1))
	return uit


def vlak(punten: list) -> list[tuple[int, int, int]]:
	"""Een vlakke veelhoek in de ruimte in driehoeken, met behoud van de draairichting."""
	n = len(punten)
	if n < 3:
		return []
	if n == 3:
		return [(0, 1, 2)]
	nx = sum((punten[i][1] - punten[(i + 1) % n][1]) * (punten[i][2] + punten[(i + 1) % n][2]) for i in range(n))
	ny = sum((punten[i][2] - punten[(i + 1) % n][2]) * (punten[i][0] + punten[(i + 1) % n][0]) for i in range(n))
	nz = sum((punten[i][0] - punten[(i + 1) % n][0]) * (punten[i][1] + punten[(i + 1) % n][1]) for i in range(n))
	grootste = max(range(3), key=lambda i: abs((nx, ny, nz)[i]))
	# Kijk langs de as waar het vlak het meest loodrecht op staat; spiegel niet.
	if grootste == 2:
		plat = [(q[0], q[1]) for q in punten] if nz > 0 else [(q[1], q[0]) for q in punten]
	elif grootste == 0:
		plat = [(q[1], q[2]) for q in punten] if nx > 0 else [(q[2], q[1]) for q in punten]
	else:
		plat = [(q[2], q[0]) for q in punten] if ny > 0 else [(q[0], q[2]) for q in punten]
	return driehoeken(plat)


# --- het model -------------------------------------------------------------------------------------------------------


class _Vormen:
	def __init__(self, b: Bestand):
		self.b = b
		self._plaatsing: dict[int, tuple] = {}
		self.kleur: dict[int, tuple] = {}
		self.niet_getekend = 0
		for nr in b.van("IFCSTYLEDITEM"):
			ding = b.a(nr, 0)
			if isinstance(ding, Ref):
				stijl = self._stijl(b.a(nr, 1) or [])
				if stijl:
					self.kleur[ding] = stijl

	def _stijl(self, stijlen, diepte=0):
		b = self.b
		for s in stijlen:
			if not isinstance(s, Ref) or diepte > 4:
				continue
			soort = b.soort(s)
			if soort == "IFCPRESENTATIONSTYLEASSIGNMENT":
				gevonden = self._stijl(b.a(s, 0) or [], diepte + 1)
			elif soort == "IFCSURFACESTYLE":
				gevonden = self._stijl(b.a(s, 2) or [], diepte + 1)
			elif soort in ("IFCSURFACESTYLESHADING", "IFCSURFACESTYLERENDERING"):
				tint = b.a(s, 0)
				if not isinstance(tint, Ref) or b.soort(tint) != "IFCCOLOURRGB":
					continue
				doorzicht = b.a(s, 1)
				gevonden = (tuple(float(b.a(tint, i) or 0) for i in (1, 2, 3)), float(doorzicht) if isinstance(doorzicht, (int, float)) else 0.0)
			else:
				continue
			if gevonden:
				return gevonden
		return None

	def punt(self, nr, n=3):
		c = self.b.a(nr, 0) if isinstance(nr, Ref) else None
		if not isinstance(c, list):
			return None
		c = [float(x) for x in c[:n]]
		return tuple(c + [0.0] * (n - len(c)))

	def richting(self, nr):
		return self.punt(nr) if isinstance(nr, Ref) else None

	def stelsel(self, nr):
		"""`IfcAxis2Placement3D` of `IfcAxis2Placement2D` als matrix."""
		b = self.b
		if not isinstance(nr, Ref):
			return EEN
		oorsprong = self.punt(b.a(nr, 0)) or (0.0, 0.0, 0.0)
		if b.soort(nr) == "IFCAXIS2PLACEMENT2D":
			return _stelsel(oorsprong, None, self.richting(b.a(nr, 1)))
		return _stelsel(oorsprong, self.richting(b.a(nr, 1)), self.richting(b.a(nr, 2)))

	def plaatsing(self, nr):
		"""`IfcLocalPlacement`, met alles waar het ten opzichte van staat."""
		if not isinstance(nr, Ref) or self.b.soort(nr) != "IFCLOCALPLACEMENT":
			return EEN
		if nr not in self._plaatsing:
			self._plaatsing[nr] = EEN  # een kring in het model loopt hier dood
			self._plaatsing[nr] = _maal(self.plaatsing(self.b.a(nr, 0)), self.stelsel(self.b.a(nr, 1)))
		return self._plaatsing[nr]

	def lijn(self, nr, diepte=0) -> list:
		"""De punten van een kromme in het platte vlak; bogen worden koorden."""
		b, soort = self.b, self.b.soort(nr) if isinstance(nr, Ref) else ""
		if soort == "IFCPOLYLINE":
			return [p for p in (self.punt(q, 2) for q in b.a(nr, 0) or []) if p]
		if soort == "IFCINDEXEDPOLYCURVE":
			lijst = b.a(b.a(nr, 0), 0) if isinstance(b.a(nr, 0), Ref) else None
			punten = [tuple(float(c) for c in q[:2]) for q in lijst or []]
			stukken = b.a(nr, 1)
			if not stukken:
				return punten
			uit = []
			for stuk in stukken:
				for i in stuk if isinstance(stuk, list) else []:
					if isinstance(i, int) and 0 < i <= len(punten) and (not uit or uit[-1] != punten[i - 1]):
						uit.append(punten[i - 1])
			return uit
		if soort == "IFCCOMPOSITECURVE" and diepte < 4:
			uit = []
			for deel in b.a(nr, 0) or []:
				stuk = self.lijn(b.a(deel, 2), diepte + 1) if isinstance(deel, Ref) else []
				if b.a(deel, 1) is False:
					stuk = stuk[::-1]
				uit.extend(p for p in stuk if not uit or uit[-1] != p)
			return uit
		return []

	def profiel(self, nr) -> list:
		"""De buitenrand van een profiel als punten (x, y)."""
		b, soort = self.b, self.b.soort(nr) if isinstance(nr, Ref) else ""
		if soort in ("IFCARBITRARYCLOSEDPROFILEDEF", "IFCARBITRARYPROFILEDEFWITHVOIDS"):
			rand = self.lijn(b.a(nr, 2))
		else:
			if soort in ("IFCRECTANGLEPROFILEDEF", "IFCROUNDEDRECTANGLEPROFILEDEF", "IFCRECTANGLEHOLLOWPROFILEDEF"):
				breedte, hoogte = b.a(nr, 3), b.a(nr, 4)
			elif soort in OMHULLEND:
				breedte, hoogte = (b.a(nr, i) for i in OMHULLEND[soort])
			elif soort in ("IFCCIRCLEPROFILEDEF", "IFCCIRCLEHOLLOWPROFILEDEF"):
				breedte = hoogte = None
			else:
				return []
			if breedte is None:
				straal = float(b.a(nr, 3) or 0)
				rand = [(straal * math.cos(i * math.pi / 8), straal * math.sin(i * math.pi / 8)) for i in range(16)] if straal else []
			elif isinstance(breedte, (int, float)) and isinstance(hoogte, (int, float)):
				rand = [(-breedte / 2, -hoogte / 2), (breedte / 2, -hoogte / 2), (breedte / 2, hoogte / 2), (-breedte / 2, hoogte / 2)]
			else:
				return []
			m = self.stelsel(b.a(nr, 2))
			rand = [_op(m, (x, y, 0.0))[:2] for x, y in rand]
		if len(rand) > 1 and rand[0] == rand[-1]:
			rand = rand[:-1]
		return rand if len(rand) >= 3 else []

	def _vlakken(self, lussen, m, net) -> bool:
		"""Vlakken (elk een lijst punten) in het net zetten."""
		punten, hoeken = net
		for lus in lussen:
			if len(lus) < 3:
				continue
			basis = len(punten)
			punten.extend(_op(m, p) for p in lus)
			hoeken.extend((basis + a, basis + b, basis + c) for a, b, c in vlak(lus))
		return bool(lussen)

	def _schil(self, nr) -> list:
		"""De vlakken van een `IfcClosedShell` of `IfcOpenShell`: alleen de buitenrand van elk vlak."""
		b, uit = self.b, []
		for v in b.a(nr, 0) or []:
			for grens in b.a(v, 0) or [] if isinstance(v, Ref) else []:
				if not isinstance(grens, Ref) or b.soort(grens) == "IFCFACEBOUND":
					continue  # een gat in het vlak
				lus = b.a(grens, 0)
				if isinstance(lus, Ref) and b.soort(lus) == "IFCPOLYLOOP":
					punten = [p for p in (self.punt(q) for q in b.a(lus, 0) or []) if p]
					uit.append(punten if b.a(grens, 1) is not False else punten[::-1])
		return uit

	def ding(self, nr, m, net, diepte=0):
		"""Eén vorm in het net zetten. Geeft de kleur terug als de vorm er een heeft, `False` als hij niet getekend is."""
		b = self.b
		if not isinstance(nr, Ref) or diepte > 8:
			return False
		soort, kleur = b.soort(nr), self.kleur.get(nr)
		if soort == "IFCEXTRUDEDAREASOLID":
			rand, hoogte = self.profiel(b.a(nr, 0)), b.a(nr, 3)
			if not rand or not isinstance(hoogte, (int, float)):
				return False
			richting = _norm(self.richting(b.a(nr, 2)) or (0.0, 0.0, 1.0)) or (0.0, 0.0, 1.0)
			m = _maal(m, self.stelsel(b.a(nr, 1)))
			onder = [(x, y, 0.0) for x, y in rand]
			boven = [(x + richting[0] * hoogte, y + richting[1] * hoogte, richting[2] * hoogte) for x, y in rand]
			if sum(rand[i][0] * rand[(i + 1) % len(rand)][1] - rand[(i + 1) % len(rand)][0] * rand[i][1] for i in range(len(rand))) < 0:
				onder, boven = onder[::-1], boven[::-1]
			n = len(onder)
			zijden = [[onder[i], onder[(i + 1) % n], boven[(i + 1) % n], boven[i]] for i in range(n)]
			ok = self._vlakken([onder[::-1], boven, *zijden], m, net)
		elif soort in ("IFCFACETEDBREP", "IFCFACETEDBREPWITHVOIDS"):
			ok = self._vlakken(self._schil(b.a(nr, 0)) if isinstance(b.a(nr, 0), Ref) else [], m, net)
		elif soort in ("IFCSHELLBASEDSURFACEMODEL", "IFCFACEBASEDSURFACEMODEL"):
			lussen = []
			for deel in b.a(nr, 0) or []:
				if isinstance(deel, Ref) and b.soort(deel) == "IFCCONNECTEDFACESET" or b.soort(deel) in ("IFCOPENSHELL", "IFCCLOSEDSHELL"):
					lussen.extend(self._schil(deel))
			ok = self._vlakken(lussen, m, net)
		elif soort in ("IFCTRIANGULATEDFACESET", "IFCPOLYGONALFACESET"):
			lijst = b.a(b.a(nr, 0), 0) if isinstance(b.a(nr, 0), Ref) else None
			punten = [tuple(float(c) for c in q[:3]) for q in lijst or []]
			if soort == "IFCTRIANGULATEDFACESET":
				vlakken = b.a(nr, 3) or []
			else:
				vlakken = [b.a(v, 0) or [] for v in b.a(nr, 2) or [] if isinstance(v, Ref)]
			lussen = [[punten[i - 1] for i in v] for v in vlakken if isinstance(v, list) and all(isinstance(i, int) and 0 < i <= len(punten) for i in v)]
			ok = self._vlakken(lussen, m, net)
		elif soort == "IFCMAPPEDITEM":
			bron, doel = b.a(nr, 0), b.a(nr, 1)
			if not isinstance(bron, Ref) or not isinstance(b.a(bron, 1), Ref):
				return False
			m = _maal(_maal(m, self._operator(doel)), self.stelsel(b.a(bron, 0)))
			ok = False
			for deel in b.a(b.a(bron, 1), 3) or []:
				gevonden = self.ding(deel, m, net, diepte + 1)
				ok = ok or gevonden is not False
				kleur = kleur or (gevonden if isinstance(gevonden, tuple) else None)
		elif soort in ("IFCBOOLEANCLIPPINGRESULT", "IFCBOOLEANRESULT"):
			gevonden = self.ding(b.a(nr, 1), m, net, diepte + 1)
			ok, kleur = gevonden is not False, kleur or (gevonden if isinstance(gevonden, tuple) else None)
		else:
			return False
		return (kleur or True) if ok else False

	def _operator(self, nr):
		"""`IfcCartesianTransformationOperator3D`: assen, oorsprong en schaal."""
		b = self.b
		if not isinstance(nr, Ref):
			return EEN
		x, y, z = self.richting(b.a(nr, 0)) or (1.0, 0.0, 0.0), self.richting(b.a(nr, 1)), self.richting(b.a(nr, 4))
		z = z or (_kruis(x, y) if y else (0.0, 0.0, 1.0))
		schaal = b.a(nr, 3)
		return _stelsel(self.punt(b.a(nr, 2)) or (0.0, 0.0, 0.0), z, x, float(schaal) if isinstance(schaal, (int, float)) and schaal else 1.0)


def vormen(tekst: str) -> dict:
	"""De vormen van een IFC-model. Geeft terug:

	- `dingen`: per ding `id` (GlobalId), `klasse`, `laag` (GlobalId van de bouwlaag), `kleur` (r, g, b van 0 tot 1),
	  `doorzicht` (0 tot 1), `p` (x, y, z achter elkaar, in meters) en `i` (drie nummers per driehoek);
	- `lagen`: de bouwlagen met `id`, `naam` en `peil`, van onder naar boven;
	- `kaart`: de ligging uit `IfcMapConversion` (x, y, hoogte, de richting van de x-as en het stelsel), als die er is;
	- `doos`: de kleinste en grootste x, y en z; `niet_getekend`: het aantal dingen waar geen vorm van gemaakt kon worden."""
	b = Bestand(tekst)
	if not b.ruw:
		raise ValueError("Dit is geen IFC-bestand (STEP): er staan geen regels in.")
	v = _Vormen(b)

	meter = 1.0
	for nr in b.van("IFCSIUNIT"):
		if b.a(nr, 1) == "LENGTHUNIT":
			meter = {"MILLI": 0.001, "CENTI": 0.01, "DECI": 0.1}.get(b.a(nr, 2) or "", 1.0)

	ouder: dict[int, int] = {}
	for r in b.van("IFCRELAGGREGATES"):
		for deel in b.a(r, 5) or []:
			ouder[deel] = b.a(r, 4)
	staat_in: dict[int, int] = {}
	for r in b.van("IFCRELCONTAINEDINSPATIALSTRUCTURE"):
		for ding in b.a(r, 4) or []:
			staat_in[ding] = b.a(r, 5)

	def laag(nr):
		for _ in range(20):
			if nr is None:
				return None
			if b.soort(nr) == "IFCBUILDINGSTOREY":
				return b.a(nr, 0)
			nr = staat_in.get(nr, ouder.get(nr))
		return None

	dingen, doos, totaal, afgebroken = [], [math.inf] * 3 + [-math.inf] * 3, 0, False
	for nr in sorted(set(staat_in) | set(ouder)):
		klasse = b.soort(nr)
		vorm = b.a(nr, 6)
		if not klasse or klasse in NIET_TEKENEN or not isinstance(vorm, Ref) or b.soort(vorm) != "IFCPRODUCTDEFINITIONSHAPE":
			continue
		if afgebroken:
			v.niet_getekend += 1
			continue
		weergaven = [w for w in b.a(vorm, 2) or [] if isinstance(w, Ref)]
		gekozen = [w for w in weergaven if b.a(w, 1) in ("Body", "Facetation")] or [w for w in weergaven if b.a(w, 1) is None and b.a(w, 2) not in ("Curve2D", "BoundingBox")]
		m = v.plaatsing(b.a(nr, 5))
		net, kleur = ([], []), None
		for w in gekozen:
			for deel in b.a(w, 3) or []:
				gevonden = v.ding(deel, m, net)
				kleur = kleur or (gevonden if isinstance(gevonden, tuple) else None)
		punten, hoeken = net
		if not hoeken:
			v.niet_getekend += 1
			continue
		totaal += len(hoeken)
		afgebroken = totaal > MAX_DRIEHOEKEN
		tint, doorzicht = kleur or TINT.get(klasse, STANDAARD)
		plat = []
		for p in punten:
			for as_ in range(3):
				c = round(p[as_] * meter, 3)
				plat.append(c)
				doos[as_], doos[as_ + 3] = min(doos[as_], c), max(doos[as_ + 3], c)
		dingen.append({
			"id": b.a(nr, 0) or "",
			"klasse": klasse,
			"naam": b.a(nr, 2) or "",
			"laag": laag(nr),
			"kleur": [round(c, 3) for c in tint],
			"doorzicht": round(doorzicht, 2),
			"p": plat,
			"i": [i for h in hoeken for i in h],
		})

	lagen = sorted(({"id": b.a(nr, 0) or "", "naam": b.a(nr, 2) or "", "peil": float(b.a(nr, 9) or 0) * meter} for nr in b.van("IFCBUILDINGSTOREY")), key=lambda r: r["peil"])
	kaart = None
	for nr in b.van("IFCMAPCONVERSION"):
		crs = b.a(nr, 1)
		kaart = {
			"x": b.a(nr, 2), "y": b.a(nr, 3), "hoogte": b.a(nr, 4) or 0.0,
			"as_x": b.a(nr, 5) if isinstance(b.a(nr, 5), (int, float)) else 1.0, "as_y": b.a(nr, 6) if isinstance(b.a(nr, 6), (int, float)) else 0.0,
			"crs": (b.a(crs, 0) or "") if isinstance(crs, Ref) else "",
		}
	return {"dingen": dingen, "lagen": lagen, "kaart": kaart, "doos": doos if dingen else None, "niet_getekend": v.niet_getekend, "afgebroken": afgebroken}
