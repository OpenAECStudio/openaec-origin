app_name = "openaec_bouw"
app_title = "OpenAEC Origin"
app_publisher = "OpenAEC Studio BV"
app_description = "OpenAEC-inrichting van ERPNext voor de bouw: modules met stamgegevens die aan en uit kunnen"
app_email = "openaecstudio@gmail.com"
app_license = "mit"

# Frappe HR hoort er altijd bij: personeel, verlof en feestdagen bouwen erop (besluit 27 november 2026).
required_apps = ["frappe", "erpnext", "hrms"]

# De tegel op het startscherm: opent de werkruimte met de zijbalk van de module. Op het scherm heet die Origin; het
# record heet Bouwbedrijf (de route en de koppelingen hangen daaraan), de vertaling zet de naam om (`translations/`).
add_to_apps_screen = [
	{
		"name": app_name,
		"logo": "/assets/openaec_bouw/images/bouwbedrijf.svg",
		"title": "Origin",
		"route": "/desk/bouwbedrijf",
		"has_permission": "openaec_bouw.start.mag_zien",
		"sequence_id": 0,
	}
]

# Installeren zet de standaardmodules; elke migratie (uitrol) vult aan met wat een nieuwe versie van een module brengt.
# Eerst de velden van de boekhouding (RGS-code, btw-code) en de bedrijfsinstellingen, dan het profiel, dan de btw-codes op wat het profiel zette.
# Eerst de velden van Z van het bedrijf af (`neem_z_over`): een site met Z heeft op Company geen ruimte meer voor een
# kolom erbij ("Row size too large"), en de stappen daarna zetten er velden op.
# Daarna Frappe HR afmaken als de installatie daarop gestrand was (`maak_hr_af`): het profiel zet records die de velden
# van Frappe HR nodig hebben. Bij een migratie loopt `neem_z_over` al eerder, als patch, vóór de fixtures.
after_install = ["openaec_bouw.patches.y_naar_het_model.execute", "openaec_bouw.bedrijfsinstellingen.neem_z_over", "openaec_bouw.personeel.maak_hr_af", "openaec_bouw.laag.na_migratie", "openaec_bouw.z_naar_model.na_migratie", "openaec_bouw.boekhouding.na_migratie", "openaec_bouw.onderaanneming.na_migratie", "openaec_bouw.bedrijfsinstellingen.na_migratie", "openaec_bouw.profiel.na_installatie", "openaec_bouw.boekhouding.na_profiel", "openaec_bouw.personeel.na_migratie", "openaec_bouw.functiehuis.na_migratie", "openaec_bouw.werving.na_migratie", "openaec_bouw.kam.na_migratie", "openaec_bouw.kam_systeem.na_migratie", "openaec_bouw.iso9001.na_migratie", "openaec_bouw.afdelingen.na_migratie", "openaec_bouw.juridisch.na_migratie", "openaec_bouw.inhoudingen.na_migratie", "openaec_bouw.goedkeuring.na_migratie", "openaec_bouw.nazorg.na_migratie", "openaec_bouw.btw_verlegd.na_migratie", "openaec_bouw.uren.na_migratie", "openaec_bouw.handel.na_migratie", "openaec_bouw.voorboeken.na_migratie", "openaec_bouw.incasso.na_migratie", "openaec_bouw.peppol.na_migratie", "openaec_bouw.kopers.na_migratie", "openaec_bouw.woning.na_migratie", "openaec_bouw.portaal.na_migratie", "openaec_bouw.vastgoed.na_migratie", "openaec_bouw.keuringen.na_migratie", "openaec_bouw.voorraad.na_migratie", "openaec_bouw.intranet.na_migratie", "openaec_bouw.scherm_y.na_migratie"]
after_migrate = ["openaec_bouw.bedrijfsinstellingen.neem_z_over", "openaec_bouw.personeel.maak_hr_af", "openaec_bouw.laag.na_migratie", "openaec_bouw.z_naar_model.na_migratie", "openaec_bouw.boekhouding.na_migratie", "openaec_bouw.onderaanneming.na_migratie", "openaec_bouw.bedrijfsinstellingen.na_migratie", "openaec_bouw.profiel.na_migratie", "openaec_bouw.boekhouding.na_profiel", "openaec_bouw.personeel.na_migratie", "openaec_bouw.functiehuis.na_migratie", "openaec_bouw.werving.na_migratie", "openaec_bouw.kam.na_migratie", "openaec_bouw.kam_systeem.na_migratie", "openaec_bouw.iso9001.na_migratie", "openaec_bouw.afdelingen.na_migratie", "openaec_bouw.juridisch.na_migratie", "openaec_bouw.inhoudingen.na_migratie", "openaec_bouw.goedkeuring.na_migratie", "openaec_bouw.nazorg.na_migratie", "openaec_bouw.btw_verlegd.na_migratie", "openaec_bouw.uren.na_migratie", "openaec_bouw.handel.na_migratie", "openaec_bouw.voorboeken.na_migratie", "openaec_bouw.incasso.na_migratie", "openaec_bouw.peppol.na_migratie", "openaec_bouw.kopers.na_migratie", "openaec_bouw.woning.na_migratie", "openaec_bouw.portaal.na_migratie", "openaec_bouw.vastgoed.na_migratie", "openaec_bouw.keuringen.na_migratie", "openaec_bouw.voorraad.na_migratie", "openaec_bouw.intranet.na_migratie", "openaec_bouw.scherm_y.na_migratie"]

# Op het bedrijf: de auditfile downloaden en het Nederlandse rekeningschema zetten.
doctype_js = {
	"Company": "public/js/company.js",
	"Sales Invoice": "public/js/sales_invoice.js",
	"Project": "public/js/project.js",
	"Portaaltoegang": "public/js/portaaltoegang.js",
	"Location": "public/js/location.js",
	"Warehouse": "public/js/warehouse.js",
	"Supplier": "public/js/supplier.js",
	"Customer": "public/js/customer.js",
	"Quality Goal": "public/js/quality_goal.js",
	"Purchase Invoice": "public/js/purchase_invoice.js",
	"Issue": "public/js/issue.js",
	"Job Applicant": "public/js/job_applicant.js",
}
# Op de lijsten: een bankafschrift (CAMT.053) inlezen, een UBL-factuur inlezen en een SEPA-betaalbestand maken.
doctype_list_js = {
	"Bank Transaction": "public/js/bank_transaction_list.js",
	"Purchase Invoice": "public/js/purchase_invoice_list.js",
}

# Een nieuwe gebruiker krijgt het rustige menu (module `rust`), als dat aan staat.
# Het menu en het overzicht Bouwbedrijf volgen wat het bedrijf van de gebruiker aan heeft (mogelijkheden per bedrijf).
extend_bootinfo = ["openaec_bouw.mogelijkheden.boot", "openaec_bouw.spraak.boot", "openaec_bouw.goedkeuring.boot"]
# Op elk formulier: de verslagen die erbij horen, en een gespreksverslag inspreken.
# Op elk document met een goedkeuring (inkooporder, inkoopfactuur, aanvraag, offerte, declaratie): akkoord vragen en
# geven, de stappen en het spoor (één script voor alle soorten).
app_include_js = ["/assets/openaec_bouw/js/gespreksverslag.js", "/assets/openaec_bouw/js/werkruimte.js", "/assets/openaec_bouw/js/inkoopakkoord.js"]
override_whitelisted_methods = {"frappe.desk.desktop.get_desktop_page": "openaec_bouw.mogelijkheden.werkruimte"}
# Het deel van een factuur dat naar de G-rekening gaat, wordt bij het opslaan gevuld en bewaakt; een factuur van een
# onderaannemer met een gat in zijn dossier krijgt een waarschuwing.
# De inhouding op een verkoopfactuur wordt voorgesteld uit het percentage van het project; vrijgeven kan ook na het boeken.
doc_events = {
	"User": {"before_insert": "openaec_bouw.profiel.nieuwe_gebruiker"},
	"Company": {"after_insert": "openaec_bouw.bedrijfsinstellingen.nieuw_bedrijf"},
	"Employee Grade": {"validate": "openaec_bouw.functiehuis.reken_schaal"},
	# Werving: de match met het functieprofiel en de volgende actie op de sollicitant; elke open vervolgactie uit een
	# gesprek is een ToDo bij wie haar oppakt, en sluiten van die ToDo zet de actie op Gedaan.
	"Job Applicant": {"validate": "openaec_bouw.werving.sollicitant"},
	"Interview": {"on_update": "openaec_bouw.werving.gesprek_bijgewerkt", "on_update_after_submit": "openaec_bouw.werving.gesprek_bijgewerkt", "on_cancel": "openaec_bouw.werving.gesprek_weg", "on_trash": "openaec_bouw.werving.gesprek_weg"},
	"Interview Feedback": {"on_submit": "openaec_bouw.werving.beoordeling", "on_cancel": "openaec_bouw.werving.beoordeling"},
	"ToDo": {"on_update": "openaec_bouw.werving.todo_bijgewerkt"},
	"Quality Review": {"validate": "openaec_bouw.kam.vul_beoordeling"},
	"Quality Feedback": {"validate": "openaec_bouw.kam_systeem.vul_feedback"},
	"Quality Action": {"on_update": "openaec_bouw.kam.verbeteractie_bijgewerkt"},
	"Leave Application": {
		"validate": "openaec_bouw.personeel.aanvraag_controleren",
		"on_submit": "openaec_bouw.personeel.aanvraag_goedgekeurd",
		"on_cancel": "openaec_bouw.personeel.aanvraag_geannuleerd",
	},
	"Purchase Invoice": {"validate": ["openaec_bouw.sepa.vul_g_bedrag", "openaec_bouw.onderaanneming.inkoopfactuur", "openaec_bouw.btw_verlegd.factuur", "openaec_bouw.inhoudingen.inkoopfactuur"], "before_update_after_submit": ["openaec_bouw.inhoudingen.vrijgave"]},
	# Goedkeuringsstromen: een document van een soort uit `goedkeuring.SOORTEN` kan niet ingediend worden voordat elke
	# stap akkoord is; zonder stroom gelden voor inkooporder en inkoopfactuur de grenzen uit de Bedrijfsinstellingen.
	# Met `*`, na de regels van het doctype zelf: een soort erbij is één regel in die lijst, niet ook een hier.
	"*": {"validate": ["openaec_bouw.goedkeuring.beoordeel"], "before_submit": ["openaec_bouw.goedkeuring.voor_indienen"], "on_trash": ["openaec_bouw.goedkeuring.weg"]},
	# Een melding bij een woning (nazorg) krijgt het project, de koper en de termijn waar zij onder valt.
	"Issue": {"validate": ["openaec_bouw.nazorg.issue"]},
	"Sales Invoice": {"validate": ["openaec_bouw.sepa.controleer_g_verkoop", "openaec_bouw.scherm_y.referentie_van_het_project", "openaec_bouw.btw_verlegd.factuur", "openaec_bouw.inhoudingen.verkoopfactuur"], "before_update_after_submit": ["openaec_bouw.inhoudingen.vrijgave"], "before_submit": ["openaec_bouw.btw_verlegd.voor_boeken"], "on_submit": ["openaec_bouw.concern.verkoopfactuur_geboekt", "openaec_bouw.peppol.verkoopfactuur_geboekt"], "on_trash": ["openaec_bouw.uren.factuur_weg", "openaec_bouw.kopers.factuur_weg"], "on_cancel": ["openaec_bouw.uren.factuur_weg", "openaec_bouw.kopers.factuur_weg"]},
	"Sales Order": {"before_validate": "openaec_bouw.handel.order"},
	"Bedrijfsinstellingen": {"validate": "openaec_bouw.website.instellingen"},
	"Customer": {"validate": ["openaec_bouw.incasso.klant", "openaec_bouw.peppol.klant"]},
	"Location": {"on_update": "openaec_bouw.service.plek_gewijzigd"},
	"Task": {"on_update": ["openaec_bouw.vergunningen.taak_bijgewerkt", "openaec_bouw.vergaderingen.taak_bijgewerkt", "openaec_bouw.borging.taak_bijgewerkt", "openaec_bouw.veiligheid.taak_bijgewerkt"]},
}

# Het berichtenarchief van het scherm van Y: alleen afzender en ontvanger (zie chatberichten.py).
# De weekstaat: de eigen weken en die van wie aan je rapporteert; personeelszaken en projectleiding zien alles.
permission_query_conditions = {"Chatbericht": "openaec_bouw.chatberichten.query", "Weekstaat": "openaec_bouw.uren.query"}
has_permission = {"Chatbericht": "openaec_bouw.chatberichten.has_permission", "Weekstaat": "openaec_bouw.uren.has_permission"}

# Bij een project: de vergunningen en de vergaderverslagen onder de verbindingen.
override_doctype_dashboards = {"Project": ["openaec_bouw.vergunningen.project_dashboard", "openaec_bouw.vergaderingen.project_dashboard", "openaec_bouw.borging.project_dashboard", "openaec_bouw.veiligheid.project_dashboard", "openaec_bouw.projectbewaking.project_dashboard", "openaec_bouw.inhoudingen.project_dashboard"]}

# Verlof in uren: de verlofaanvraag slaat voor die soorten de controles in dagen over.
override_doctype_class = {"Leave Application": "openaec_bouw.verlofaanvraag.Verlofaanvraag"}

# Opbouw aan het eind van de maand, verval, contracten en cao-periodes bijwerken, kalenders een jaar vooruit; de
# meldingen over de termijnen van vergunningen; een bankgarantie die afloopt; een goedkeuring die te lang wacht.
scheduler_events = {"daily": ["openaec_bouw.personeel.dagelijks", "openaec_bouw.vergunningen.dagelijks", "openaec_bouw.borging.dagelijks", "openaec_bouw.veiligheid.dagelijks", "openaec_bouw.kam.dagelijks", "openaec_bouw.keuringen.dagelijks", "openaec_bouw.onderaanneming.dagelijks", "openaec_bouw.uren.dagelijks", "openaec_bouw.materieel.dagelijks", "openaec_bouw.service.dagelijks", "openaec_bouw.meetpunten.dagelijks", "openaec_bouw.juridisch.dagelijks", "openaec_bouw.inhoudingen.dagelijks", "openaec_bouw.goedkeuring.dagelijks"]}

# Kwaliteitsborging: /borging/<sleutel> is het plan voor de kwaliteitsborger (lezen en beoordelen, de sleutel verloopt);
# /herstel/<sleutel> is één afwijking voor de onderaannemer, die het herstel meldt (eenmalig).
# Klantenportaal: /portaal (mijn projecten), /portaal/p/<project> na inloggen, /portaal/l/<sleutel> met een verborgen link.
# Intranet: /intranet (het bedrijf van de medewerker) en /intranet/b/<naam> voor één bericht.
# De website van een bedrijf (/w/<naam>) heeft een eigen sjabloon, buiten het paginasjabloon van Frappe om.
page_renderer = ["openaec_bouw.website.Renderer"]
website_route_rules = [
	{"from_route": "/portaal/p/<project>", "to_route": "portaal/project"},
	{"from_route": "/portaal/l/<sleutel>", "to_route": "portaal/project"},
	# De woning van een koper: kiezen, inrichten en wat hij nog moet regelen; en de link die hij een leverancier geeft.
	{"from_route": "/portaal/w/<bouwnummer>", "to_route": "portaal/woning"},
	{"from_route": "/woning/d/<sleutel>", "to_route": "woning/deling"},
	{"from_route": "/intranet/b/<naam>", "to_route": "intranet/bericht"},
	{"from_route": "/intranet/h/<naam>", "to_route": "intranet/handboek"},
	{"from_route": "/borging/<sleutel>", "to_route": "borging/plan"},
	{"from_route": "/herstel/<sleutel>", "to_route": "herstel/afwijking"},
	# De bewoner meldt na de oplevering een gebrek, zonder account: de sleutel hoort bij één woning.
	{"from_route": "/nazorg/<sleutel>", "to_route": "nazorg/melden"},
	# Het adres op een QR-sticker: magazijn, installatie, ruimte of artikel.
	{"from_route": "/c/<soort>/<path:naam>", "to_route": "c"},
	# Een stuk materieel op de telefoon: wie heeft het, meenemen en terugbrengen.
	{"from_route": "/materieel/<path:naam>", "to_route": "materieel"},
	# De werkbon op de telefoon van de monteur.
	{"from_route": "/werkbon/<naam>", "to_route": "werkbon"},
]
