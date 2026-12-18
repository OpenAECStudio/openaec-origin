"""Het demonstratiebedrijf als organisatie, in de goede volgorde: eerst vijf jaar personeel (`demo_loopbaan`), dan de
afdelingen met hun hoofden (die kiezen op de functies van nu), dan de verkooptrechter (de offertes staan op naam van het
hoofd verkoop) en als laatste de juridische zaken (de arbeidszaak gaat over iemand die is vertrokken, en het hoofd
juridische zaken is de behandelaar). Elk deel maakt bij opnieuw draaien niets dubbel.

    bench --site <site> execute openaec_bouw.demo_organisatie.maak
"""

import frappe

from openaec_bouw import demo_afdelingen, demo_juridisch, demo_loopbaan, demo_verkoop


def maak(zaad: int = 2026) -> dict:
	frappe.only_for("System Manager")
	return {
		"loopbaan": demo_loopbaan.maak(zaad),
		"afdelingen": demo_afdelingen.maak(zaad),
		"verkoop": demo_verkoop.maak(zaad),
		"juridisch": demo_juridisch.maak(zaad),
	}
