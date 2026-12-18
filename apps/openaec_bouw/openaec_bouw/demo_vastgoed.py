"""Het vastgoed van het demonstratiebedrijf: vier locaties met zes gebouwen, elk met een eigen IFC-model.

`maak()` zet de portefeuille, de locaties en de percelen in `Location`, schrijft per gebouw een IFC 4-model (bouwlagen,
ruimten, zones, de schil, en de installaties met type, merk, serienummer, garantie, levensduur en NL/SfB-code), bewaart
dat als bestand bij het gebouw en leest het in met `vastgoed.lees_model`, precies zoals een gebruiker dat doet. Daarna
komt erbij wat alleen het beheer weet: conditie, leverancier, vervangingswaarde, huur en energielabel.

De modellen zijn eenvoudig maar echt: ze openen in een IFC-viewer en staan op hun plek (RD-coördinaten). Alle adressen,
nummers en merken zijn verzonnen. Elke `GlobalId` volgt uit de naam, zodat opnieuw maken hetzelfde model geeft.
"""

import datetime
import math
import random

import frappe
from frappe.utils import add_years, getdate, today

from openaec_bouw import ifc, vastgoed
from openaec_bouw.ifc import Keuze, Ref

GROEP = "Noorderkade"
PORTEFEUILLE = f"{GROEP} vastgoed"
VERHUURDER = "Vastgoedbeheer De Stadsgracht BV"
GANG = 2.0  # breedte van de middengang
WAND = 0.3

# Producten: klasse, soort (of een eigen naam met `USERDEFINED`), naam, merk, model, NL/SfB, levensduur in jaren,
# afmetingen (m) en vervangingswaarde. De merken bestaan niet.
PRODUCTEN = {
	"led_paneel": ("IfcLightFixture", "POINTSOURCE", "LED-paneel 60x60", "Lumeno", "Panel 600 36W", ("63.2", "Verlichting; standaard"), 15, (0.6, 0.6, 0.05), 140, {"Pset_LightFixtureTypeCommon": {"TotalWattage": 36.0}}),
	"led_lijn": ("IfcLightFixture", "POINTSOURCE", "LED-lijnarmatuur hal", "Lumeno", "Highbay Line 150W", ("63.2", "Verlichting; standaard"), 15, (1.5, 0.2, 0.1), 420, {"Pset_LightFixtureTypeCommon": {"TotalWattage": 150.0}}),
	"nood": ("IfcLightFixture", "SECURITYLIGHTING", "Noodverlichtingsarmatuur", "Lumeno", "Exit 3h", ("63.3", "Verlichting; noodverlichting"), 10, (0.35, 0.1, 0.15), 180, {}),
	"radiator": ("IfcSpaceHeater", "RADIATOR", "Paneelradiator type 22", "Varmeo", "Compact 22-600-1200", ("56.3", "Warmtedistributie; afgifte"), 30, (1.2, 0.1, 0.6), 320, {"Pset_SpaceHeaterTypeCommon": {"OutputCapacity": 1450.0}}),
	"luchtverhitter": ("IfcSpaceHeater", "CONVECTOR", "Luchtverhitter hal", "Varmeo", "Aero 35", ("56.3", "Warmtedistributie; afgifte"), 20, (0.8, 0.6, 0.7), 2400, {"Pset_SpaceHeaterTypeCommon": {"OutputCapacity": 35000.0}}),
	"temperatuur": ("IfcSensor", "TEMPERATURESENSOR", "Ruimtetemperatuursensor", "Sensiq", "RT-200", ("67.1", "Gebouwbeheervoorzieningen; regelinstallatie"), 12, (0.08, 0.03, 0.08), 95, {}),
	"co2": ("IfcSensor", "CO2SENSOR", "CO₂-sensor", "Sensiq", "AQ-CO2", ("67.1", "Gebouwbeheervoorzieningen; regelinstallatie"), 10, (0.08, 0.03, 0.08), 210, {}),
	"rookmelder": ("IfcSensor", "SMOKESENSOR", "Optische rookmelder", "Sensiq", "FD-O 300", ("64.1", "Communicatie; brandmeldinstallatie"), 10, (0.1, 0.1, 0.05), 85, {}),
	"handmelder": ("IfcAlarm", "MANUALPULLBOX", "Handbrandmelder", "Sensiq", "FD-M 100", ("64.1", "Communicatie; brandmeldinstallatie"), 15, (0.1, 0.05, 0.1), 110, {}),
	"rooster": ("IfcAirTerminal", "DIFFUSER", "Plafondrooster toevoer", "Vento", "Swirl 600", ("57.3", "Luchtbehandeling; distributie"), 30, (0.6, 0.6, 0.1), 160, {}),
	"warmtepomp": ("IfcUnitaryEquipment", "Warmtepomp", "Lucht-water-warmtepomp", "Klimaro", "AW 32 Pro", ("56.1", "Warmteopwekking"), 15, (1.2, 0.9, 1.6), 38500, {"Pset_UnitaryEquipmentTypeCommon": {"Status": "EXISTING"}, "OpenAEC": {"Verwarmingsvermogen (kW)": 32.0, "Koudemiddel": "R290", "Koudemiddelvulling (kg)": 4.2}}),
	"ketel": ("IfcBoiler", "WATER", "Hr-ketel gas", "Varmeo", "Condens 65", ("56.1", "Warmteopwekking"), 15, (0.6, 0.5, 0.9), 6800, {"Pset_BoilerTypeCommon": {"NominalEnergyConsumption": 65000.0}}),
	"lbk": ("IfcUnitaryEquipment", "AIRHANDLER", "Luchtbehandelingskast met wtw", "Vento", "AHU 4000", ("57.1", "Luchtbehandeling; centrale voorziening"), 20, (2.4, 1.2, 1.4), 29500, {"OpenAEC": {"Luchthoeveelheid (m³/h)": 4000.0}}),
	"buffervat": ("IfcTank", "STORAGE", "Buffervat 500 l", "Aquaro", "BV 500", ("56.2", "Warmtedistributie; opslag"), 25, (0.75, 0.75, 1.9), 2100, {}),
	"verdeelkast": ("IfcElectricDistributionBoard", "DISTRIBUTIONBOARD", "Hoofdverdeelkast", "Voltaro", "HVK 250A", ("61.2", "Elektrische installatie; verdeling"), 30, (1.2, 0.4, 2.0), 12500, {"Pset_ElectricDistributionBoardTypeCommon": {"Status": "EXISTING"}}),
	"omvormer": ("IfcTransformer", "INVERTER", "Omvormer zonnestroom", "Voltaro", "Sun 25k", ("61.1", "Elektrische installatie; opwekking"), 12, (0.6, 0.3, 0.7), 3900, {}),
	"pv": ("IfcSolarDevice", "SOLARPANEL", "Zonnestroominstallatie dak", "Voltaro", "Mono 430 Wp", ("61.1", "Elektrische installatie; opwekking"), 25, (12.0, 6.0, 0.15), 24000, {"OpenAEC": {"Aantal panelen": 60, "Vermogen (kWp)": 25.8}}),
	"koelunit": ("IfcUnitaryEquipment", "SPLITSYSTEM", "Koelunit serverruimte", "Klimaro", "Split 7.1", ("55.2", "Koude-opwekking; lokaal"), 12, (1.0, 0.3, 0.35), 4600, {"OpenAEC": {"Koelvermogen (kW)": 7.1, "Koudemiddel": "R32", "Koudemiddelvulling (kg)": 1.6}}),
	"patchkast": ("IfcCommunicationsAppliance", "NETWORKAPPLIANCE", "Patchkast 42U", "Voltaro", "Rack 42U", ("64.6", "Communicatie; data"), 15, (0.8, 0.8, 2.0), 3200, {}),
	"toilet": ("IfcSanitaryTerminal", "TOILETPAN", "Wandcloset", "Aquaro", "WC Rimfree", ("74.1", "Vaste sanitaire voorzieningen"), 25, (0.4, 0.55, 0.4), 640, {}),
	"wastafel": ("IfcSanitaryTerminal", "WASHHANDBASIN", "Wastafel", "Aquaro", "Basin 60", ("74.1", "Vaste sanitaire voorzieningen"), 25, (0.6, 0.45, 0.2), 380, {}),
	"haspel": ("IfcFireSuppressionTerminal", "HOSEREEL", "Brandslanghaspel 30 m", "Pyrosafe", "Reel 30", ("66.2", "Brandbestrijding; blusmiddelen"), 20, (0.7, 0.25, 0.7), 690, {}),
	"blusser": ("IfcFireSuppressionTerminal", "Brandblusser", "Schuimblusser 6 l", "Pyrosafe", "Foam 6", ("66.2", "Brandbestrijding; blusmiddelen"), 20, (0.18, 0.18, 0.55), 95, {}),
	"lift": ("IfcTransportElement", "ELEVATOR", "Personenlift 630 kg", "Ascendo", "Eco 630", ("66.1", "Transport; liften"), 25, (1.6, 1.8, 2.3), 52000, {"OpenAEC": {"Hefvermogen (kg)": 630, "Stopplaatsen": 2}}),
	"vaatwasser": ("IfcElectricAppliance", "DISHWASHER", "Vaatwasser", "Culina", "DW 60", ("73.1", "Vaste keukenvoorzieningen"), 10, (0.6, 0.6, 0.85), 780, {}),
	"koelkast": ("IfcElectricAppliance", "REFRIGERATOR", "Koelkast", "Culina", "KK 180", ("73.1", "Vaste keukenvoorzieningen"), 10, (0.6, 0.6, 1.8), 560, {}),
	"afzuiging": ("IfcFan", "CENTRIFUGALFORWARDCURVED", "Afzuigventilator", "Vento", "Dust 7500", ("57.5", "Luchtbehandeling; lokale afzuiging"), 15, (1.4, 1.0, 1.8), 14800, {"OpenAEC": {"Luchthoeveelheid (m³/h)": 7500.0}}),
	"compressor": ("IfcCompressor", "ROTARY", "Schroefcompressor perslucht", "Vento", "Air 11", ("58.1", "Regeling klimaat en sanitair; perslucht"), 15, (1.1, 0.7, 1.2), 8900, {}),
}
# Wat er standaard in een ruimte komt, naar functie: (product, één per zoveel m² of een vast aantal als geheel getal).
KANTOOR = [("led_paneel", 12.0), ("radiator", 20.0), ("rooster", 25.0), ("temperatuur", 1), ("rookmelder", 1)]
INRICHTING = {
	"Kantoor": KANTOOR,
	"Vergaderruimte": [*KANTOOR, ("co2", 1)],
	"Kantine": [*KANTOOR, ("co2", 1), ("vaatwasser", 1), ("koelkast", 1)],
	"Pantry": [("led_paneel", 12.0), ("rookmelder", 1), ("vaatwasser", 1), ("koelkast", 1)],
	"Entree": [("led_paneel", 12.0), ("radiator", 20.0), ("temperatuur", 1), ("rookmelder", 1), ("nood", 1), ("handmelder", 1), ("blusser", 1)],
	"Verkeersruimte": [("led_paneel", 18.0), ("nood", 1), ("rookmelder", 1), ("handmelder", 1), ("haspel", 1), ("blusser", 1)],
	"Trappenhuis": [("led_paneel", 12.0), ("nood", 1), ("rookmelder", 1)],
	"Toiletruimte": [("led_paneel", 8.0), ("toilet", 2), ("wastafel", 1)],
	"Technische ruimte": [("led_paneel", 12.0), ("rookmelder", 1), ("verdeelkast", 1), ("buffervat", 1), ("temperatuur", 1)],
	"Serverruimte": [("led_paneel", 8.0), ("rookmelder", 1), ("koelunit", 1), ("patchkast", 1), ("temperatuur", 1)],
	"Archief": [("led_paneel", 12.0), ("rookmelder", 1)],
	"Werkplaats": [("led_lijn", 40.0), ("luchtverhitter", 150.0), ("temperatuur", 1), ("rookmelder", 1), ("haspel", 1), ("blusser", 1), ("compressor", 1)],
	"Magazijn": [("led_lijn", 40.0), ("luchtverhitter", 200.0), ("temperatuur", 1), ("rookmelder", 1), ("haspel", 1), ("blusser", 1)],
	"Zagerij": [("led_lijn", 35.0), ("luchtverhitter", 150.0), ("temperatuur", 1), ("rookmelder", 2), ("haspel", 1), ("blusser", 2), ("afzuiging", 1), ("compressor", 1)],
	"Stalling": [("led_lijn", 50.0), ("rookmelder", 1), ("haspel", 1), ("blusser", 1)],
}
TEMPERATUUR = {"Kantoor": 21.0, "Vergaderruimte": 21.0, "Kantine": 21.0, "Entree": 19.0, "Serverruimte": 22.0, "Werkplaats": 16.0, "Magazijn": 12.0, "Zagerij": 15.0}
KLEUR = {
	"Kantoor": (0.62, 0.78, 0.92), "Vergaderruimte": (0.60, 0.85, 0.66), "Kantine": (0.98, 0.84, 0.55), "Pantry": (0.98, 0.84, 0.55),
	"Entree": (0.93, 0.90, 0.80), "Verkeersruimte": (0.93, 0.90, 0.80), "Trappenhuis": (0.85, 0.82, 0.74), "Toiletruimte": (0.55, 0.70, 0.90),
	"Technische ruimte": (0.70, 0.70, 0.72), "Serverruimte": (0.60, 0.60, 0.66), "Archief": (0.82, 0.78, 0.70),
	"Werkplaats": (0.90, 0.72, 0.52), "Magazijn": (0.88, 0.80, 0.62), "Zagerij": (0.86, 0.66, 0.44), "Stalling": (0.80, 0.80, 0.76),
}


def R(naam: str, functie: str, breedte: float, zone: str = "") -> tuple:
	return (naam, functie, breedte, zone)


# De locaties. Elk gebouw staat op een kavel van een bestaand bedrijventerrein en niet op de weg: op Hessenpoort op
# een open kavel, elders op de plek van een bestaand bedrijfspand van ongeveer dezelfde maat (`rd` is de hoek
# linksonder in RD, `hoek` de draaiing in graden). De adressen, de kadastrale nummers en de gebruiker zijn verzonnen.
# Een bouwlaag heeft een rij ruimten `voor` en eventueel `achter` (dan met een gang ertussen); breedtes tellen op tot
# de breedte van het gebouw.
LOCATIES = [
	{
		"sleutel": "hessenpoort", "naam": "Hoofdkantoor Zwolle", "bedrijf": "holding", "vestiging": None,
		"adres": ("Kade 12", "8028 PM", "Zwolle"), "breedte": 52.53897, "lengte": 6.17265, "perceel": ("Zwolle", "ZZ", "9012", 6400),
		"gebouwen": [
			{
				"sleutel": "kantoor", "naam": "Kantoor Hessenpoort", "b": 36.0, "d": 15.0, "bouwjaar": 2009, "functie": "Kantoor", "label": "A", "rd": (208274.0, 505978.0), "hoek": 23.1,
				"extra": [("Technische ruimte", "warmtepomp"), ("Technische ruimte", "lbk"), ("Technische ruimte", "omvormer"), ("Entree en receptie", "lift"), ("dak", "pv")],
				"lagen": [
					{"naam": "00 Begane grond", "hoogte": 3.4, "voor": [R("Entree en receptie", "Entree", 6), R("Spreekkamer", "Vergaderruimte", 4), R("Kantoortuin uitvoering", "Kantoor", 14, "Bouw"), R("Calculatie", "Kantoor", 8, "Bouw"), R("Toiletten", "Toiletruimte", 4)],
					 "achter": [R("Kantine", "Kantine", 10), R("Technische ruimte", "Technische ruimte", 5), R("Serverruimte", "Serverruimte", 3), R("Werkvoorbereiding", "Kantoor", 10, "Bouw"), R("Archief", "Archief", 4), R("Trappenhuis", "Trappenhuis", 4)]},
					{"naam": "01 Eerste verdieping", "hoogte": 3.2, "voor": [R("Directie", "Kantoor", 6, "Holding"), R("Vergaderzaal", "Vergaderruimte", 8), R("Financiën", "Kantoor", 10, "Holding"), R("Personeelszaken", "Kantoor", 6, "Holding"), R("ICT", "Kantoor", 6, "Holding")],
					 "achter": [R("Kantoortuin projecten", "Kantoor", 14, "Bouw"), R("Vergaderruimte klein", "Vergaderruimte", 5), R("Pantry", "Pantry", 4), R("Toiletten", "Toiletruimte", 4), R("Flexplekken", "Kantoor", 5, "Holding"), R("Trappenhuis", "Trappenhuis", 4)]},
				],
			},
			{
				"sleutel": "materieelloods", "naam": "Materieelloods Hessenpoort", "b": 30.0, "d": 18.0, "bouwjaar": 2012, "functie": "Industrie", "label": "C", "rd": (208316.3, 505996.0), "hoek": 23.1, "bedrijf": "materieel",
				"extra": [("Werkplaats materieel", "ketel")],
				"lagen": [{"naam": "00 Begane grond", "hoogte": 7.0, "voor": [R("Stalling materieel", "Stalling", 16), R("Werkplaats materieel", "Werkplaats", 8), R("Magazijn klein materieel", "Magazijn", 6)]}],
			},
		],
	},
	{
		"sleutel": "voorst", "naam": "Vestiging Zwolle Installatietechniek", "bedrijf": "installatie", "vestiging": "Zwolle",
		"adres": ("Industrieweg 48", "8013 NK", "Zwolle"), "breedte": 52.51475, "lengte": 6.05561, "perceel": ("Zwolle", "ZZ", "9048", 2900),
		"gebouwen": [
			{
				"sleutel": "bedrijfspand", "naam": "Bedrijfspand Voorst", "b": 30.0, "d": 20.0, "bouwjaar": 2003, "functie": "Industrie", "label": "B", "rd": (200390.17, 503215.87), "hoek": 141.6,
				"extra": [("Technische ruimte", "warmtepomp"), ("Technische ruimte", "omvormer"), ("dak", "pv")],
				"lagen": [{"naam": "00 Begane grond", "hoogte": 5.0, "voor": [R("Balie en kantoor", "Kantoor", 8), R("Kantoor service", "Kantoor", 8), R("Kantine", "Kantine", 6), R("Toiletten", "Toiletruimte", 3), R("Technische ruimte", "Technische ruimte", 5)],
				           "achter": [R("Werkplaats", "Werkplaats", 12), R("Magazijn", "Magazijn", 18)]}],
			}
		],
	},
	{
		"sleutel": "bergweide", "naam": "Vestiging Deventer", "bedrijf": "installatie", "vestiging": "Deventer",
		"adres": ("Havenweg 7", "7418 EP", "Deventer"), "breedte": 52.25223, "lengte": 6.18557, "perceel": ("Deventer", "ZZ", "9007", 1800),
		"gebouwen": [
			{
				"sleutel": "bedrijfspand", "naam": "Bedrijfspand Bergweide", "b": 24.0, "d": 12.0, "bouwjaar": 1998, "functie": "Kantoor", "label": "C", "rd": (209528.98, 474102.54), "hoek": 167.65,
				"extra": [("Technische ruimte", "ketel")],
				"lagen": [
					{"naam": "00 Begane grond", "hoogte": 3.6, "voor": [R("Balie", "Entree", 6), R("Kantoor monteurs", "Kantoor", 8), R("Toiletten", "Toiletruimte", 4), R("Technische ruimte", "Technische ruimte", 6)],
					 "achter": [R("Magazijn", "Magazijn", 16), R("Werkplaats", "Werkplaats", 8)]},
					{"naam": "01 Eerste verdieping", "hoogte": 3.0, "bedrijf": "advies", "voor": [R("Kantoortuin constructies", "Kantoor", 12, "Advies"), R("Vergaderruimte", "Vergaderruimte", 6), R("Directie", "Kantoor", 6, "Advies")],
					 "achter": [R("Kantoortuin BIM", "Kantoor", 12, "Advies"), R("Pantry", "Pantry", 4), R("Toiletten", "Toiletruimte", 4), R("Serverruimte", "Serverruimte", 4)]},
				],
			}
		],
	},
	{
		"sleutel": "haatland", "naam": "Houtwerf Kampen", "bedrijf": "hout", "vestiging": None,
		"adres": ("Dijkweg 31", "8263 AK", "Kampen"), "breedte": 52.56338, "lengte": 5.87562, "perceel": ("Kampen", "ZZ", "9031", 11200),
		"gebouwen": [
			{
				"sleutel": "loods", "naam": "Loods en zagerij Haatland", "b": 40.0, "d": 20.0, "bouwjaar": 1994, "functie": "Industrie", "label": "D", "rd": (188128.57, 508550.0), "hoek": -145.92,
				"extra": [("Zagerij", "verdeelkast"), ("dak", "pv")],
				"lagen": [{"naam": "00 Begane grond", "hoogte": 8.0, "voor": [R("Zagerij", "Zagerij", 14), R("Opslag hardhout", "Magazijn", 14), R("Grijpvoorraad en afhaalbalie", "Magazijn", 12)]}],
			},
			{
				"sleutel": "werfkantoor", "naam": "Werfkantoor Haatland", "b": 15.0, "d": 8.0, "bouwjaar": 2016, "functie": "Kantoor", "label": "A", "rd": (188114.19, 508507.06), "hoek": -55.9,
				"extra": [("Technische ruimte", "warmtepomp")],
				"lagen": [{"naam": "00 Begane grond", "hoogte": 3.0, "voor": [R("Kantoor verkoop", "Kantoor", 5), R("Kantoor sonderingen", "Kantoor", 4), R("Kantine", "Kantine", 3), R("Toilet", "Toiletruimte", 1.5), R("Technische ruimte", "Technische ruimte", 1.5)]}],
			},
		],
	},
]


# --- IFC schrijven ------------------------------------------------------------------------------------------------


class T:
	"""Een getypeerde waarde, zoals `IFCLABEL('x')`."""

	def __init__(self, soort: str, waarde):
		self.soort, self.waarde = soort, waarde


STER = object()


def _schrijf(w) -> str:
	if w is None:
		return "$"
	if w is STER:
		return "*"
	if isinstance(w, T):
		return f"{w.soort.upper()}({_schrijf(w.waarde)})"
	if isinstance(w, Ref):
		return f"#{int(w)}"
	if isinstance(w, Keuze):
		return f".{w}."
	if isinstance(w, bool):
		return ".T." if w else ".F."
	if isinstance(w, int):
		return str(w)
	if isinstance(w, float):
		t = f"{w:.6f}".rstrip("0")
		return t if not t.endswith("-0.") else "0."
	if isinstance(w, str):
		return "'" + "".join(c if 32 <= ord(c) < 127 and c not in "'\\" else ("''" if c == "'" else f"\\X2\\{ord(c):04X}\\X0\\") for c in w) + "'"
	return "(" + ",".join(_schrijf(x) for x in w) + ")"


def _waarde(w) -> T:
	if isinstance(w, bool):
		return T("IfcBoolean", w)
	if isinstance(w, int):
		return T("IfcInteger", w)
	if isinstance(w, float):
		return T("IfcReal", w)
	return T("IfcLabel", str(w))


class Model:
	"""Eén IFC 4-bestand in opbouw."""

	def __init__(self, sleutel: str, naam: str, rd: tuple[float, float], hoek: float = 0.0):
		self.sleutel, self.regels, self._stijl, self._types = sleutel, [], {}, {}
		self.oorsprong = self.r("IfcAxis2Placement3D", self.r("IfcCartesianPoint", (0.0, 0.0, 0.0)), None, None)
		self.plaatsing = self.r("IfcLocalPlacement", None, self.oorsprong)
		self.omhoog = self.r("IfcDirection", (0.0, 0.0, 1.0))
		eenheden = [self.r("IfcSIUnit", STER, Keuze(soort), None, Keuze(naam_)) for soort, naam_ in (("LENGTHUNIT", "METRE"), ("AREAUNIT", "SQUARE_METRE"), ("VOLUMEUNIT", "CUBIC_METRE"), ("PLANEANGLEUNIT", "RADIAN"), ("THERMODYNAMICTEMPERATUREUNIT", "DEGREE_CELSIUS"), ("POWERUNIT", "WATT"), ("TIMEUNIT", "SECOND"))]
		context = self.r("IfcGeometricRepresentationContext", None, "Model", 3, 1e-5, self.oorsprong, None)
		self.body = self.r("IfcGeometricRepresentationSubContext", "Body", "Model", STER, STER, STER, STER, context, None, Keuze("MODEL_VIEW"), None)
		self.project = self.r("IfcProject", self.gid("project"), None, naam, None, None, None, None, (context,), self.r("IfcUnitAssignment", eenheden))
		crs = self.r("IfcProjectedCRS", "EPSG:28992", "Amersfoort / RD New", "Amersfoort", "NAP", None, None, eenheden[0])
		self.r("IfcMapConversion", context, crs, float(rd[0]), float(rd[1]), 0.0, round(math.cos(math.radians(hoek)), 6), round(math.sin(math.radians(hoek)), 6), None)
		nlsfb = self.r("IfcClassification", "BNA", "2005", None, "NL/SfB", None, None, None)
		self._nlsfb = lambda code, naam_: self.r("IfcClassificationReference", None, code, naam_, nlsfb, None, None)

	def r(self, klasse: str, *argumenten) -> Ref:
		self.regels.append(f"{klasse.upper()}({','.join(_schrijf(a) for a in argumenten)});")
		return Ref(len(self.regels))

	def gid(self, *delen) -> str:
		return ifc.globalid("openaec-demo/" + "/".join([self.sleutel, *map(str, delen)]))

	def rel(self, klasse: str, sleutel: str, *argumenten) -> Ref:
		return self.r(klasse, self.gid("rel", klasse, sleutel), None, None, None, *argumenten)

	def blok(self, x, y, z, dx, dy, dz, kleur, doorzicht: float = 0.0) -> Ref:
		"""Een rechthoekig blok als vorm (`IfcProductDefinitionShape`), linksonder op (x, y, z)."""
		profiel = self.r("IfcRectangleProfileDef", Keuze("AREA"), None, self.r("IfcAxis2Placement2D", self.r("IfcCartesianPoint", (dx / 2, dy / 2)), None), float(dx), float(dy))
		plek = self.r("IfcAxis2Placement3D", self.r("IfcCartesianPoint", (float(x), float(y), float(z))), None, None)
		vast = self.r("IfcExtrudedAreaSolid", profiel, plek, self.omhoog, float(dz))
		sleutel = (kleur, doorzicht)
		if sleutel not in self._stijl:
			tint = self.r("IfcColourRgb", None, *map(float, kleur))
			self._stijl[sleutel] = self.r("IfcSurfaceStyle", None, Keuze("BOTH"), (self.r("IfcSurfaceStyleShading", tint, float(doorzicht)),))
		self.r("IfcStyledItem", vast, (self._stijl[sleutel],), None)
		return self.r("IfcProductDefinitionShape", None, None, (self.r("IfcShapeRepresentation", self.body, "Body", "SweptSolid", (vast,)),))

	def eigenschappen(self, sleutel: str, ding: Ref, sets: dict) -> None:
		for naam, waarden in sets.items():
			regels = [self.r("IfcPropertySingleValue", k, None, v if isinstance(v, T) else _waarde(v), None) for k, v in waarden.items() if v is not None]
			if regels:
				pset = self.r("IfcPropertySet", self.gid("pset", sleutel, naam), None, naam, None, regels)
				self.rel("IfcRelDefinesByProperties", f"{sleutel}/{naam}", (ding,), pset)

	def hoeveelheden(self, sleutel: str, ding: Ref, naam: str, waarden: dict) -> None:
		soort = {"Area": "IfcQuantityArea", "Volume": "IfcQuantityVolume"}
		regels = [self.r(next((v_ for k_, v_ in soort.items() if k_ in k), "IfcQuantityLength"), k, None, None, float(v), None) for k, v in waarden.items()]
		self.rel("IfcRelDefinesByProperties", f"{sleutel}/{naam}", (ding,), self.r("IfcElementQuantity", self.gid("qto", sleutel, naam), None, naam, None, None, regels))

	def soort(self, product: str) -> Ref:
		"""Het type van een product (`IfcLightFixtureType` enzovoort), met merk, model, levensduur en NL/SfB."""
		if product not in self._types:
			klasse, soort, naam, merk, model, (code, code_naam), levensduur, _maat, _waarde_, extra = PRODUCTEN[product]
			eigen = soort != soort.upper()
			sets = self._sets(f"type/{product}", {"Pset_ManufacturerTypeInformation": {"Manufacturer": merk, "ModelLabel": model, "ModelReference": f"{merk[:3].upper()}-{abs(hash_(product)) % 90000 + 10000}"}, "Pset_ServiceLife": {"ServiceLifeDuration": T("IfcDuration", f"P{levensduur}Y")}, **extra})
			t = self.r(klasse + "Type", self.gid("type", product), None, naam, None, None, sets, None, None, soort if eigen else None, Keuze("USERDEFINED" if eigen else soort))
			self.rel("IfcRelAssociatesClassification", f"type/{product}", (t,), self._nlsfb(code, code_naam))
			self._types[product] = (t, [])
		return self._types[product][0]

	def _sets(self, sleutel: str, sets: dict) -> list[Ref]:
		return [self.r("IfcPropertySet", self.gid("pset", sleutel, naam), None, naam, None, [self.r("IfcPropertySingleValue", k, None, v if isinstance(v, T) else _waarde(v), None) for k, v in waarden.items()]) for naam, waarden in sets.items()]

	def tekst(self, bestandsnaam: str) -> str:
		for product, (t, dingen) in self._types.items():
			if dingen:
				self.rel("IfcRelDefinesByType", product, dingen, t)
		kop = (
			"ISO-10303-21;\nHEADER;\n"
			"FILE_DESCRIPTION(('ViewDefinition [ReferenceView_V1.2]'),'2;1');\n"
			f"FILE_NAME({_schrijf(bestandsnaam)},'2026-11-28T09:00:00',('OpenAEC'),('{GROEP}'),'OpenAEC Bouw','OpenAEC Bouw demo_vastgoed','');\n"
			"FILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n"
		)
		return kop + "\n".join(f"#{i}={regel}" for i, regel in enumerate(self.regels, 1)) + "\nENDSEC;\nEND-ISO-10303-21;\n"


def hash_(tekst: str) -> int:
	"""Een vast getal uit een tekst (Pythons eigen `hash` verschilt per start)."""
	return int.from_bytes(__import__("hashlib").sha256(tekst.encode()).digest()[:6], "big")


def _dms(graden: float) -> tuple:
	g = int(graden)
	m = int((graden - g) * 60)
	s = (graden - g - m / 60) * 3600
	return (g, m, int(s), int(round((s - int(s)) * 1e6)))


def _ruimten(gebouw: dict, laag: dict) -> list[dict]:
	"""De ruimten van een bouwlaag als rechthoeken: een rij voor, en met een rij achter ook een gang ertussen."""
	b, d = gebouw["b"], gebouw["d"]
	achter = laag.get("achter")
	diepte = (d - GANG) / 2 if achter else d
	uit = []
	for rij, y in (("voor", 0.0), ("achter", diepte + GANG)):
		x = 0.0
		for naam, functie, breedte, zone in laag.get(rij) or []:
			uit.append({"naam": naam, "functie": functie, "zone": zone, "x": x, "y": y, "dx": float(breedte), "dy": diepte})
			x += breedte
		if laag.get(rij) and abs(x - b) > 0.01:
			raise ValueError(f"{gebouw['naam']} {laag['naam']} {rij}: de ruimten zijn samen {x} m breed, het gebouw {b} m")
	if achter:
		uit.append({"naam": "Gang", "functie": "Verkeersruimte", "zone": "", "x": 0.0, "y": diepte, "dx": b, "dy": GANG})
	return uit


def schrijf_model(locatie: dict, gebouw: dict, zonder: tuple[str, ...] = ()) -> str:
	"""Het IFC-model van één gebouw, als tekst. `zonder` laat producten weg (om een verbouwing na te spelen)."""
	sleutel = f"{locatie['sleutel']}/{gebouw['sleutel']}"
	x0, y0 = ifc.wgs_naar_rd(locatie["breedte"], locatie["lengte"])
	dx, dy = gebouw.get("plek", (0, 0))
	m = Model(sleutel, gebouw["naam"], gebouw.get("rd") or (x0 + dx, y0 + dy), gebouw.get("hoek", 0.0))
	rng = random.Random(sleutel)
	b, d, bouwjaar = gebouw["b"], gebouw["d"], gebouw["bouwjaar"]
	straat, postcode, plaats = locatie["adres"]
	adres = m.r("IfcPostalAddress", Keuze("OFFICE"), None, None, None, (straat,), None, plaats, None, postcode, "Nederland")
	site = m.r("IfcSite", m.gid("site"), None, locatie["naam"], None, None, m.plaatsing, None, None, Keuze("ELEMENT"), _dms(locatie["breedte"]), _dms(locatie["lengte"]), 0.0, None, adres)
	pand = m.r("IfcBuilding", m.gid("gebouw"), None, gebouw["naam"], None, None, m.plaatsing, None, gebouw["naam"], Keuze("ELEMENT"), 0.0, 0.0, adres)
	m.rel("IfcRelAggregates", "project", m.project, (site,))
	m.rel("IfcRelAggregates", "site", site, (pand,))
	m.eigenschappen("gebouw", pand, {"Pset_BuildingCommon": {"YearOfConstruction": str(bouwjaar), "NumberOfStoreys": len(gebouw["lagen"]), "OccupancyType": gebouw["functie"], "IsLandmarked": False}})
	hoogte_totaal = sum(laag["hoogte"] for laag in gebouw["lagen"])
	m.hoeveelheden("gebouw", pand, "Qto_BuildingBaseQuantities", {"GrossFloorArea": b * d * len(gebouw["lagen"]), "GrossVolume": b * d * hoogte_totaal, "Height": hoogte_totaal})

	lagen, zones, peil = [], {}, 0.0
	extra = list(gebouw.get("extra", []))
	for nr, laag in enumerate(gebouw["lagen"]):
		h, nummer = laag["hoogte"], 0
		verdieping = m.r("IfcBuildingStorey", m.gid("laag", nr), None, laag["naam"], None, None, m.plaatsing, None, laag["naam"], Keuze("ELEMENT"), peil)
		lagen.append(verdieping)
		m.hoeveelheden(f"laag/{nr}", verdieping, "Qto_BuildingStoreyBaseQuantities", {"GrossFloorArea": b * d, "GrossHeight": h})
		# De schil: vloer, vier gevels, en boven de bovenste laag het dak.
		schil = [m.r("IfcSlab", m.gid("vloer", nr), None, f"Vloer {laag['naam']}", None, None, m.plaatsing, m.blok(0, 0, peil - 0.25, b, d, 0.25, (0.75, 0.75, 0.73)), None, Keuze("FLOOR"))]
		for i, (wx, wy, wdx, wdy) in enumerate(((0, -WAND, b, WAND), (0, d, b, WAND), (-WAND, -WAND, WAND, d + 2 * WAND), (b, -WAND, WAND, d + 2 * WAND))):
			schil.append(m.r("IfcWall", m.gid("gevel", nr, i), None, f"Gevel {'ZNWO'[i]} {laag['naam']}", None, None, m.plaatsing, m.blok(wx, wy, peil, wdx, wdy, h, (0.86, 0.80, 0.72), 0.55), None, Keuze("SOLIDWALL")))
		if nr == len(gebouw["lagen"]) - 1:
			schil.append(m.r("IfcSlab", m.gid("dak"), None, "Dak", None, None, m.plaatsing, m.blok(-WAND, -WAND, peil + h, b + 2 * WAND, d + 2 * WAND, 0.3, (0.35, 0.36, 0.38), 0.7), None, Keuze("ROOF")))
		dingen_laag = []
		for ruimte in _ruimten(gebouw, laag):
			nummer += 1
			code = f"{nr}.{nummer:02d}"
			functie, opp = ruimte["functie"], ruimte["dx"] * ruimte["dy"]
			netto = (ruimte["dx"] - 0.1) * (ruimte["dy"] - 0.1)
			rsleutel = f"ruimte/{nr}/{ruimte['naam']}"
			vorm = m.blok(ruimte["x"] + 0.05, ruimte["y"] + 0.05, peil, ruimte["dx"] - 0.1, ruimte["dy"] - 0.1, h - 0.4, KLEUR.get(functie, (0.8, 0.8, 0.8)), 0.6)
			space = m.r("IfcSpace", m.gid(rsleutel), None, code, None, functie, m.plaatsing, vorm, ruimte["naam"], Keuze("ELEMENT"), Keuze("SPACE"), peil)
			m.eigenschappen(rsleutel, space, {"Pset_SpaceCommon": {"Reference": code, "IsExternal": False, "PubliclyAccessible": functie == "Entree"}, "Pset_SpaceThermalRequirements": {"SpaceTemperature": T("IfcThermodynamicTemperatureMeasure", TEMPERATUUR[functie])} if functie in TEMPERATUUR else {}, "Pset_SpaceOccupancyRequirements": {"OccupancyNumber": T("IfcCountMeasure", max(1, int(netto / 9)))} if functie in ("Kantoor", "Vergaderruimte", "Kantine") else {}})
			m.hoeveelheden(rsleutel, space, "Qto_SpaceBaseQuantities", {"NetFloorArea": round(netto, 2), "GrossFloorArea": round(opp, 2), "Height": h - 0.4, "NetVolume": round(netto * (h - 0.4), 1)})
			if ruimte["zone"]:
				zones.setdefault(ruimte["zone"], []).append(space)
			m.rel("IfcRelAggregates", rsleutel, verdieping, (space,))
			# De inrichting: per product een aantal, verdeeld over de ruimte.
			wensen = [(p, max(1, round(opp / n)) if isinstance(n, float) else n) for p, n in INRICHTING.get(functie, [])]
			wensen += [(p, 1) for waar, p in extra if waar == ruimte["naam"]]
			extra = [(waar, p) for waar, p in extra if waar != ruimte["naam"]]
			dingen = []
			for product, aantal in wensen:
				if product in zonder:
					continue
				klasse, soort, pnaam, merk, _model, _code, levensduur, (ex, ey, ez), _w, _extra = PRODUCTEN[product]
				eigen = soort != soort.upper()
				for i in range(aantal):
					esleutel = f"{rsleutel}/{product}/{i}"
					# Aan het plafond (verlichting, roosters, melders), aan de wand, of op de vloer.
					fx = ruimte["x"] + (i + 0.5) * ruimte["dx"] / aantal - ex / 2
					if klasse in ("IfcLightFixture", "IfcAirTerminal") or soort in ("SMOKESENSOR",):
						fy, fz = ruimte["y"] + ruimte["dy"] * (0.35 if klasse == "IfcLightFixture" else 0.7) - ey / 2, peil + h - 0.4 - ez
					elif klasse in ("IfcSpaceHeater", "IfcSensor", "IfcAlarm", "IfcFireSuppressionTerminal") and product != "luchtverhitter":
						fy, fz = ruimte["y"] + 0.1, peil + (0.15 if klasse == "IfcSpaceHeater" else 1.4)
					else:
						fy, fz = ruimte["y"] + ruimte["dy"] - ey - 0.2, peil + (h - 1.5 if product == "luchtverhitter" else 0.0)
					in_gebruik = datetime.date(max(bouwjaar, 2026 - rng.randint(1, max(1, min(levensduur, 2026 - bouwjaar)))), rng.randint(1, 12), rng.randint(1, 28))
					naam = f"{pnaam} {code}" + (f"-{i + 1}" if aantal > 1 else "")
					ding = m.r(klasse, m.gid(esleutel), None, naam, None, soort if eigen else None, m.plaatsing, m.blok(fx, fy, fz, ex, ey, ez, _tint(klasse)), f"{code}-{product[:3].upper()}{i + 1:02d}", Keuze("USERDEFINED" if eigen else soort))
					m.soort(product)
					m._types[product][1].append(ding)
					m.eigenschappen(esleutel, ding, {"Pset_ManufacturerOccurrence": {"SerialNumber": f"{merk[:2].upper()}{in_gebruik.year % 100:02d}{hash_(esleutel) % 900000 + 100000}", "AcquisitionDate": T("IfcDate", in_gebruik.isoformat())}, "Pset_Warranty": {"WarrantyEndDate": T("IfcDate", in_gebruik.replace(year=in_gebruik.year + (5 if levensduur >= 15 else 2)).isoformat())}})
					dingen.append(ding)
			if dingen:
				m.rel("IfcRelContainedInSpatialStructure", rsleutel, dingen, space)
		if nr == len(gebouw["lagen"]) - 1:
			for waar, product in extra:
				if waar != "dak" or product in zonder:
					continue
				klasse, soort, pnaam, merk, _model, _code, levensduur, (ex, ey, ez), _w, _extra = PRODUCTEN[product]
				in_gebruik = datetime.date(2021, 6, 15)
				ding = m.r(klasse, m.gid("dak", product), None, pnaam, None, None, m.plaatsing, m.blok(2, 2, peil + h + 0.3, min(ex, b - 4), min(ey, d - 4), ez, (0.10, 0.14, 0.32)), f"DAK-{product.upper()}", Keuze(soort))
				m.soort(product)
				m._types[product][1].append(ding)
				m.eigenschappen(f"dak/{product}", ding, {"Pset_ManufacturerOccurrence": {"SerialNumber": f"{merk[:2].upper()}21{hash_(sleutel + product) % 900000 + 100000}", "AcquisitionDate": T("IfcDate", in_gebruik.isoformat())}, "Pset_Warranty": {"WarrantyEndDate": T("IfcDate", "2031-06-15")}})
				dingen_laag.append(ding)
		m.rel("IfcRelContainedInSpatialStructure", f"laag/{nr}", [*schil, *dingen_laag], verdieping)
		peil += h
	m.rel("IfcRelAggregates", "gebouw", pand, lagen)
	for naam, ruimten in zones.items():
		zone = m.r("IfcZone", m.gid("zone", naam), None, naam, None, None, naam)
		m.rel("IfcRelAssignsToGroup", f"zone/{naam}", ruimten, None, zone)
	return m.tekst(f"{gebouw['naam']}.ifc")


def _tint(klasse: str) -> tuple:
	return {
		"IfcLightFixture": (1.0, 0.95, 0.6), "IfcSpaceHeater": (0.95, 0.95, 0.95), "IfcSensor": (0.2, 0.75, 0.35), "IfcAlarm": (0.85, 0.1, 0.1),
		"IfcFireSuppressionTerminal": (0.85, 0.1, 0.1), "IfcAirTerminal": (0.8, 0.82, 0.85), "IfcSanitaryTerminal": (1.0, 1.0, 1.0),
		"IfcTransportElement": (0.5, 0.52, 0.55), "IfcElectricDistributionBoard": (0.45, 0.47, 0.5),
	}.get(klasse, (0.25, 0.45, 0.7))


# --- in ERPNext ------------------------------------------------------------------------------------------------------


def _bedrijven() -> dict:
	"""De bedrijven van de groep die in deze omgeving staan: sleutel -> naam."""
	from openaec_bouw.demo import BEDRIJVEN

	return {b["sleutel"]: b["naam"] for b in BEDRIJVEN if frappe.db.exists("Company", b["naam"])}


def _plek(naam: str, **velden) -> str:
	"""Maakt de plek of werkt hem bij; de naam is de sleutel."""
	if frappe.db.exists("Location", naam):
		doc = frappe.get_doc("Location", naam)
	else:
		doc = frappe.new_doc("Location")
		doc.location_name = naam
	doc.update(vastgoed._p({k: v for k, v in velden.items() if v is not None}))
	doc.save()
	return doc.name


def _bestand(naam: str, tekst: str, gebouw: str | None) -> str:
	"""Het model als privébestand in de omgeving; bestaat het al, dan krijgt het de nieuwe inhoud."""
	oud = frappe.db.get_value("File", {"file_name": naam, "is_private": 1}, "name")
	if oud:
		frappe.delete_doc("File", oud, force=True, ignore_permissions=True)
	doc = frappe.get_doc({"doctype": "File", "file_name": naam, "is_private": 1, "content": tekst.encode()})
	if gebouw:
		doc.update({"attached_to_doctype": "Location", "attached_to_name": gebouw})
	return doc.insert(ignore_permissions=True).file_url


def maak(zaad: int = 2026) -> dict:
	"""Zet het vastgoed van de groep neer en leest de modellen in. Opnieuw draaien werkt bij en maakt niets dubbel."""
	frappe.only_for("System Manager")
	vastgoed.na_migratie()
	bedrijven = _bedrijven()
	if "holding" not in bedrijven:
		frappe.throw(f"Het demonstratiebedrijf {GROEP} staat niet in deze omgeving; maak dat eerst (openaec_bouw.demo.maak).")
	rng = random.Random(f"{zaad}-vastgoed")
	leverancier = next((s for s in ("Technische Groothandel Oost BV", "Elektro Peters BV") if frappe.db.exists("Supplier", s)), None)
	_plek(PORTEFEUILLE, soort_locatie="Portefeuille", is_group=1, bedrijf=bedrijven["holding"], korte_naam=PORTEFEUILLE)
	tel = {"locaties": 0, "gebouwen": 0, "plekken": 0, "elementen": 0}
	for locatie in LOCATIES:
		bedrijf = bedrijven.get(locatie["bedrijf"]) or bedrijven["holding"]
		straat, postcode, plaats = locatie["adres"]
		x, y = ifc.wgs_naar_rd(locatie["breedte"], locatie["lengte"])
		vestiging = locatie["vestiging"] if locatie["vestiging"] and frappe.db.exists("Branch", locatie["vestiging"]) else None
		plek = _plek(
			locatie["naam"], soort_locatie="Locatie", parent_location=PORTEFEUILLE, is_group=1, korte_naam=locatie["naam"], bedrijf=bedrijf, vestiging=vestiging,
			kostenplaats=frappe.db.get_value("Company", bedrijf, "cost_center"), straat_huisnummer=straat, postcode=postcode, plaats=plaats,
			latitude=locatie["breedte"], longitude=locatie["lengte"], rd_x=x, rd_y=y, eigendom="Huur", eigenaar=VERHUURDER, contract_tot=f"{getdate(today()).year + 4}-12-31", bestemming="Bedrijventerrein",
		)
		gemeente, sectie, nummer, grootte = locatie["perceel"]
		_plek(f"{locatie['naam']} - perceel {sectie} {nummer}", soort_locatie="Perceel", parent_location=plek, is_group=0, korte_naam=f"Perceel {sectie} {nummer}", bedrijf=bedrijf,
			kadastrale_gemeente=gemeente, kadastrale_sectie=sectie, perceelnummer=nummer, kadastrale_grootte=grootte, area=grootte, eigendom="Huur", eigenaar=VERHUURDER)
		tel["locaties"] += 1
		for gebouw in locatie["gebouwen"]:
			van = bedrijven.get(gebouw.get("bedrijf")) or bedrijf
			tekst = schrijf_model(locatie, gebouw)
			url = _bestand(f"{gebouw['naam']}.ifc", tekst, None)
			uit = vastgoed.lees_model(tekst, onder=plek, bedrijf=van, bestand=url)
			naam = uit["gebouwen"][0]
			# De ligging volgt de demo, ook als het gebouw er al stond: het midden van het gebouw.
			if gebouw.get("rd"):
				hoek = math.radians(gebouw.get("hoek", 0.0))
				mx = gebouw["rd"][0] + gebouw["b"] / 2 * math.cos(hoek) - gebouw["d"] / 2 * math.sin(hoek)
				my = gebouw["rd"][1] + gebouw["b"] / 2 * math.sin(hoek) + gebouw["d"] / 2 * math.cos(hoek)
				# Breedte en lengte neemt ERPNext over van de plek erboven; RD is van het gebouw zelf.
				frappe.db.set_value("Location", naam, vastgoed._p({"rd_x": round(mx, 2), "rd_y": round(my, 2)}))
			frappe.db.set_value("File", {"file_url": url}, {"attached_to_doctype": "Location", "attached_to_name": naam})
			tel["gebouwen"] += 1
			tel["plekken"] += uit["locaties_nieuw"] + uit["locaties_bijgewerkt"]
			tel["elementen"] += uit["elementen_nieuw"] + uit["elementen_bijgewerkt"]
			# Wat alleen het beheer weet.
			leeftijd = getdate(today()).year - gebouw["bouwjaar"]
			lagen = frappe.get_all("Location", filters={"parent_location": naam}, fields=vastgoed.plekvelden("name", "korte_naam"))
			ruimten = frappe.get_all("Location", filters=vastgoed._p({"parent_location": ("in", [l.name for l in lagen]), "soort_locatie": "Ruimte"}), fields=vastgoed.plekvelden("name", "nvo"))
			go = round(sum(r.nvo or 0 for r in ruimten), 1)
			_plek(naam, gebruiksfunctie=gebouw["functie"] if gebouw["functie"] in vastgoed.GEBRUIKSFUNCTIES else "Overige gebruiksfunctie", energielabel=gebouw["label"], energielabel_geldig_tot=f"{getdate(today()).year + 6}-03-31",
				monument="Geen", asbest="Niet van toepassing (gebouwd na 1993)" if gebouw["bouwjaar"] > 1993 else "Onbekend", eigendom="Huur", eigenaar=VERHUURDER,
				conditie=vastgoed.CONDITIES[min(3, 1 + leeftijd // 12)], conditie_datum=f"{getdate(today()).year}-03-15", go=go, nvo=go, vvo=round(go * 0.97, 1),
				locatiecode=f"{locatie['sleutel'][:3].upper()}-{gebouw['sleutel'][:3].upper()}", kostenplaats=frappe.db.get_value("Company", van, "cost_center"))
			for laag, spec in zip(sorted(lagen, key=lambda l: l.korte_naam), gebouw["lagen"]):
				if spec.get("bedrijf") in bedrijven:
					onder = [laag.name, *frappe.get_all("Location", filters={"parent_location": laag.name}, pluck="name")]
					frappe.db.set_value("Location", {"name": ("in", onder)}, vastgoed.PLEK["bedrijf"], bedrijven[spec["bedrijf"]])
					frappe.db.set_value("Gebouwelement", {"locatie": ("in", onder)}, "bedrijf", bedrijven[spec["bedrijf"]])
			for e in frappe.get_all("Gebouwelement", filters={"gebouw": naam, "conditie": ("is", "not set")}, fields=["name", "installatiedatum", "levensduur", "ifc_type"]):
				product = next((p for p in PRODUCTEN.values() if p[2] == e.ifc_type), None)
				verbruikt = (getdate(today()).year - getdate(e.installatiedatum).year) / (e.levensduur or 15) if e.installatiedatum else 0.5
				score = min(5, max(0, int(verbruikt * 4 + rng.choice((-1, 0, 0, 0, 1)))))
				frappe.db.set_value("Gebouwelement", e.name, {"conditie": vastgoed.CONDITIES[score], "conditie_datum": f"{getdate(today()).year}-03-15", "leverancier": leverancier, "vervangingswaarde": product[8] if product else None}, update_modified=False)
		frappe.db.commit()
	return tel
