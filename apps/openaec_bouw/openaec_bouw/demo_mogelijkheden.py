"""Het demonstratiebedrijf, deel mogelijkheden: elk bedrijf van de groep gebruikt zijn eigen deel van XYZ.

Wat dit laat zien: één omgeving met zeven bedrijven, en geen twee gebruiken hetzelfde. De holding doet geen projecten,
de aannemer gebruikt bijna alles, het adviesbureau ontwerpt en vraagt vergunningen aan maar staat niet op de
bouwplaats, de houthandel en de verhuurder hebben niets met de Wkb. In het scherm Mogelijkheden kies je bovenaan het
bedrijf; het menu Bouwbedrijf volgt het bedrijf van de gebruiker.

`UIT` zegt per bedrijf wat het uitzet; al het andere blijft aan. Het magazijn werkt andersom (een vinkje per bedrijf)
en is van `demo_magazijn`.

    bench --site <site> execute openaec_bouw.demo_mogelijkheden.maak

Wat iemand zelf al koos, blijft staan; met `--kwargs "{'opnieuw': 1}"` gaat elk bedrijf terug naar de lijst hieronder.
"""

import frappe

from openaec_bouw import bedrijfsinstellingen, demo, mogelijkheden

_BOUWPLAATS = ["projecten/uitvoering", "projecten/aannemerij", "projecten/vergunningen", "projecten/kwaliteitsborging"]

UIT = {
	# Bestuurt en rekent door: geen projecten, geen bouwplaats, geen klantenportaal. Wel de panden van de groep.
	"holding": ["projecten/projecten", "projecten/ontwerp", *_BOUWPLAATS, "projecten/veiligheid", "projecten/onderhanden-werk", "website/portaal"],
	# Bouwt: bijna alles, behalve het ontwerpwerk van een bureau.
	"bouw": ["projecten/ontwerp"],
	# Installeert in de werken van anderen: uitvoering en onderhanden werk, zonder eigen vergunningen of borging.
	"installatie": ["projecten/ontwerp", "projecten/aannemerij", "projecten/vergunningen", "projecten/kwaliteitsborging", "vastgoed/vastgoed"],
	# Ontwerpt en vraagt vergunningen aan; staat niet op de bouwplaats.
	"advies": ["projecten/uitvoering", "projecten/aannemerij", "projecten/kwaliteitsborging", "projecten/veiligheid", "vastgoed/vastgoed"],
	# Veldwerk per opdracht.
	"sonderingen": ["projecten/ontwerp", "projecten/aannemerij", "projecten/vergunningen", "projecten/kwaliteitsborging", "vastgoed/vastgoed", "website/portaal"],
	# Handel: verkoop, inkoop en het magazijn; geen bouwprojecten.
	"hout": ["projecten/ontwerp", *_BOUWPLAATS, "projecten/onderhanden-werk", "vastgoed/vastgoed"],
	# Verhuur: geen bouwplaats, geen portaal.
	"materieel": ["projecten/ontwerp", *_BOUWPLAATS, "projecten/onderhanden-werk", "vastgoed/vastgoed", "website/portaal"],
}


def maak(opnieuw: int | str = 0) -> dict:
	"""Zet per bedrijf van de groep uit wat het niet gebruikt. Geeft per bedrijf het aantal onderdelen dat uit staat,
	of "bestond al" als het bedrijf al een eigen keuze had."""
	frappe.only_for("System Manager")
	bedrijven = {b["sleutel"]: b["naam"] for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])}
	if not bedrijven:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	uit = {}
	for sleutel, naam in bedrijven.items():
		bedrijfsinstellingen.voor(naam)
		if mogelijkheden.uit_bij(naam) and not frappe.utils.cint(opnieuw):
			uit[sleutel] = "bestond al"
			continue
		paden = sorted(UIT[sleutel])
		frappe.db.set_value("Bedrijfsinstellingen", naam, mogelijkheden.VELD_UIT, "\n".join(paden))
		uit[sleutel] = len(paden)
	frappe.db.commit()
	return uit
