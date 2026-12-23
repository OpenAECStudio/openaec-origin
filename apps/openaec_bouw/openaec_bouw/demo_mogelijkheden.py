"""Het demonstratiebedrijf, deel mogelijkheden: elk bedrijf van de groep gebruikt zijn eigen deel van Origin.

Wat dit laat zien: één omgeving met zeven bedrijven, en geen twee gebruiken hetzelfde. De holding doet geen projecten,
de aannemer gebruikt bijna alles, het adviesbureau ontwerpt en vraagt vergunningen aan maar staat niet op de
bouwplaats, de houthandel en de verhuurder hebben niets met de Wkb. In het scherm Mogelijkheden kies je bovenaan het
bedrijf; het menu Bouwbedrijf volgt het bedrijf van de gebruiker.

`SOORT` zegt per bedrijf wat voor bedrijf het is; het soort bepaalt wat uit gaat (`mogelijkheden.BEDRIJFSTYPEN`).

    bench --site <site> execute openaec_bouw.demo_mogelijkheden.maak

Wat iemand zelf al koos, blijft staan; met `--kwargs "{'opnieuw': 1}"` gaat elk bedrijf terug naar de lijst hieronder.
"""

import frappe

from openaec_bouw import bedrijfsinstellingen, demo, mogelijkheden

# Het soort bedrijf van elk bedrijf van de groep; `mogelijkheden.BEDRIJFSTYPEN` zegt wat daarbij uit gaat.
SOORT = {
	"holding": "Holding",
	"bouw": "Aannemer",
	"installatie": "Installateur",
	"advies": "Ingenieurs- of adviesbureau",
	"sonderingen": "Geotechniek en sonderingen",
	"hout": "Handel",
	"materieel": "Materieelverhuur",
}
UIT = {sleutel: mogelijkheden.BEDRIJFSTYPEN[soort]["uit"] for sleutel, soort in SOORT.items()}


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
		uit[sleutel] = len(mogelijkheden.kies_bedrijfstype(naam, SOORT[sleutel])["uit"])
	frappe.db.commit()
	return uit
