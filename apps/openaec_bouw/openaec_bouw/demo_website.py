"""Het demonstratiebedrijf, deel website.

Wat dit laat zien: de aannemer van de groep heeft een website met een voorpagina en vier pagina's eronder, in zijn
eigen kleur, met het klantenportaal en het intranet in het menu.

Alles is verzonnen, net als de bedrijven.

    bench --site <site> execute openaec_bouw.demo_website.maak
"""

import frappe

from openaec_bouw import bedrijfsinstellingen

PAGINAS = (
	("Nieuwbouw", "Van de eerste schets tot de sleutel: woningen en kleine utiliteit.", "<p>We bouwen woningen, appartementen en kleine bedrijfspanden in de regio. Een vaste uitvoerder is van de eerste paal tot de oplevering uw aanspreekpunt, en in het klantenportaal volgt u de bouw van week tot week.</p><h3>Wat u van ons krijgt</h3><ul><li>een planning die klopt, met de mijlpalen vooraf afgesproken</li><li>foto's van de bouw in het portaal</li><li>een opleverdossier dat compleet is op de dag van oplevering</li></ul>"),
	("Verbouw en renovatie", "Uitbouwen, verduurzamen en herstellen, in bewoonde staat als het moet.", "<p>Een verbouwing vraagt meer overleg dan nieuwbouw: er wonen of werken mensen. We spreken per week af wat er gebeurt en houden het werk schoon en veilig.</p>"),
	("Onderhoud", "Planmatig onderhoud en storingen voor verenigingen van eigenaren en beheerders.", "<p>Met een onderhoudscontract weet u vooraf wat er gebeurt en wat het kost. Een storing meldt u één keer; de monteur rondt de werkbon op locatie af.</p>"),
	("Over ons", "Een familiebedrijf dat sinds drie generaties bouwt.", "<p>We werken met eigen timmerlieden en vaste onderaannemers. Dat merkt u aan de kwaliteit en aan de mensen die u op de bouw tegenkomt.</p>"),
)


def maak() -> dict:
	bedrijf = frappe.db.get_value("Company", {"company_name": ("like", "%Bouw BV")}, "name") or frappe.get_all("Company", pluck="name", order_by="name", limit=1)[0]
	if frappe.db.exists("Websitepagina", {"bedrijf": bedrijf}):
		return {"bedrijf": bedrijf, "paginas": 0}
	inst = bedrijfsinstellingen.voor(bedrijf)
	inst.update(
		{
			"website_aan": 1,
			"website_code": inst.get("website_code") or None,
			"website_kop": "Bouwen met aandacht, in de regio en voor de lange termijn",
			"website_contact": "Kadeweg 12\n8011 AB Zwolle\n038 555 01 23",
			"huisstijl_kleur": inst.get("huisstijl_kleur") or "#1d5c63",
		}
	)
	inst.save()
	frappe.get_doc(
		{"doctype": "Websitepagina", "bedrijf": bedrijf, "titel": "Welkom", "voorpagina": 1, "gepubliceerd": 1, "samenvatting": "Aannemer voor nieuwbouw, verbouw en onderhoud.", "inhoud": "<p>Of u nu een woning laat bouwen, een pand verbouwt of het onderhoud van een complex uitbesteedt: u krijgt één aanspreekpunt en u ziet in het klantenportaal hoe het werk ervoor staat.</p>"}
	).insert()
	for n, (titel, samenvatting, inhoud) in enumerate(PAGINAS):
		frappe.get_doc({"doctype": "Websitepagina", "bedrijf": bedrijf, "titel": titel, "samenvatting": samenvatting, "inhoud": inhoud, "gepubliceerd": 1, "in_menu": 1, "volgorde": 10 * (n + 1)}).insert()
	frappe.db.commit()
	return {"bedrijf": bedrijf, "paginas": len(PAGINAS) + 1, "adres": f"/w/{inst.website_code}"}
