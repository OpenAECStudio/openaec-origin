"""Codes en etiketten: een QR-code op een magazijn, een installatie of een ruimte, en stickers voor wat geen code heeft.

Een QR-code is een adres op deze omgeving: `/c/<soort>/<naam>`. Wie hem met de camera van zijn telefoon scant, komt
(na inloggen) waar hij wezen moet; de scanner van het magazijn herkent hetzelfde adres en hoeft er niet voor naar het
net.

- `m` een magazijn of vak: de scanner weet waar je staat;
- `e` een gebouwelement (installatie): het formulier, met wat eraan hangt;
- `r` een plek (ruimte, bouwlaag, gebouw): het formulier van de plek;
- `p` een artikel zonder streepjescode: de scanner zoekt het artikel op;
- `g` een stuk materieel of gereedschap: wie heeft het, waar is het, en meenemen of terugbrengen (`/materieel/<naam>`).

Er komt geen veld bij: de code is de naam van het document. Hernoem je het document, dan klopt de sticker niet meer.

De stickers staan op `/etiketten`: een vel om af te drukken, per soort, met wat je mag lezen.
"""

import io
from urllib.parse import quote

import frappe
from frappe import _

from openaec_bouw import start, voorraad

SOORTEN = {
	"m": {"doctype": "Warehouse", "titel": "Magazijnen en vakken", "naam": "warehouse_name"},
	"e": {"doctype": "Gebouwelement", "titel": "Installaties en elementen", "naam": "naam"},
	"r": {"doctype": "Location", "titel": "Ruimten en plekken", "naam": "location_name"},
	"p": {"doctype": "Item", "titel": "Artikelen zonder streepjescode", "naam": "item_name"},
	"g": {"doctype": "Materieel", "titel": "Materieel en gereedschap", "naam": "naam"},
}
# Meer past niet zinvol op één vel; wie meer wil, filtert.
MEESTE = 300


def pad(soort: str, naam: str) -> str:
	"""Het adres op de sticker, zonder de naam van de omgeving."""
	if soort not in SOORTEN:
		frappe.throw(_("Onbekende soort code {0}").format(soort))
	return f"/c/{soort}/{quote(naam, safe='')}"


def adres(soort: str, naam: str) -> str:
	return frappe.utils.get_url(pad(soort, naam))


def doel(soort: str, naam: str) -> str:
	"""Waar een gescande code heen gaat. Een onbekende soort of een document dat er niet is, geeft niets."""
	s = SOORTEN.get(soort)
	if not s or not naam or not frappe.db.exists(s["doctype"], naam):
		return ""
	if soort == "m":
		return f"/magazijn?m={quote(naam, safe='')}"
	if soort == "p":
		return f"/magazijn?code={quote(naam, safe='')}"
	if soort == "g":
		return f"/materieel/{quote(naam, safe='')}"
	return f"/desk/{frappe.scrub(s['doctype']).replace('_', '-')}/{quote(naam, safe='')}"


def qr_svg(tekst: str) -> str:
	"""De QR-code als SVG, zonder vaste maat: het etiket bepaalt hoe groot hij wordt."""
	import pyqrcode

	buffer = io.BytesIO()
	pyqrcode.create(tekst, error="M").svg(buffer, scale=4, quiet_zone=2, xmldecl=False, svgns=True, omithw=True)
	return buffer.getvalue().decode()


def _rijen(soort: str, bedrijf: str | None, plek: str | None, namen: list[str] | None) -> list[dict]:
	"""Wat op het vel komt: naam, de regel eronder en het document. Alleen wat de gebruiker mag lezen."""
	s = SOORTEN[soort]
	filters, velden, volgorde = {}, ["name", f"{s['naam']} as titel"], s["naam"]
	if namen:
		filters["name"] = ("in", namen)
	if soort == "m":
		filters.update({"is_group": 0, "disabled": 0})
		velden.append("company as onder")
		if bedrijf:
			filters["company"] = bedrijf
	elif soort == "e":
		velden.append("locatie as onder")
		if bedrijf:
			filters["bedrijf"] = bedrijf
		if plek:
			filters["locatie"] = ("in", [plek, *frappe.get_all("Location", filters={"parent_location": plek}, pluck="name")])
	elif soort == "r":
		velden.append("parent_location as onder")
		if plek:
			filters["parent_location"] = plek
	elif soort == "g":
		filters["status"] = ("!=", "Afgevoerd")
		velden += ["soort as onder", "nummer"]
		if bedrijf:
			filters["bedrijf"] = bedrijf
	else:
		# Alleen wat op voorraad ligt en nergens een streepjescode heeft: op het artikel niet, en op een product niet.
		filters.update({"is_stock_item": 1, "disabled": 0, "has_variants": 0})
		velden.append("stock_uom as onder")
		met_code = set(frappe.get_all("Item Barcode", filters={"parenttype": "Item"}, pluck="parent"))
		met_code |= set(frappe.get_all("Voorraadproduct", filters={"ean": ("is", "set")}, pluck="artikel"))
		if met_code and not namen:
			filters["name"] = ("not in", list(met_code))
	return frappe.get_list(s["doctype"], filters=filters, fields=velden, order_by=volgorde, limit_page_length=MEESTE)


def etiketten(soort: str, bedrijf: str | None = None, plek: str | None = None, namen: list[str] | None = None) -> list[dict]:
	"""De etiketten van een soort: titel, de regel eronder, het adres en de QR-code. Voor wie in het bureaublad werkt."""
	if not start.mag_zien():
		frappe.throw(_("Niet toegestaan"), frappe.PermissionError)
	if soort not in SOORTEN:
		frappe.throw(_("Onbekende soort code {0}").format(soort))
	if soort in ("m", "p") and not voorraad.aan():
		frappe.throw(_("De module Voorraad en magazijn staat uit"))
	uit = []
	for rij in _rijen(soort, bedrijf, plek, namen):
		# Een artikel krijgt zijn eigen code op de sticker: de scanner zoekt die op, ook zonder bereik naar het adres.
		tekst = rij.name if soort == "p" else adres(soort, rij.name)
		onder = " · ".join(x for x in (rij.get("nummer"), rij.onder) if x) if soort == "g" else rij.onder
		uit.append({"naam": rij.name, "titel": rij.titel or rij.name, "onder": onder, "tekst": tekst, "qr": qr_svg(tekst)})
	return uit
