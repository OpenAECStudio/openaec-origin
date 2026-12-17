"""Het demonstratiebedrijf, deel meetpunten.

Wat dit laat zien: een handvol meetpunten bij gebouwen en installaties uit het vastgoed, elk met twee weken aan
waarden per kwartier. De meeste zijn in orde, één loopt de laatste uren onder zijn grens (de druk van een
cv-installatie) en één is stilgevallen.

Alles is verzonnen, net als de bedrijven.

    bench --site <site> execute openaec_bouw.demo_meetpunten.maak
"""

import math
import random

import frappe
from frappe.utils import add_to_date, now_datetime

from openaec_bouw import meetpunten

# naam, grootheid, eenheid, midden, slag over de dag, ruis, ondergrens, bovengrens
SOORTEN = (
	("Temperatuur kantoor", "Temperatuur", "°C", 20.5, 1.8, 0.2, 17, 25),
	("CO2 vergaderruimte", "CO2", "ppm", 650, 260, 40, None, 1200),
	("Luchtvochtigheid archief", "Luchtvochtigheid", "%", 48, 4, 1.5, 35, 65),
	("Druk cv-installatie", "Druk", "bar", 1.7, 0.05, 0.02, 1.0, 2.5),
	("Trillingen belending", "Trilling", "mm/s", 0.6, 0.5, 0.25, None, 5),
	("Elektra hoofdmeter", "Energie", "kWh", 14, 9, 1.5, None, None),
)


def maak() -> dict:
	if frappe.db.count("Meetpunt"):
		return {"meetpunten": 0}
	rng = random.Random("meetpunten")
	plekken = frappe.get_all("Location", filters={"is_group": 0}, pluck="name", order_by="name", limit=20)
	installaties = frappe.get_all("Gebouwelement", filters={"klant": ("is", "set")}, fields=["name", "locatie", "bedrijf"], order_by="name", limit=5) if frappe.db.exists("DocType", "Gebouwelement") else []
	nu, aantal = now_datetime().replace(second=0, microsecond=0), 0
	for n, (naam, grootheid, eenheid, midden, slag, ruis, onder, boven) in enumerate(SOORTEN):
		cv = grootheid == "Druk" and installaties
		doc = frappe.get_doc(
			{
				"doctype": "Meetpunt",
				"naam": naam,
				"grootheid": grootheid,
				"eenheid": eenheid,
				"locatie": installaties[0].locatie if cv else (plekken[n % len(plekken)] if plekken else None),
				"element": installaties[0].name if cv else None,
				"bedrijf": installaties[0].bedrijf if cv else None,
				"bewaak_onder": int(onder is not None),
				"ondergrens": onder or 0,
				"bewaak_boven": int(boven is not None),
				"bovengrens": boven or 0,
				"stil_na_uren": 6,
				"verantwoordelijke": frappe.session.user,
			}
		).insert()
		stil = grootheid == "Energie"
		waarden = []
		for kwartier in range(14 * 96, -1, -1):
			tijd = add_to_date(nu, minutes=-15 * kwartier)
			if stil and kwartier < 40:
				break
			waarde = midden + slag * math.sin((tijd.hour + tijd.minute / 60 - 9) / 24 * 2 * math.pi) + rng.gauss(0, ruis)
			if grootheid == "Druk" and kwartier < 30:
				waarde -= (30 - kwartier) * 0.03  # de installatie verliest druk
			waarden.append((tijd, round(max(waarde, 0), 2)))
		meetpunten.verwerk(doc, waarden)
		aantal += 1
	meetpunten.dagelijks()
	frappe.db.commit()
	return {"meetpunten": aantal}
