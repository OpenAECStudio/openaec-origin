# Hoe een omgeving is ingericht

XYZ is geen los pakket. Het is een laag op ERPNext, en een omgeving bestaat uit meer dan ERPNext alleen. Dit stuk
beschrijft wat er in een omgeving staat, wat daarvan standaard is en wat een beheerder erbij zet, en hoe XYZ op elk
onderdeel aansluit. De beelden zijn van het demonstratiebedrijf (`docs/demonstratiebedrijf.md`).

## Wat er staat

| Onderdeel | Wat het doet | Staat het er altijd | Hoe XYZ erop aansluit |
|---|---|---|---|
| **ERPNext 16** | Boekhouding, verkoop, inkoop, projecten, voorraad | ja | XYZ gebruikt de doctypes van ERPNext zoals ze zijn; wat erbij komt, is een eigen doctype of een veld `xyz_…` |
| **Frappe HR** (`hrms`) | Medewerkers, verlof, declaraties, diensten | ja, XYZ vraagt het | Verlof in uren, cao's en arbeidscontracten, de weekstaat, kilometers en onkosten |
| **OpenAEC Bouw** (`openaec_bouw`, de X van XYZ) | De inrichting voor de bouw: modules, stamgegevens, eigen doctypes | ja | dit is de app in deze repo |
| **Y-Next** | Het werkscherm voor medewerkers: projecten, uren, agenda, post | waar het bedrijf het gebruikt | Y heeft geen eigen gegevens meer; het is een scherm op het model van X |
| **Z-Next** | Het scherm voor aannemers: planning, offertes, termijnstaten | waar het bedrijf het gebruikt | idem; de planning van Z bepaalt bijvoorbeeld wie "ingepland" is voor de weekstaat |
| **Raven** | Chat per team en per project | ja, elke medewerker heeft het vanzelf | Meldingen van XYZ staan in de kennisgevingen van ERPNext, niet in Raven |
| **CRM** | Leads, kansen en offertes | ERPNext heeft het ingebouwd; de losse app Frappe CRM zet een beheerder erbij | Een gespreksverslag hangt aan een lead of een kans, ook aan die van Frappe CRM |
| **Insights** | Rapporten en dashboards op de eigen gegevens | een beheerder zet het erbij | Alle doctypes van XYZ zijn gewone tabellen en dus te gebruiken; kant-en-klare dashboards levert XYZ nog niet |
| **Helpdesk, Wiki, Gameplan, Webshop** | Tickets, kennisbank, overleg, verkopen via een website | een beheerder zet ze erbij | geen eigen aansluiting |

![Het startscherm van een omgeving](beelden/startscherm.png)

Wat een beheerder erbij zet, kiest hij per omgeving. Wat er niet staat, kost niets en staat niet in de weg.

## Wat XYZ bij de installatie goed zet

ERPNext is na de eigen wizard een kaal en Engels pakket voor een productiebedrijf. XYZ zet bij de installatie en bij
elke migratie het volgende, zonder iets te overschrijven wat een beheerder al heeft aangepast:

- **Nederlandse administratie**: het rekeningschema met RGS-codes, de btw-codes (hoog, laag, nul, verlegd, binnen en
  buiten de EU), de btw-aangifte en de opgaaf ICP, de auditfile, SEPA-betaalbestanden, bankafschriften (CAMT.053) en
  UBL-facturen.
- **Een rustig menu**: wat een bouwbedrijf niet gebruikt (productie, activa, kwaliteit van ERPNext, support) staat
  niet in de navigatie. De werkruimte **Bouwbedrijf** is het begin.
- **Stamgegevens voor de bouw**: projecttypes, fasen, uursoorten, artikelgroepen, eenheden, verlofsoorten.
- **Bedrijfsinstellingen** per bedrijf: facturen, inkoop, projecten, tarieven, werktijden, documenten. Nooit als veld
  op het bedrijf zelf.

![De werkruimte Bouwbedrijf](beelden/bouwbedrijf.png)

## Modules en mogelijkheden

Niet elk bedrijf gebruikt alles. Twee schakelaars:

- Een **module** staat per omgeving aan of uit en brengt stamgegevens mee (bijvoorbeeld Voorraad en magazijn, of
  Kwaliteit en veiligheid).
- In een groep zet elk **bedrijf** voor zichzelf uit wat het niet gebruikt. De holding ziet een paar onderdelen, de
  aannemer bijna alles. Het menu volgt het bedrijf van de gebruiker.

Het scherm **Mogelijkheden** laat alles zien wat XYZ kan, wat aan staat, wat uit staat en wat nog komt.

![Mogelijkheden per bedrijf](beelden/mogelijkheden.png)

![Bedrijfsinstellingen](beelden/bedrijfsinstellingen.png)

## Personeel: Frappe HR als basis

Medewerkers, verlofaanvragen en declaraties zijn die van Frappe HR. XYZ voegt toe wat Nederland vraagt: verlof in
uren in plaats van dagen, cao's met een looptijd en werknemersgroepen, het arbeidscontract met een rooster, de
bedrijfskalender met feestdagen, en de weekstaat.

![Medewerkers](beelden/medewerkers.png)

![Verlofaanvragen](beelden/verlof.png)

## Taal

De app is in het Nederlands geschreven. Staat ERPNext voor een gebruiker op Engels, dan is de hele app Engels
(`translations/en.csv`); een test bewaakt dat er geen tekst zonder vertaling is.

## Wat hier niet staat

De omgeving zelf (inloggen, opslag van documenten, de werkplek met de tekentools, de assistent) is van het platform
waar XYZ op draait en staat in andere repo's. XYZ gebruikt daarvan twee dingen als ze er zijn: de spraakdienst en het
taalmodel, voor het inspreken van een gespreksverslag. Zonder platform werkt XYZ ook; dan typ je het verslag.
