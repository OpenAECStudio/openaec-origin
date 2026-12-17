"""Tekeningen voor het demonstratiebedrijf: eenvoudig, maar op schaal en in echte formaten.

Bij een project hoort een tekeningenset. Deze module tekent er een uit een paar maten van het gebouw (soort, breedte,
diepte, bouwlagen): de situatie, de plattegrond van de begane grond, de gevels en een doorsnede, en naar het vak van
het bedrijf een funderingsplan (constructeur), een installatietekening (installateur) of een sondeerplan.

Een tekening is een `Blad`: lijnen, cirkels en teksten in meters, op lagen. Hetzelfde blad gaat eruit als

- **SVG** op A3 met kader en onderhoek, om in de browser te bekijken;
- **DXF** (R12, alleen lijnen, cirkels en tekst, op lagen) op ware grootte in millimeters, om in een CAD-programma te
  openen en verder te tekenen;
- en alle bladen van een project samen als één **pdf** (`als_pdf`).

Dezelfde naam geeft dezelfde tekening. Alles is verzonnen: er is geen ontwerp, alleen iets dat op een tekening lijkt.
"""

import math
import random
from html import escape

A3 = (420.0, 297.0)
MARGE = 10.0
ONDERHOEK = (180.0, 42.0)
SCHALEN = (20, 50, 100, 150, 200, 250, 500, 1000, 2000)
# laag → (lijndikte in mm op papier, kleur, streepjes, DXF-kleur)
LAGEN = {
	"wand": (0.5, "#111", "", 7),
	"dun": (0.18, "#333", "", 8),
	"as": (0.13, "#b00", "6 2 1 2", 1),
	"maat": (0.13, "#06c", "", 5),
	"tekst": (0.13, "#111", "", 7),
	"perceel": (0.35, "#080", "8 3", 3),
	"terrein": (0.13, "#777", "", 9),
	"installatie": (0.3, "#c50", "", 30),
	"constructie": (0.35, "#70a", "", 6),
	"sondering": (0.3, "#a00", "", 1),
}


class Blad:
	"""Eén tekening: een nummer, een titel en wat erop staat, in meters met de y-as omhoog."""

	def __init__(self, nummer: str, titel: str):
		self.nummer, self.titel = nummer, titel
		self.lijnen: list[tuple] = []  # (x1, y1, x2, y2, laag)
		self.cirkels: list[tuple] = []  # (x, y, straal, laag)
		self.teksten: list[tuple] = []  # (x, y, hoogte in m, tekst, laag, midden)

	def lijn(self, x1, y1, x2, y2, laag="dun"):
		self.lijnen.append((x1, y1, x2, y2, laag))

	def veelhoek(self, punten, laag="dun", dicht=True):
		for a, b in zip(punten, punten[1:] + (punten[:1] if dicht else [])):
			self.lijn(*a, *b, laag)

	def rechthoek(self, x, y, b, h, laag="dun"):
		self.veelhoek([(x, y), (x + b, y), (x + b, y + h), (x, y + h)], laag)

	def wand(self, x, y, b, h, dikte=0.3):
		"""Een buitenwand als twee rechthoeken."""
		self.rechthoek(x, y, b, h, "wand")
		self.rechthoek(x + dikte, y + dikte, b - 2 * dikte, h - 2 * dikte, "wand")

	def cirkel(self, x, y, straal, laag="dun"):
		self.cirkels.append((x, y, straal, laag))

	def tekst(self, x, y, tekst, hoogte=0.25, laag="tekst", midden=False):
		self.teksten.append((x, y, hoogte, str(tekst), laag, midden))

	def maat(self, x1, y1, x2, y2, afstand=1.0):
		"""Een maatlijn evenwijdig aan de lijn, met de maat in millimeters."""
		lengte = math.hypot(x2 - x1, y2 - y1)
		if lengte < 0.01:
			return
		nx, ny = -(y2 - y1) / lengte * afstand, (x2 - x1) / lengte * afstand
		self.lijn(x1 + nx, y1 + ny, x2 + nx, y2 + ny, "maat")
		for x, y in ((x1, y1), (x2, y2)):
			self.lijn(x + nx * 0.7, y + ny * 0.7, x + nx * 1.2, y + ny * 1.2, "maat")
		self.tekst((x1 + x2) / 2 + nx * 1.25, (y1 + y2) / 2 + ny * 1.25, f"{round(lengte * 1000):d}", 0.2, "maat", True)

	def omvang(self) -> tuple:
		xs = [v for l in self.lijnen for v in (l[0], l[2])] + [c[0] + s * c[2] for c in self.cirkels for s in (-1, 1)] + [t[0] for t in self.teksten]
		ys = [v for l in self.lijnen for v in (l[1], l[3])] + [c[1] + s * c[2] for c in self.cirkels for s in (-1, 1)] + [t[1] for t in self.teksten]
		return (min(xs), min(ys), max(xs), max(ys)) if xs else (0, 0, 1, 1)

	def schaal(self) -> int:
		x0, y0, x1, y1 = self.omvang()
		ruimte = (A3[0] - 2 * MARGE - 20, A3[1] - 2 * MARGE - ONDERHOEK[1] - 20)
		return next((s for s in SCHALEN if (x1 - x0) * 1000 / s <= ruimte[0] and (y1 - y0) * 1000 / s <= ruimte[1]), SCHALEN[-1])


# --- uitvoer ----------------------------------------------------------------------------------------------------


def als_svg(blad: Blad, kop: dict) -> str:
	"""Het blad op A3 met kader en onderhoek. `kop`: project, code, bedrijf, opdrachtgever, datum, fase, status."""
	s = blad.schaal()
	x0, y0, x1, y1 = blad.omvang()
	f = 1000 / s  # meters naar millimeters op papier
	veld_b, veld_h = A3[0] - 2 * MARGE, A3[1] - 2 * MARGE - ONDERHOEK[1]
	dx = MARGE + (veld_b - (x1 - x0) * f) / 2 - x0 * f
	dy = MARGE + (veld_h + (y1 - y0) * f) / 2 + y0 * f

	def px(x):
		return round(x * f + dx, 2)

	def py(y):
		return round(dy - y * f, 2)

	uit = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {A3[0]:g} {A3[1]:g}" width="{A3[0]:g}mm" height="{A3[1]:g}mm" font-family="Arial, Helvetica, sans-serif">', f'<rect width="{A3[0]:g}" height="{A3[1]:g}" fill="#fff"/>']
	per_laag: dict[str, list] = {}
	for l in blad.lijnen:
		per_laag.setdefault(l[4], []).append(f"M{px(l[0])} {py(l[1])}L{px(l[2])} {py(l[3])}")
	for laag, paden in per_laag.items():
		dikte, kleur, streep, _ = LAGEN[laag]
		uit.append(f'<path d="{"".join(paden)}" fill="none" stroke="{kleur}" stroke-width="{dikte}" stroke-linecap="round"{f" stroke-dasharray=\'{streep}\'" if streep else ""}/>')
	for x, y, r, laag in blad.cirkels:
		dikte, kleur, _, _ = LAGEN[laag]
		uit.append(f'<circle cx="{px(x)}" cy="{py(y)}" r="{round(r * f, 2)}" fill="none" stroke="{kleur}" stroke-width="{dikte}"/>')
	for x, y, h, tekst, laag, midden in blad.teksten:
		grootte = max(1.8, round(h * f, 2))
		uit.append(f'<text x="{px(x)}" y="{py(y)}" font-size="{grootte}" fill="{LAGEN[laag][1]}"{" text-anchor=\'middle\'" if midden else ""}>{escape(tekst)}</text>')
	# Kader en onderhoek.
	uit.append(f'<rect x="{MARGE}" y="{MARGE}" width="{veld_b}" height="{A3[1] - 2 * MARGE}" fill="none" stroke="#111" stroke-width="0.5"/>')
	ox, oy = A3[0] - MARGE - ONDERHOEK[0], A3[1] - MARGE - ONDERHOEK[1]
	uit.append(f'<rect x="{ox}" y="{oy}" width="{ONDERHOEK[0]}" height="{ONDERHOEK[1]}" fill="#fff" stroke="#111" stroke-width="0.5"/>')
	for y in (12, 22, 32):
		uit.append(f'<path d="M{ox} {oy + y}h{ONDERHOEK[0]}" stroke="#111" stroke-width="0.18"/>')
	uit.append(f'<path d="M{ox + 110} {oy + 22}v20M{ox + 145} {oy + 22}v20" stroke="#111" stroke-width="0.18"/>')

	def veld(x, y, label, waarde, groot=3.2):
		uit.append(f'<text x="{ox + x}" y="{oy + y - 5.5}" font-size="1.8" fill="#666">{escape(label)}</text><text x="{ox + x}" y="{oy + y - 1.5}" font-size="{groot}" fill="#111">{escape(str(waarde or ""))[:70]}</text>')

	veld(2, 12, "Project", kop.get("project"), 3.6)
	veld(2, 22, "Onderdeel", blad.titel, 3.6)
	veld(2, 32, "Opdrachtgever", kop.get("opdrachtgever"))
	veld(112, 32, "Fase", kop.get("fase"))
	veld(147, 32, "Status", kop.get("status"))
	veld(2, 42, kop.get("bedrijf") or "", kop.get("code"))
	veld(112, 42, "Schaal / datum", f"1:{s}  {kop.get('datum') or ''}")
	veld(147, 42, "Tekening", blad.nummer, 4.2)
	uit.append("</svg>")
	return "".join(uit)


def als_dxf(blad: Blad) -> str:
	"""Het blad als DXF R12 op ware grootte in millimeters: lagen, lijnen, cirkels en tekst."""
	r = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "9", "$INSUNITS", "70", "4", "0", "ENDSEC", "0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LAYER", "70", str(len(LAGEN))]
	for laag, (_d, _k, _s, kleur) in LAGEN.items():
		r += ["0", "LAYER", "2", laag.upper(), "70", "0", "62", str(kleur), "6", "CONTINUOUS"]
	r += ["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]

	def mm(v):
		return f"{v * 1000:.1f}"

	for x1, y1, x2, y2, laag in blad.lijnen:
		r += ["0", "LINE", "8", laag.upper(), "10", mm(x1), "20", mm(y1), "11", mm(x2), "21", mm(y2)]
	for x, y, straal, laag in blad.cirkels:
		r += ["0", "CIRCLE", "8", laag.upper(), "10", mm(x), "20", mm(y), "40", mm(straal)]
	for x, y, h, tekst, laag, midden in blad.teksten:
		schoon = tekst.encode("ascii", "replace").decode().replace("?", "-")
		r += ["0", "TEXT", "8", laag.upper(), "10", mm(x), "20", mm(y), "40", mm(h), "1", schoon, *(["72", "1", "11", mm(x), "21", mm(y)] if midden else [])]
	r += ["0", "ENDSEC", "0", "EOF"]
	return "\n".join(r) + "\n"


def als_pdf(svgs: list[str]) -> bytes:
	"""Alle bladen als één pdf, elk blad een liggende A3."""
	from weasyprint import HTML

	paginas = "".join(f'<div class="blad">{svg}</div>' for svg in svgs)
	return HTML(string=f"<html><head><style>@page {{ size: A3 landscape; margin: 0 }} body {{ margin: 0 }} .blad {{ page-break-after: always }} .blad:last-child {{ page-break-after: auto }} svg {{ display: block }}</style></head><body>{paginas}</body></html>").write_pdf()


# --- wat er getekend wordt ----------------------------------------------------------------------------------------


def gebouw(naam: str, type_: str = "") -> dict:
	"""De maten van het gebouw van een project, afgeleid uit de naam. Dezelfde naam geeft hetzelfde gebouw."""
	rng = random.Random(naam)
	laag = naam.lower()
	aantal = next((int(w) for w in laag.split() if w.isdigit()), 0)
	if "woning" in laag or "woonhuis" in laag or "portiek" in laag:
		n = min(max(aantal, 1), 8) if aantal else 1
		return {"soort": "rij", "woningen": n, "b": round(5.4 * n, 1), "d": 9.6, "lagen": 2 if "portiek" not in laag else 4, "laaghoogte": 2.9, "kap": "portiek" not in laag, "totaal": aantal or 1}
	if "hal" in laag or "fabriek" in laag or "pakhuis" in laag or "parkeer" in laag:
		return {"soort": "hal", "b": rng.choice([30.0, 36.0, 48.0, 60.0]), "d": rng.choice([18.0, 24.0, 30.0]), "lagen": 1, "laaghoogte": rng.choice([6.5, 8.0]), "kap": False, "stramien": 6.0}
	return {"soort": "blok", "b": rng.choice([24.0, 30.0, 36.0, 42.0]), "d": rng.choice([13.2, 14.4, 15.6]), "lagen": rng.choice([1, 2, 2, 3]), "laaghoogte": 3.3, "kap": False, "stramien": 3.6 if type_ != "school" else 7.2}


RUIMTEN_BLOK = ["Entree", "Spreekkamer", "Kantoor", "Kantoor", "Overleg", "Pantry", "Toiletten", "Berging", "Techniek", "Kantoor", "Archief", "Trappenhuis"]


def plattegrond(g: dict, nummer="B-02") -> Blad:
	b = Blad(nummer, "Plattegrond begane grond")
	B, D = g["b"], g["d"]
	b.wand(0, 0, B, D)
	if g["soort"] == "rij":
		w = B / g["woningen"]
		for i in range(g["woningen"]):
			x = i * w
			if i:
				b.lijn(x - 0.12, 0.3, x - 0.12, D - 0.3, "wand")
				b.lijn(x + 0.12, 0.3, x + 0.12, D - 0.3, "wand")
			# Hal met trap, keuken aan de voorzijde, woonkamer aan de tuin.
			b.lijn(x + 2.1, 0.3, x + 2.1, 3.9, "dun")
			b.lijn(x + 0.3 if not i else x + 0.12, 3.9, x + w - 0.3, 3.9, "dun")
			for t in range(8):
				b.lijn(x + 0.4, 1.2 + t * 0.28, x + 1.4, 1.2 + t * 0.28, "dun")
			b.lijn(x + 0.8, 0, x + 1.7, 0, "dun")  # voordeur
			b.rechthoek(x + 2.6, -0.05, w - 3.4, 0.4, "dun")  # raam keuken
			b.rechthoek(x + 0.9, D - 0.35, w - 1.8, 0.4, "dun")  # pui woonkamer
			b.tekst(x + 1.05, 0.7, "Hal", 0.22, midden=True)
			b.tekst(x + (w + 2.1) / 2, 2.0, "Keuken", 0.25, midden=True)
			b.tekst(x + w / 2, 6.6, "Woonkamer", 0.28, midden=True)
			b.tekst(x + w / 2, D + 0.5, f"Woning {i + 1}", 0.25, midden=True)
			b.maat(x, 0, x + w, 0, -1.2)
	elif g["soort"] == "hal":
		s = g["stramien"]
		n = round(B / s)
		for i in range(n + 1):
			b.lijn(i * s, -1.5, i * s, D + 1.5, "as")
			b.cirkel(i * s, -2.0, 0.4, "as")
			b.tekst(i * s, -2.12, str(i + 1), 0.3, "as", True)
			for y in (0.15, D - 0.15):
				b.rechthoek(i * s - 0.15 if 0 < i < n else (0 if i == 0 else B - 0.3), y - 0.15, 0.3, 0.3, "constructie")
		for j, y in enumerate((0, D)):
			b.lijn(-1.5, y, B + 1.5, y, "as")
			b.cirkel(-2.0, y, 0.4, "as")
			b.tekst(-2.0, y - 0.12, "AB"[j], 0.3, "as", True)
		kantoor = min(2 * s, B / 4)
		b.lijn(kantoor, 0.3, kantoor, D - 0.3, "wand")
		b.lijn(0.3, D / 2, kantoor, D / 2, "dun")
		b.tekst(kantoor / 2, D * 0.75, "Kantoor", 0.4, midden=True)
		b.tekst(kantoor / 2, D * 0.25, "Kantine", 0.4, midden=True)
		b.tekst((B + kantoor) / 2, D / 2, "Bedrijfshal", 0.6, midden=True)
		for i in range(2, n, 2):
			b.rechthoek(i * s + 1.0, -0.1, 4.0, 0.5, "dun")  # overheaddeur
			b.tekst(i * s + 3.0, -0.9, "overheaddeur 4000", 0.22, midden=True)
		b.maat(0, D, B, D, 3.0)
	else:
		s, gang = g["stramien"], 2.1
		yg = (D - gang) / 2
		b.lijn(0.3, yg, B - 0.3, yg, "wand")
		b.lijn(0.3, yg + gang, B - 0.3, yg + gang, "wand")
		n = max(2, round(B / s))
		for i in range(1, n):
			x = i * B / n
			b.lijn(x, 0.3, x, yg, "dun")
			b.lijn(x, yg + gang, x, D - 0.3, "dun")
		for i in range(n):
			x = (i + 0.5) * B / n
			b.tekst(x, yg / 2, RUIMTEN_BLOK[i % len(RUIMTEN_BLOK)], 0.3, midden=True)
			b.tekst(x, yg + gang + yg / 2, RUIMTEN_BLOK[(i + 5) % len(RUIMTEN_BLOK)], 0.3, midden=True)
			b.rechthoek(x - 0.9, -0.05, 1.8, 0.4, "dun")
			b.rechthoek(x - 0.9, D - 0.35, 1.8, 0.4, "dun")
		b.tekst(B / 2, D / 2 - 0.1, "Gang", 0.3, midden=True)
		b.maat(0, D, B, D, 1.5)
	b.maat(0, 0, 0, D, 1.5 if g["soort"] != "hal" else 3.5)
	b.maat(0, 0, B, 0, -2.4 if g["soort"] == "rij" else -3.5)
	return b


def situatie(g: dict, straat: str, plaats: str, rng: random.Random, nummer="B-01") -> Blad:
	b = Blad(nummer, "Situatie")
	B, D = g["b"], g["d"]
	voor, zij, achter = rng.choice([5.0, 6.0, 8.0]), rng.choice([3.0, 4.5, 6.0, 10.0]), rng.choice([9.0, 12.0, 18.0])
	pb, pd = B + 2 * zij, D + voor + achter
	b.rechthoek(-zij, -voor, pb, pd, "perceel")
	b.rechthoek(0, 0, B, D, "wand")
	for i in range(0, int(B) + 1, 2):  # arcering van het gebouw
		b.lijn(i, 0, min(B, i + D), min(D, B - i) if i + D > B else D, "terrein")
	b.tekst(B / 2, D / 2, "NIEUWBOUW" if g["soort"] != "blok" else "GEBOUW", 0.9, midden=True)
	b.lijn(-zij - 8, -voor - 1.5, pb - zij + 8, -voor - 1.5, "terrein")
	b.lijn(-zij - 8, -voor - 7.5, pb - zij + 8, -voor - 7.5, "terrein")
	b.tekst(B / 2, -voor - 5.0, straat, 1.0, "terrein", True)
	for kant in (-1, 1):  # de buren
		x = -zij - 14 if kant < 0 else pb - zij + 2
		b.rechthoek(x, 0, 12, D * 0.8, "terrein")
		b.tekst(x + 6, D * 0.4, "bestaand", 0.6, "terrein", True)
	b.maat(-zij, -voor, pb - zij, -voor, -3.0)
	b.maat(-zij, -voor, -zij, pd - voor, 2.5)
	b.maat(0, 0, 0, -voor, 1.0)
	# Noordpijl.
	nx, ny, hoek = pb - zij + 9, pd - voor - 3, math.radians(rng.choice([0, 15, 30, -20, 45, 90]))
	b.cirkel(nx, ny, 2.0, "dun")
	b.lijn(nx - 1.6 * math.sin(hoek), ny - 1.6 * math.cos(hoek), nx + 1.6 * math.sin(hoek), ny + 1.6 * math.cos(hoek), "wand")
	b.tekst(nx + 2.5 * math.sin(hoek), ny + 2.5 * math.cos(hoek), "N", 0.9, midden=True)
	b.tekst(-zij, pd - voor + 1.5, f"{straat}, {plaats}. Perceel {round(pb * pd)} m², bebouwd {round(B * D)} m².", 0.7)
	return b


def gevels(g: dict, nummer="B-03") -> Blad:
	b = Blad(nummer, "Gevels")
	B, D, n, h = g["b"], g["d"], g["lagen"], g["laaghoogte"]
	hoog = n * h
	for k, (breed, titel) in enumerate(((B, "Voorgevel"), (D, "Zijgevel"))):
		x0 = 0 if not k else B + 8
		b.lijn(x0 - 2, 0, x0 + breed + 2, 0, "wand")  # maaiveld
		b.rechthoek(x0, 0, breed, hoog, "wand")
		if g["kap"]:
			if not k:
				b.rechthoek(x0, hoog, breed, 0.25, "dun")
				b.rechthoek(x0, hoog + 0.25, breed, 3.6, "dun")
			else:
				b.veelhoek([(x0, hoog), (x0 + breed / 2, hoog + 3.85), (x0 + breed, hoog)], "wand", False)
		else:
			b.rechthoek(x0 - 0.1, hoog, breed + 0.2, 0.4, "dun")
		for laag in range(n):
			y = laag * h
			if laag:
				b.lijn(x0, y, x0 + breed, y, "dun")
			stap = 5.4 if g["soort"] == "rij" and not k else (6.0 if g["soort"] == "hal" else 3.6)
			for i in range(max(1, int(breed / stap))):
				x = x0 + (i + 0.5) * breed / max(1, int(breed / stap))
				if g["soort"] == "hal" and not k and laag == 0 and i % 2:
					b.rechthoek(x - 2.0, 0, 4.0, 4.2, "dun")
				else:
					b.rechthoek(x - 0.9, y + 0.9, 1.8, min(1.5, h - 1.4), "dun")
		b.tekst(x0 + breed / 2, -1.6, titel, 0.5, midden=True)
		b.tekst(x0 + breed + 0.4, hoog, f"+{round(hoog * 1000)}", 0.25)
		b.tekst(x0 + breed + 0.4, 0.05, "peil = 0", 0.25)
	return b


def doorsnede(g: dict, nummer="B-04") -> Blad:
	b = Blad(nummer, "Doorsnede A-A")
	D, n, h = g["d"], g["lagen"], g["laaghoogte"]
	b.lijn(-3, 0, D + 3, 0, "dun")
	for x in (0, D - 0.3):
		b.rechthoek(x, -0.8, 0.3, n * h + 0.8, "wand")
		b.rechthoek(x - 0.25, -1.1, 0.8, 0.3, "constructie")  # funderingsstrook
	for laag in range(n + 1):
		y = laag * h
		b.rechthoek(0, y - 0.3, D, 0.3, "wand" if laag else "constructie")
		b.tekst(D + 0.6, y, ("peil = 0" if not laag else f"+{round(y * 1000)}"), 0.25)
		if laag < n:
			b.tekst(D / 2, y + h / 2, ("begane grond" if not laag else f"verdieping {laag}"), 0.3, midden=True)
			b.maat(0, y, 0, y + h - 0.3, 1.2)
	top = n * h
	if g["kap"]:
		b.veelhoek([(-0.4, top), (D / 2, top + 3.85), (D + 0.4, top)], "wand", False)
		b.tekst(D / 2, top + 1.4, "zolder", 0.3, midden=True)
	for x in (D * 0.3, D * 0.7) if g["soort"] != "rij" else ():
		b.lijn(x, -0.8, x, top - 0.3, "as")
	b.tekst(0, -2.0, "Fundering op staal, aanlegniveau 800 onder peil" if g["soort"] == "rij" else "Fundering op palen, zie constructietekening", 0.28)
	return b


def funderingsplan(g: dict, rng: random.Random, nummer="C-01") -> Blad:
	b = Blad(nummer, "Funderingsplan met palen")
	B, D = g["b"], g["d"]
	b.rechthoek(0, 0, B, D, "constructie")
	b.rechthoek(0.5, 0.5, B - 1.0, D - 1.0, "constructie")
	stap = g.get("stramien") or (B / max(1, g.get("woningen", 1)))
	n, nr = max(1, round(B / stap)), 0
	for i in range(n + 1):
		x = min(B - 0.25, max(0.25, i * B / n))
		b.lijn(x, -1.0, x, D + 1.0, "as")
		for y in [0.25, D - 0.25] + ([D / 2] if D > 12 else []):
			nr += 1
			b.cirkel(x, y, 0.2, "constructie")
			b.tekst(x + 0.3, y + 0.25, f"P{nr}", 0.22, "constructie")
		if i:
			b.lijn((i - 1) * B / n, D / 2, x, D / 2, "constructie") if D > 12 else None
	b.maat(0, 0, B, 0, -2.0)
	b.maat(0, 0, 0, D, 2.0)
	b.tekst(0, D + 2.2, f"{nr} prefab betonpalen 250x250, paalpuntniveau {rng.choice([-9.5, -11.0, -12.5, -14.0])} m NAP, rekenwaarde {rng.choice([450, 600, 750])} kN", 0.3)
	return b


def installatie(g: dict, rng: random.Random, nummer="I-01") -> Blad:
	b = plattegrond(g, nummer)
	b.titel = "Installaties begane grond"
	B, D = g["b"], g["d"]
	# Een hoofdleiding over de lengte, met aftakkingen naar afgiftepunten, en de meterkast.
	y = D / 2
	b.lijn(0.8, y, B - 0.8, y, "installatie")
	b.rechthoek(0.5, y - 0.6, 0.9, 1.2, "installatie")
	b.tekst(0.95, y + 0.9, "MK", 0.3, "installatie", True)
	stap = max(2.7, B / max(2, round(B / 4.5)))
	i, nr = 0, 0
	while 1.5 + i * stap < B - 1.0:
		x = 1.5 + i * stap
		for doel in (1.0, D - 1.0):
			nr += 1
			b.lijn(x, y, x, doel, "installatie")
			b.cirkel(x, doel, 0.3, "installatie")
			b.tekst(x + 0.4, doel, rng.choice(["RAD", "VV", "WCD", "LBK"]) + str(nr), 0.2, "installatie")
		i += 1
	b.tekst(0, -5.0 if g["soort"] != "blok" else -4.5, "RAD radiator, VV vloerverwarmingsverdeler, WCD wandcontactdoos, LBK toevoerrooster, MK meterkast", 0.25, "installatie")
	return b


def sondeerplan(g: dict, straat: str, plaats: str, rng: random.Random, nummer="S-01") -> Blad:
	b = situatie(g, straat, plaats, rng, nummer)
	b.titel = "Sondeerlocaties"
	B, D = g["b"], g["d"]
	punten = [(0, 0), (B, 0), (B, D), (0, D), (B / 2, D / 2)] + ([(B / 2, 0), (B / 2, D)] if B > 30 else [])
	for nr, (x, y) in enumerate(punten, start=1):
		b.cirkel(x, y, 0.6, "sondering")
		b.lijn(x - 0.9, y, x + 0.9, y, "sondering")
		b.lijn(x, y - 0.9, x, y + 0.9, "sondering")
		b.tekst(x + 0.9, y + 0.9, f"S{nr:02d}", 0.7, "sondering")
	return b


def set_voor(naam: str, vak: str, straat: str, plaats: str) -> list[Blad]:
	"""De tekeningenset van een project. `vak`: bouw, advies, installatie of sonderingen."""
	rng = random.Random(f"tekening {naam}")
	g = gebouw(naam)
	if vak == "sonderingen":
		return [sondeerplan(g, straat, plaats, rng)]
	bladen = [situatie(g, straat, plaats, rng), plattegrond(g), gevels(g), doorsnede(g)]
	if vak == "advies":
		bladen.append(funderingsplan(g, rng))
	if vak == "installatie":
		bladen = [bladen[0], installatie(g, rng)]
	return bladen
