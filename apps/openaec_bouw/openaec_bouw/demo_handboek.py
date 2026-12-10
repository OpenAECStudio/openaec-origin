"""Het demonstratiebedrijf, deel handboek: werkinstructies en regelingen op het intranet.

Wat dit laat zien: pagina's van de holding voor de hele groep (huisregels, ziek melden, declareren), pagina's van één
bedrijf (de bouwplaats van de aannemer, de zagerij van de houthandel), en pagina's die iedereen gelezen moet hebben.

    bench --site <site> execute openaec_bouw.demo_handboek.maak
"""

import frappe

from openaec_bouw import demo

# (bedrijf of "groep", hoofdstuk, volgorde, titel, verplicht, samenvatting, alinea's)
PAGINAS = [
	("groep", "Personeel", 1, "Ziek melden en beter melden", 1, "Voor negen uur bellen met je leidinggevende.", ["Meld je voor negen uur telefonisch ziek bij je leidinggevende; een bericht is niet genoeg.", "Personeelszaken neemt binnen twee dagen contact op. Beter melden doe je op de dag dat je weer begint."]),
	("groep", "Personeel", 2, "Verlof aanvragen", 0, "Minstens twee weken vooraf, in het systeem.", ["Vraag verlof aan bij je leidinggevende, minstens twee weken vooraf. Voor de bouwvak geldt de planning van het bedrijf.", "Je saldo in uren staat op het intranet bij Voor jou."]),
	("groep", "Personeel", 3, "Declareren van onkosten", 0, "Bon erbij, binnen een maand.", ["Declareer met de bon erbij, binnen een maand na de uitgave. Kilometers met de eigen auto alleen na afspraak."]),
	("groep", "Veiligheid", 1, "De tien veiligheidsregels van de groep", 1, "Gelden op elke werkplek van elk bedrijf.", ["Draag je persoonlijke beschermingsmiddelen. Werk niet op hoogte zonder randbeveiliging of lijn.", "Meld elk ongeval en elk bijna-ongeval dezelfde dag. Leg het werk stil als het niet veilig kan."]),
	("groep", "Veiligheid", 2, "Wat te doen bij een ongeval", 1, "Eerst de mensen, dan melden.", ["Zorg eerst voor het slachtoffer en bel 112 als dat nodig is. Zet de plek af.", "Meld het daarna bij de uitvoerder en leg het vast als incident. Een ernstig ongeval meldt de directie bij de Arbeidsinspectie."]),
	("groep", "Algemeen", 1, "Huisregels en gedragscode", 0, "Hoe we met elkaar en met klanten omgaan.", ["We spreken elkaar aan, we komen afspraken na en we laten een werkplek netter achter dan we hem vonden."]),
	("bouw", "Werkinstructies", 1, "Start op een nieuwe bouwplaats", 1, "Wat er geregeld is voordat de eerste ploeg komt.", ["Bouwplaatsinrichting volgens de tekening: hekwerk, keet, toilet, bouwstroom en water.", "Het V&G-plan ligt in de keet en is besproken in de startwerkbespreking."]),
	("bouw", "Werkinstructies", 2, "Werken met de rolsteiger", 0, "Opbouwen volgens de handleiding, kaart erop.", ["Bouw op volgens de handleiding van de leverancier en hang de steigerkaart aan de opgang. Niet verrijden met mensen erop."]),
	("installatie", "Werkinstructies", 1, "Spanningsloos werken", 1, "Uitschakelen, vergrendelen, meten.", ["Schakel uit, vergrendel tegen wederinschakelen en meet of het spanningsloos is voordat je begint. Altijd."]),
	("hout", "Werkinstructies", 1, "Veilig werken in de zagerij", 1, "Beschermkappen, gehoorbescherming en afzuiging.", ["Zaag nooit zonder beschermkap. Gehoorbescherming is verplicht in de hal; de afzuiging staat aan voordat de machine start."]),
	("materieel", "Werkinstructies", 1, "Materieel uitgeven en innemen", 0, "Controleren, noteren, sticker scannen.", ["Controleer het materieel bij uitgifte en bij inname en noteer schade direct. Scan de sticker, dan staat het op het juiste project."]),
	("advies", "Werkinstructies", 1, "Tekeningen en berekeningen vrijgeven", 0, "Vier ogen voor het de deur uit gaat.", ["Een tweede constructeur controleert elke berekening voordat ze naar de opdrachtgever gaat. De vrijgave staat op het document."]),
]


def maak() -> dict:
	"""De pagina's van het handboek, gepubliceerd. Opnieuw draaien maakt niets dubbel."""
	frappe.only_for("System Manager")
	bedrijven = {b["sleutel"]: b["naam"] for b in demo.BEDRIJVEN if frappe.db.exists("Company", b["naam"])}
	if not bedrijven:
		frappe.throw("Het demonstratiebedrijf staat er nog niet: draai eerst openaec_bouw.demo.maak")
	gemaakt = 0
	for van, hoofdstuk, volgorde, titel, verplicht, samenvatting, alineas in PAGINAS:
		groep = van == "groep"
		bedrijf = bedrijven.get("holding" if groep else van)
		if not bedrijf or frappe.db.exists("Handboekpagina", {"bedrijf": bedrijf, "titel": titel}):
			continue
		frappe.get_doc(
			{
				"doctype": "Handboekpagina",
				"titel": titel,
				"hoofdstuk": hoofdstuk,
				"bedrijf": bedrijf,
				"voor_groep": int(groep),
				"gepubliceerd": 1,
				"volgorde": volgorde,
				"verplicht": verplicht,
				"samenvatting": samenvatting,
				"tekst": "".join(f"<p>{a}</p>" for a in alineas) + f"<p><em>{demo.MERK}.</em></p>",
			}
		).insert(ignore_permissions=True)
		gemaakt += 1
	frappe.db.commit()
	return {"paginas": gemaakt, "totaal": frappe.db.count("Handboekpagina")}
