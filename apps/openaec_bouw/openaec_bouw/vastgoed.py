"""Vastgoed en beheer: de plekken (locatie, perceel, gebouw, bouwlaag, ruimte) in `Location`, de dingen (lamp, ketel,
sensor) in Gebouwelement, en een IFC-model lezen naar beide. Ontwerp: `docs/vastgoed-en-beheer.md`; de normen achter
de velden: `docs/vastgoed-normen.md`.

De regel bij het lezen van een model: **het model zegt wat er is en waar het staat, ERPNext houdt bij wat je ervan
weet.** Een ding wordt herkend aan zijn `GlobalId`. Naam, plek en de eigenschappen uit het model volgen het model;
merk, serienummer, garantie, conditie en dergelijke worden alleen gevuld als ze in ERPNext nog leeg zijn. Wat uit het
model verdwijnt, blijft staan als "niet meer in het model".
"""

import re

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, now_datetime, today

from openaec_bouw import ifc
from openaec_bouw.laag import VOORVOEGSEL

# Een Werk is de plek van een project: geen vastgoed van het bedrijf zelf, wel een punt op de kaart zolang het loopt.
SOORTEN = ["Portefeuille", "Locatie", "Perceel", "Gebouw", "Bouwlaag", "Ruimte", "Werk"]
# Gebruiksfuncties van het Besluit bouwwerken leefomgeving.
GEBRUIKSFUNCTIES = ["Wonen", "Bijeenkomst", "Cel", "Gezondheidszorg", "Industrie", "Kantoor", "Logies", "Onderwijs", "Sport", "Winkel", "Overige gebruiksfunctie"]
CONDITIES = ["1 - Uitstekend", "2 - Goed", "3 - Redelijk", "4 - Matig", "5 - Slecht", "6 - Zeer slecht"]
ENERGIELABELS = ["A+++++", "A++++", "A+++", "A++", "A+", "A", "B", "C", "D", "E", "F", "G"]
NORM_OPPERVLAKTE = "NEN 2580:2007+C1:2008"
GROOT = 5 * 1024 * 1024  # tekens; een groter model wordt op de achtergrond gelezen

_gebouw = "eval:doc.xyz_soort_locatie=='Gebouw'"
_plek = "eval:['Locatie','Perceel','Gebouw','Werk'].includes(doc.xyz_soort_locatie)"
_binnen = "eval:['Gebouw','Bouwlaag','Ruimte'].includes(doc.xyz_soort_locatie)"


def _v(naam, soort, label=None, **rest):
	return {"fieldname": VOORVOEGSEL + naam, "fieldtype": soort, **({"label": label} if label else {}), **rest}


def _keten(velden: list[dict], na: str) -> list[dict]:
	"""Zet de velden achter elkaar: elk veld komt na het vorige."""
	for veld in velden:
		veld["insert_after"] = na
		na = veld["fieldname"]
	return velden


VELDEN = {
	"Location": _keten(
		[
			_v("soort_locatie", "Select", "Soort", options="\n" + "\n".join(SOORTEN), in_list_view=1, in_standard_filter=1),
			_v("korte_naam", "Data", "Korte naam", description="De naam zonder het gebouw ervoor, zoals op de deur of de tekening."),
			_v("locatiecode", "Data", "Nummer of code", in_standard_filter=1, description="Ruimtenummer, bouwlaagcode of gebouwcode."),
			_v("bedrijf", "Link", "Bedrijf", options="Company", in_standard_filter=1),
			_v("vestiging", "Link", "Vestiging", options="Branch"),
			_v("kostenplaats", "Link", "Kostenplaats", options="Cost Center"),
			_v("sectie_adres", "Section Break", "Adres en eigendom", depends_on=_plek, collapsible=1),
			_v("straat_huisnummer", "Data", "Straat en huisnummer"),
			_v("postcode", "Data", "Postcode"),
			_v("plaats", "Data", "Plaats"),
			_v("rd_x", "Float", "RD x (m)", precision="2", description="Rijksdriehoeksstelsel (EPSG:28992)."),
			_v("rd_y", "Float", "RD y (m)", precision="2"),
			_v("kolom_eigendom", "Column Break"),
			_v("eigendom", "Select", "Eigendom", options="\nEigendom\nHuur\nErfpacht\nOpstalrecht\nBeheer voor derden"),
			_v("eigenaar", "Data", "Eigenaar of verhuurder"),
			_v("klant", "Link", "Klant", options="Customer", in_standard_filter=1, description="Voor onderhoud en service: de klant bij wie deze plek hoort. Wat eronder ligt en hangt, is van dezelfde klant."),
			_v("contract_tot", "Date", "Contract loopt tot"),
			_v("bestemming", "Data", "Bestemming", description="Volgens het omgevingsplan."),
			_v("sectie_kadaster", "Section Break", "Kadaster", depends_on="eval:doc.xyz_soort_locatie=='Perceel'"),
			_v("kadastrale_gemeente", "Data", "Kadastrale gemeente"),
			_v("kadastrale_sectie", "Data", "Sectie"),
			_v("kolom_kadaster", "Column Break"),
			_v("perceelnummer", "Data", "Perceelnummer"),
			_v("kadastrale_grootte", "Float", "Kadastrale grootte (m²)", precision="0"),
			_v("sectie_gebouw", "Section Break", "Gebouw", depends_on=_gebouw),
			_v("bag_pand", "Data", "BAG-pand", description="De identificatie van het pand in de BAG (16 cijfers)."),
			_v("bag_verblijfsobjecten", "Small Text", "BAG-verblijfsobjecten", description="Eén identificatie per regel."),
			_v("woz_objectnummer", "Data", "WOZ-objectnummer"),
			_v("woz_waarde", "Currency", "WOZ-waarde"),
			_v("woz_peildatum", "Date", "WOZ-peildatum"),
			_v("kolom_gebouw", "Column Break"),
			_v("bouwjaar", "Int", "Bouwjaar"),
			_v("gebruiksfunctie", "Select", "Gebruiksfunctie", options="\n" + "\n".join(GEBRUIKSFUNCTIES), description="Volgens het Besluit bouwwerken leefomgeving."),
			_v("aantal_bouwlagen", "Int", "Aantal bouwlagen"),
			_v("monument", "Select", "Monument", options="\nGeen\nRijksmonument\nProvinciaal monument\nGemeentelijk monument\nBeschermd stads- of dorpsgezicht"),
			_v("energielabel", "Select", "Energielabel", options="\n" + "\n".join(ENERGIELABELS)),
			_v("energielabel_geldig_tot", "Date", "Energielabel geldig tot"),
			_v("asbest", "Select", "Asbest", options="\nOnbekend\nGeïnventariseerd: geen asbest\nGeïnventariseerd: asbest aanwezig\nNiet van toepassing (gebouwd na 1993)"),
			_v("sectie_oppervlakte", "Section Break", "Oppervlakten en inhoud (NEN 2580)", depends_on=_binnen),
			_v("bvo", "Float", "Bruto vloeroppervlak, BVO (m²)", precision="2"),
			_v("nvo", "Float", "Netto vloeroppervlak, NVO (m²)", precision="2"),
			_v("vvo", "Float", "Verhuurbaar vloeroppervlak, VVO (m²)", precision="2"),
			_v("go", "Float", "Gebruiksoppervlakte, GO (m²)", precision="2"),
			_v("kolom_oppervlakte", "Column Break"),
			_v("bruto_inhoud", "Float", "Bruto inhoud (m³)", precision="1"),
			_v("oppervlakte_gemeten_op", "Date", "Gemeten op", description="Leeg: uit het model overgenomen, niet gemeten."),
			_v("oppervlakte_norm", "Data", "Volgens", description=f"De versie van de norm, bijvoorbeeld {NORM_OPPERVLAKTE}."),
			_v("sectie_ruimte", "Section Break", "Bouwlaag en ruimte", depends_on="eval:['Bouwlaag','Ruimte'].includes(doc.xyz_soort_locatie)"),
			_v("peil", "Float", "Peil (m)", precision="3", description="Hoogte van de vloer ten opzichte van het peil van het gebouw."),
			_v("ruimtefunctie", "Data", "Functie van de ruimte", in_standard_filter=1),
			_v("zone", "Data", "Zone"),
			_v("kolom_ruimte", "Column Break"),
			_v("hoogte", "Float", "Hoogte (m)", precision="2"),
			_v("bezetting", "Int", "Bezetting (personen)"),
			_v("gewenste_temperatuur", "Float", "Gewenste temperatuur (°C)", precision="1"),
			_v("sectie_staat", "Section Break", "Staat", depends_on=_binnen),
			_v("conditie", "Select", "Conditie", options="\n" + "\n".join(CONDITIES), description="Conditiescore volgens NEN 2767: 1 is nieuwbouw, 6 is zeer slecht."),
			_v("kolom_staat", "Column Break"),
			_v("conditie_datum", "Date", "Conditie gemeten op"),
			_v("sectie_model", "Section Break", "Model (IFC)", depends_on="eval:doc.xyz_soort_locatie", collapsible=1),
			_v("model", "Attach", "Model", description="Het IFC-bestand van dit gebouw. Lees het in met de knop IFC inlezen."),
			_v("model_ingelezen", "Datetime", "Model ingelezen op", read_only=1),
			_v("niet_in_model", "Check", "Niet meer in het model", read_only=1),
			_v("niet_in_model_sinds", "Date", "Niet meer in het model sinds", read_only=1, depends_on="xyz_niet_in_model"),
			_v("kolom_model", "Column Break"),
			_v("ifc_klasse", "Data", "IFC-klasse", read_only=1),
			_v("ifc_globalid", "Data", "GlobalId", read_only=1, search_index=1),
			_v("ifc_project", "Data", "Model (GlobalId van het project)", read_only=1, search_index=1),
			_v("sectie_eigenschappen", "Section Break", "Eigenschappen uit het model", depends_on="xyz_ifc_globalid", collapsible=1),
			_v("ifc_eigenschappen", "Table", "Eigenschappen", options="IFC Eigenschap", read_only=1),
		],
		"is_group",
	),
}

# De code werkt met de korte naam (`soort_locatie`), de database met het veld van de laag (`xyz_soort_locatie`).
VELDEN["Project"] = [_v("locatie", "Link", "Plek van het werk", options="Location", insert_after="xyz_adres", description="Waar het werk is: een plek van de soort Werk, met adres en ligging. Lopende werken staan op de kaart.")]
PLEK = {v["fieldname"][len(VOORVOEGSEL):]: v["fieldname"] for v in VELDEN["Location"]}


def _p(waarden: dict) -> dict:
	"""Korte namen naar de velden van de laag op Location; standaardvelden blijven zoals ze zijn."""
	return {PLEK.get(k, k): v for k, v in waarden.items()}


def plekvelden(*namen: str) -> list[str]:
	"""Velden om van Location te lezen, met de korte naam als naam in de uitkomst."""
	return [f"{PLEK[n]} as {n}" if n in PLEK else n for n in namen]


# De Nederlandse naam bij een IFC-klasse; wat hier niet staat, heet zoals de klasse zonder "Ifc".
KLASSEN = {
	"IFCLIGHTFIXTURE": "Verlichtingsarmatuur", "IFCLAMP": "Lamp", "IFCSPACEHEATER": "Radiator of convector", "IFCBOILER": "Ketel",
	"IFCUNITARYEQUIPMENT": "Klimaatunit", "IFCCHILLER": "Koelmachine", "IFCPUMP": "Pomp", "IFCFAN": "Ventilator",
	"IFCAIRTERMINAL": "Luchtrooster", "IFCAIRTERMINALBOX": "Naregelaar", "IFCAIRTOAIRHEATRECOVERY": "Warmteterugwinning",
	"IFCSENSOR": "Sensor", "IFCACTUATOR": "Aandrijving", "IFCCONTROLLER": "Regelaar", "IFCALARM": "Melder of alarm",
	"IFCUNITARYCONTROLELEMENT": "Bedieningspaneel", "IFCELECTRICDISTRIBUTIONBOARD": "Verdeelkast", "IFCOUTLET": "Wandcontactdoos",
	"IFCSWITCHINGDEVICE": "Schakelaar", "IFCELECTRICAPPLIANCE": "Elektrisch apparaat", "IFCELECTRICGENERATOR": "Generator",
	"IFCELECTRICFLOWSTORAGEDEVICE": "Accu of batterij", "IFCSOLARDEVICE": "Zonnepanelen", "IFCTRANSFORMER": "Transformator",
	"IFCSANITARYTERMINAL": "Sanitair", "IFCWASTETERMINAL": "Afvoerput", "IFCTANK": "Vat of tank", "IFCVALVE": "Afsluiter",
	"IFCFIRESUPPRESSIONTERMINAL": "Blusmiddel", "IFCTRANSPORTELEMENT": "Lift of transport", "IFCDOOR": "Deur", "IFCWINDOW": "Raam",
	"IFCCOMMUNICATIONSAPPLIANCE": "Communicatieapparatuur", "IFCAUDIOVISUALAPPLIANCE": "Beeld en geluid", "IFCDUCTSEGMENT": "Luchtkanaal",
	"IFCPIPESEGMENT": "Leiding", "IFCCABLECARRIERSEGMENT": "Kabelgoot", "IFCFLOWMETER": "Meter", "IFCHEATEXCHANGER": "Warmtewisselaar",
	"IFCCOIL": "Batterij (lucht)", "IFCHUMIDIFIER": "Bevochtiger", "IFCFILTER": "Filter", "IFCDAMPER": "Klep", "IFCMEDICALDEVICE": "Medisch apparaat",
	"IFCPROTECTIVEDEVICE": "Beveiligingstoestel", "IFCSTACKTERMINAL": "Dakdoorvoer", "IFCWALL": "Wand", "IFCSLAB": "Vloer", "IFCROOF": "Dak",
	"IFCCOLUMN": "Kolom", "IFCBEAM": "Balk", "IFCSTAIR": "Trap", "IFCCOVERING": "Afwerking", "IFCFURNITURE": "Meubilair",
}
KLASSE_LOCATIE = {"IFCSITE": "Locatie", "IFCBUILDING": "Gebouw", "IFCBUILDINGSTOREY": "Bouwlaag", "IFCSPACE": "Ruimte"}


def na_migratie():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(VELDEN, update=True)


# --- de boom ---------------------------------------------------------------------------------------------------------


def _omhoog(locatie: str | None):
	"""De locatie en alles erboven, van onder naar boven."""
	gezien = set()
	while locatie and locatie not in gezien:
		gezien.add(locatie)
		rij = frappe.db.get_value("Location", locatie, plekvelden("name", "soort_locatie", "bedrijf", "parent_location"), as_dict=True)
		if not rij:
			return
		yield rij
		locatie = rij.parent_location


def gebouw_van(locatie: str | None) -> str | None:
	return next((r.name for r in _omhoog(locatie) if r.soort_locatie == "Gebouw"), None)


def bedrijf_van(locatie: str | None) -> str | None:
	return next((r.bedrijf for r in _omhoog(locatie) if r.bedrijf), None)


def _vrije_naam(naam: str, eigen: str | None = None) -> str:
	"""Een naam die in `Location` nog niet bestaat (of al van dit document is)."""
	naam = re.sub(r"\s+", " ", naam).strip()[:130] or _("Naamloos")
	kandidaat, nr = naam, 1
	while frappe.db.exists("Location", kandidaat) and kandidaat != eigen:
		nr += 1
		kandidaat = f"{naam} ({nr})"
	return kandidaat


# --- IFC lezen -------------------------------------------------------------------------------------------------------


def _jaren(waarde) -> int | None:
	"""Een levensduur uit IFC: een getal in jaren, of een duur volgens ISO 8601 (`P15Y`)."""
	if isinstance(waarde, (int, float)):
		return cint(waarde) or None
	m = re.match(r"P(\d+)Y", str(waarde or ""))
	return int(m.group(1)) if m else None


def _datum(waarde) -> str | None:
	try:
		return str(getdate(str(waarde)[:10])) if waarde else None
	except Exception:
		return None


def _conditie(waarde) -> str | None:
	m = re.match(r"\s*([1-6])\b", str(waarde or ""))
	return next((c for c in CONDITIES if m and c.startswith(m.group(1))), None)


def _regels(ding: dict) -> list[dict]:
	return [{"groep": e["set"][:140], "naam": e["naam"][:140], "waarde": e["waarde"]} for e in ding["eigenschappen"]]


def _nlsfb(ding: dict) -> dict:
	for c in ding["classificatie"]:
		bron = c["bron"].lower().replace(" ", "").replace("-", "/")
		if "sfb" in bron or (not c["bron"] and re.match(r"^\d\d(\.\d+)?$", c["code"])):
			return {"nlsfb": c["code"], "nlsfb_omschrijving": c["naam"]}
	return {}


def _uit_model_element(ding: dict) -> dict:
	"""Wat de standaard-eigenschappen van IFC over een ding zeggen, als velden van Gebouwelement."""
	e = lambda s, *n: ifc.eigenschap(ding, s, *n)  # noqa: E731
	uit = {
		"merk": e("Pset_ManufacturerTypeInformation", "Manufacturer"),
		"type_aanduiding": e("Pset_ManufacturerTypeInformation", "ModelLabel"),
		"artikelnummer": e("Pset_ManufacturerTypeInformation", "ModelReference", "ArticleNumber", "GlobalTradeItemNumber"),
		"bouwjaar": cint(e("Pset_ManufacturerTypeInformation", "ProductionYear")) or None,
		"serienummer": e("Pset_ManufacturerOccurrence", "SerialNumber"),
		"barcode": e("Pset_ManufacturerOccurrence", "BarCode"),
		"installatiedatum": _datum(e("Pset_ManufacturerOccurrence", "AcquisitionDate")),
		"garantie_tot": _datum(e("Pset_Warranty", "WarrantyEndDate")),
		"levensduur": _jaren(e("Pset_ServiceLife", "ServiceLifeDuration")),
		"conditie": _conditie(e("Pset_Condition", "AssessmentCondition")),
		"conditie_datum": _datum(e("Pset_Condition", "AssessmentDate")),
		**_nlsfb(ding),
	}
	return {k: v for k, v in uit.items() if v not in (None, "")}


def _uit_model_plek(ding: dict) -> dict:
	"""Wat het model over een gebouw, bouwlaag of ruimte zegt, voor de velden die alleen gevuld worden als ze leeg zijn."""
	e = lambda s, *n: ifc.eigenschap(ding, s, *n)  # noqa: E731
	klasse, uit = ding["klasse"], {}
	if klasse == "IFCBUILDING":
		uit = {
			"bouwjaar": cint(e("Pset_BuildingCommon", "YearOfConstruction")) or None,
			"aantal_bouwlagen": cint(e("Pset_BuildingCommon", "NumberOfStoreys")) or None,
			"bvo": flt(e("Qto_BuildingBaseQuantities", "GrossFloorArea") or e("BaseQuantities", "GrossFloorArea")) or None,
			"nvo": flt(e("Qto_BuildingBaseQuantities", "NetFloorArea") or e("BaseQuantities", "NetFloorArea")) or None,
			"bruto_inhoud": flt(e("Qto_BuildingBaseQuantities", "GrossVolume") or e("BaseQuantities", "GrossVolume")) or None,
		}
	elif klasse == "IFCBUILDINGSTOREY":
		uit = {
			"bvo": flt(e("Qto_BuildingStoreyBaseQuantities", "GrossFloorArea") or e("BaseQuantities", "GrossFloorArea")) or None,
			"nvo": flt(e("Qto_BuildingStoreyBaseQuantities", "NetFloorArea") or e("BaseQuantities", "NetFloorArea")) or None,
		}
	elif klasse == "IFCSPACE":
		uit = {
			"nvo": flt(e("Qto_SpaceBaseQuantities", "NetFloorArea") or e("BaseQuantities", "NetFloorArea") or e("Pset_SpaceCommon", "NetPlannedArea")) or None,
			"bvo": flt(e("Qto_SpaceBaseQuantities", "GrossFloorArea") or e("BaseQuantities", "GrossFloorArea") or e("Pset_SpaceCommon", "GrossPlannedArea")) or None,
			"hoogte": flt(e("Qto_SpaceBaseQuantities", "Height", "FinishCeilingHeight") or e("BaseQuantities", "Height")) or None,
			"bezetting": cint(e("Pset_SpaceOccupancyRequirements", "OccupancyNumber")) or None,
			"gewenste_temperatuur": flt(e("Pset_SpaceThermalRequirements", "SpaceTemperature", "SpaceTemperatureMin")) or None,
		}
	uit["conditie"] = _conditie(e("Pset_Condition", "AssessmentCondition"))
	return {k: v for k, v in uit.items() if v not in (None, "")}


def _inhoud(bestand: str) -> str:
	"""De tekst van een IFC-bestand dat in de omgeving staat (de url van een File)."""
	naam = frappe.db.get_value("File", {"file_url": bestand}, "name")
	if not naam:
		frappe.throw(_("Het bestand {0} staat niet in deze omgeving.").format(bestand))
	doc = frappe.get_doc("File", naam)
	doc.check_permission("read")
	ruw = doc.get_content()
	return ruw.decode("utf-8", errors="replace") if isinstance(ruw, bytes) else ruw


@frappe.whitelist(methods=["POST"])
def ifc_inlezen(bestand: str, onder: str | None = None, bedrijf: str | None = None, schil: int = 0) -> dict:
	"""Leest een IFC-model naar de boom van plekken en naar gebouwelementen.

	`bestand` is de url van het bestand in de omgeving. Met `onder` komen de gebouwen onder die plek te hangen (de
	locatie waar ze staan) en wordt de `IfcSite` van het model die plek; zonder wordt de site een nieuwe locatie.
	Opnieuw lezen werkt bij op `GlobalId`. Geeft de aantallen terug; een groot model wordt op de achtergrond gelezen
	(`achtergrond: True`) en de gebruiker krijgt een melding als het klaar is."""
	frappe.has_permission("Location", "create", throw=True)
	frappe.has_permission("Gebouwelement", "create", throw=True)
	tekst = _inhoud(bestand)
	if len(tekst) > GROOT:
		frappe.enqueue("openaec_bouw.vastgoed.lees_op_achtergrond", queue="long", timeout=3600, bestand=bestand, onder=onder, bedrijf=bedrijf, schil=cint(schil), gebruiker=frappe.session.user)
		return {"achtergrond": True}
	return lees_model(tekst, onder=onder, bedrijf=bedrijf, schil=cint(schil), bestand=bestand)


def lees_op_achtergrond(bestand: str, onder: str | None, bedrijf: str | None, schil: int, gebruiker: str) -> None:
	"""Leest een groot model in de wachtrij en meldt de gebruiker hoe het afliep."""
	try:
		t = lees_model(_inhoud(bestand), onder=onder, bedrijf=bedrijf, schil=schil, bestand=bestand)
		frappe.db.commit()
		onderwerp = _("Model ingelezen: {0} plekken en {1} elementen").format(t.locaties_nieuw + t.locaties_bijgewerkt, t.elementen_nieuw + t.elementen_bijgewerkt)
		naar = t.gebouwen[0] if t.gebouwen else onder
	except Exception as fout:
		frappe.db.rollback()
		frappe.log_error(title="IFC inlezen mislukt")
		onderwerp, naar = _("Het model kon niet worden ingelezen: {0}").format(str(fout)[:200]), onder
	frappe.get_doc({"doctype": "Notification Log", "for_user": gebruiker, "type": "Alert", "subject": onderwerp, "document_type": "Location" if naar else None, "document_name": naar}).insert(ignore_permissions=True)
	frappe.db.commit()


def lees_model(tekst: str, onder: str | None = None, bedrijf: str | None = None, schil: int = 0, bestand: str | None = None) -> dict:
	try:
		model = ifc.lees(tekst, schil=bool(schil))
	except ValueError as fout:
		frappe.throw(str(fout))
	project = model["project"]["globalid"]
	if not model["ruimtelijk"]:
		frappe.throw(_("In dit model staat geen locatie, gebouw, bouwlaag of ruimte."))
	if onder and not frappe.db.exists("Location", onder):
		frappe.throw(_("De plek {0} bestaat niet.").format(onder))
	bedrijf = bedrijf or bedrijf_van(onder)
	nu, vandaag = now_datetime(), today()
	tel = frappe._dict(locaties_nieuw=0, locaties_bijgewerkt=0, elementen_nieuw=0, elementen_bijgewerkt=0, niet_meer_in_model=0, terug_in_model=0)

	plek: dict[str, str] = {}  # globalid -> naam van de Location
	gebouw_naam: dict[str, str] = {}  # globalid -> korte naam van het gebouw erboven
	for ding in model["ruimtelijk"]:
		klasse, gid = ding["klasse"], ding["globalid"]
		boven = plek.get(ding["ouder"]) or onder
		if klasse == "IFCSITE" and onder:
			# De locatie bestaat al in ERPNext; het model vult alleen de ligging aan.
			plek[gid] = onder
			_vul_leeg("Location", onder, _p(_ligging(ding, model)))
			continue
		# BIM basis ILS: bij een ruimte is Name het nummer en LongName de naam.
		if klasse == "IFCSPACE":
			code, korte = ding["naam"], ding["lange_naam"] or ding["naam"]
			korte_naam = f"{code} {korte}".strip() if korte != code else code
		else:
			code, korte_naam = "", ding["naam"] or ding["lange_naam"] or KLASSE_LOCATIE[klasse]
		in_gebouw = gebouw_naam.get(ding["ouder"])
		gebouw_naam[gid] = korte_naam if klasse == "IFCBUILDING" else (in_gebouw or "")
		volle_naam = f"{in_gebouw} - {korte_naam}" if in_gebouw and klasse != "IFCBUILDING" else korte_naam
		vast = {
			"soort_locatie": KLASSE_LOCATIE[klasse],
			"korte_naam": korte_naam,
			"parent_location": boven,
			"is_group": 0 if klasse == "IFCSPACE" else 1,
			"ifc_klasse": {"IFCSITE": "IfcSite", "IFCBUILDING": "IfcBuilding", "IFCBUILDINGSTOREY": "IfcBuildingStorey", "IFCSPACE": "IfcSpace"}[klasse],
			"ifc_globalid": gid,
			"ifc_project": project,
			"model_ingelezen": nu,
			"niet_in_model": 0,
			"niet_in_model_sinds": None,
		}
		if code:
			vast["locatiecode"] = code
		if klasse == "IFCBUILDINGSTOREY" and ding.get("peil") is not None:
			vast["peil"] = flt(ding["peil"])
		if klasse == "IFCSPACE":
			vast["zone"] = ding.get("zone") or None
		leeg = _uit_model_plek(ding)
		if klasse == "IFCSPACE":
			leeg["ruimtefunctie"] = ding["omschrijving"] or ding["objecttype"] or ding["lange_naam"]
		if klasse in ("IFCSITE", "IFCBUILDING"):
			leeg.update(_ligging(ding, model))
		if klasse == "IFCBUILDING" and bestand:
			vast["model"] = bestand
		if any(k in leeg for k in ("bvo", "nvo")):
			leeg["oppervlakte_norm"] = _("Uit het model, niet gemeten")
		if bedrijf:
			leeg["bedrijf"] = bedrijf

		naam = frappe.db.get_value("Location", {PLEK["ifc_globalid"]: gid}, "name") if gid else None
		if naam:
			doc = frappe.get_doc("Location", naam)
			if doc.get(PLEK["niet_in_model"]):
				tel.terug_in_model += 1
			tel.locaties_bijgewerkt += 1
		else:
			doc = frappe.new_doc("Location")
			doc.location_name = _vrije_naam(volle_naam)
			tel.locaties_nieuw += 1
		doc.update(_p(vast))
		for veld, waarde in _p(leeg).items():
			if waarde not in (None, "") and not doc.get(veld):
				doc.set(veld, waarde)
		doc.set(PLEK["ifc_eigenschappen"], _regels(ding))
		doc.flags.ignore_permissions = True
		doc.save()
		plek[gid] = doc.name

	gezien = set()
	bestaand = {r.ifc_globalid: r.name for r in frappe.get_all("Gebouwelement", filters={"ifc_project": project}, fields=["name", "ifc_globalid"])} if project else {}
	for ding in model["elementen"]:
		gid = ding["globalid"]
		locatie = plek.get(ding["in"])
		if not locatie:
			continue
		gezien.add(gid)
		klasse = ding["klasse"]
		naam = bestaand.get(gid) or (frappe.db.get_value("Gebouwelement", {"ifc_globalid": gid}, "name") if gid else None)
		if naam:
			doc = frappe.get_doc("Gebouwelement", naam)
			if doc.status == "Niet meer in het model":
				doc.status = "In gebruik"
				tel.terug_in_model += 1
			tel.elementen_bijgewerkt += 1
		else:
			doc = frappe.new_doc("Gebouwelement")
			tel.elementen_nieuw += 1
		doc.update(
			{
				"naam": (ding["naam"] or ding["type"] or KLASSEN.get(klasse) or klasse)[:140],
				"locatie": locatie,
				"ifc_klasse": "Ifc" + klasse[3:].title() if klasse not in _SCHRIJFWIJZE else _SCHRIJFWIJZE[klasse],
				"ifc_soort": ding["soort"] or ding["objecttype"],
				"ifc_type": ding["type"][:140],
				"ifc_globalid": gid,
				"ifc_project": project,
			}
		)
		leeg = {"soort": _soort(ding), "kenmerk": ding["tag"], "bedrijf": bedrijf, **_uit_model_element(ding)}
		for veld, waarde in leeg.items():
			if waarde not in (None, "") and not doc.get(veld):
				doc.set(veld, waarde)
		doc.set("eigenschappen", _regels(ding))
		doc.flags.ignore_permissions = True
		doc.save()

	# Wat bij dit model hoorde en er nu niet meer in staat: niet weggooien, wel zeggen.
	if project:
		for naam in frappe.get_all("Gebouwelement", filters={"ifc_project": project, "ifc_globalid": ("not in", list(gezien) or [""]), "status": ("!=", "Niet meer in het model")}, pluck="name"):
			frappe.db.set_value("Gebouwelement", naam, {"status": "Niet meer in het model", "niet_in_model_sinds": vandaag})
			tel.niet_meer_in_model += 1
		for naam in frappe.get_all("Location", filters=_p({"ifc_project": project, "ifc_globalid": ("not in", list(plek) or [""]), "niet_in_model": 0}), pluck="name"):
			frappe.db.set_value("Location", naam, _p({"niet_in_model": 1, "niet_in_model_sinds": vandaag}))
			tel.niet_meer_in_model += 1
	tel.update(schema=model["schema"], model=model["project"]["naam"], gebouwen=[plek[d["globalid"]] for d in model["ruimtelijk"] if d["klasse"] == "IFCBUILDING"])
	return tel


# De schrijfwijze van klassen waar `title()` niet klopt, voor het veld IFC-klasse.
_SCHRIJFWIJZE = {
	"IFCLIGHTFIXTURE": "IfcLightFixture", "IFCSPACEHEATER": "IfcSpaceHeater", "IFCUNITARYEQUIPMENT": "IfcUnitaryEquipment",
	"IFCAIRTERMINAL": "IfcAirTerminal", "IFCAIRTERMINALBOX": "IfcAirTerminalBox", "IFCAIRTOAIRHEATRECOVERY": "IfcAirToAirHeatRecovery",
	"IFCUNITARYCONTROLELEMENT": "IfcUnitaryControlElement", "IFCELECTRICDISTRIBUTIONBOARD": "IfcElectricDistributionBoard",
	"IFCSWITCHINGDEVICE": "IfcSwitchingDevice", "IFCELECTRICAPPLIANCE": "IfcElectricAppliance", "IFCELECTRICGENERATOR": "IfcElectricGenerator",
	"IFCELECTRICFLOWSTORAGEDEVICE": "IfcElectricFlowStorageDevice", "IFCSOLARDEVICE": "IfcSolarDevice", "IFCSANITARYTERMINAL": "IfcSanitaryTerminal",
	"IFCWASTETERMINAL": "IfcWasteTerminal", "IFCFIRESUPPRESSIONTERMINAL": "IfcFireSuppressionTerminal", "IFCTRANSPORTELEMENT": "IfcTransportElement",
	"IFCCOMMUNICATIONSAPPLIANCE": "IfcCommunicationsAppliance", "IFCAUDIOVISUALAPPLIANCE": "IfcAudioVisualAppliance", "IFCDUCTSEGMENT": "IfcDuctSegment",
	"IFCPIPESEGMENT": "IfcPipeSegment", "IFCCABLECARRIERSEGMENT": "IfcCableCarrierSegment", "IFCFLOWMETER": "IfcFlowMeter",
	"IFCHEATEXCHANGER": "IfcHeatExchanger", "IFCMEDICALDEVICE": "IfcMedicalDevice", "IFCPROTECTIVEDEVICE": "IfcProtectiveDevice",
	"IFCSTACKTERMINAL": "IfcStackTerminal",
}


def _soort(ding: dict) -> str:
	"""De Nederlandse soortnaam; bij een eigen soort in het model (`USERDEFINED` met een objecttype) die naam."""
	return ding["objecttype"] if ding["objecttype"] and not ding["soort"] else KLASSEN.get(ding["klasse"], ding["klasse"][3:].title())


def _ligging(ding: dict, model: dict) -> dict:
	"""Adres en coördinaten van een locatie of gebouw uit het model: breedte en lengte, en RD als het model die geeft."""
	adres, uit = ding.get("adres") or {}, {}
	if adres:
		uit.update(straat_huisnummer=adres.get("straat"), postcode=adres.get("postcode"), plaats=adres.get("plaats"))
	kaart = model.get("kaart")
	if kaart and "28992" in (kaart.get("crs") or "") and kaart.get("x") and kaart.get("y"):
		uit.update(rd_x=flt(kaart["x"]), rd_y=flt(kaart["y"]))
	breedte, lengte = ding.get("breedte"), ding.get("lengte")
	if not (breedte and lengte) and uit.get("rd_x"):
		breedte, lengte = ifc.rd_naar_wgs(uit["rd_x"], uit["rd_y"])
	if breedte and lengte:
		uit.update(latitude=breedte, longitude=lengte)
		if not uit.get("rd_x"):
			uit["rd_x"], uit["rd_y"] = ifc.wgs_naar_rd(breedte, lengte)
	return {k: v for k, v in uit.items() if v not in (None, "")}


def _vul_leeg(doctype: str, naam: str, waarden: dict) -> None:
	huidig = frappe.db.get_value(doctype, naam, list(waarden), as_dict=True) if waarden else {}
	nieuw = {k: v for k, v in waarden.items() if not huidig.get(k)}
	if nieuw:
		frappe.db.set_value(doctype, naam, nieuw)


# --- overzicht -------------------------------------------------------------------------------------------------------


@frappe.whitelist()
def overzicht(locatie: str) -> dict:
	"""Wat er onder een plek hangt: aantallen per soort plek en per soort element, voor de kaart op het formulier."""
	frappe.has_permission("Location", "read", locatie, throw=True)
	lft, rgt = frappe.db.get_value("Location", locatie, ["lft", "rgt"])
	plekken = frappe.get_all("Location", filters={"lft": (">=", lft), "rgt": ("<=", rgt)}, fields=plekvelden("name", "soort_locatie"))
	namen = [p.name for p in plekken]
	per_soort: dict[str, int] = {}
	for p in plekken:
		if p.name != locatie and p.soort_locatie:
			per_soort[p.soort_locatie] = per_soort.get(p.soort_locatie, 0) + 1
	per_element: dict[str, int] = {}
	for soort in frappe.get_all("Gebouwelement", filters={"locatie": ("in", namen), "status": ("!=", "Niet meer in het model")}, pluck="soort"):
		per_element[soort or _("Onbekend")] = per_element.get(soort or _("Onbekend"), 0) + 1
	return {"plekken": per_soort, "elementen": sorted(per_element.items(), key=lambda r: -r[1])}
