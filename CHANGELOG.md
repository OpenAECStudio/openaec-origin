# Wat er veranderde

De app `openaec_bouw` begon op 20 november 2026. Dit is het overzicht per week; elke versie staat uitgebreid in
[`apps/openaec_bouw/CHANGELOG.md`](apps/openaec_bouw/CHANGELOG.md). Een versie hier is nog geen versie bij een klant:
dat gebeurt pas als de omgeving naar de nieuwe tag wijst.

## Week 53 (28 december tot en met 1 januari)

| Versie | Wat |
|---|---|
| 0.15.6 | **Schoon wisselen van rekeningschema**: een bedrijf dat al btw-sjablonen had, hield na het zetten van het Nederlandse schema twee btw-regels per sjabloon over; nu is dat er één, op een bestaande rekening. De btw-sjablonen voor artikelen die naar verdwenen rekeningen wezen gaan mee weg, en Onkostendeclaraties staat als 4060 onder Personeelskosten |
| 0.15.5 | **Werving en sollicitatiegesprekken**: per sollicitant een match met het functieprofiel (per competentie van de functie de scores uit de beoordelingen van gesprekken en uit assessments, en wat nog niet beoordeeld is), het assessment als eigen document met soort, aanbieder, uitslag, advies en rapport, vervolgacties per gesprek die als taak bij de juiste persoon staan, en het overzicht Werving per vacature, de beste match bovenaan |
| 0.15.4 | **Een contract voor elke demomedewerker**: in de demo had driekwart van de medewerkers geen arbeidscontract, dus geen rooster en geen verlof. Nu krijgt iedereen er een, met de cao van zijn bedrijf (vier verschillende, en geen cao bij de holding, het materieelbedrijf en de directie), bepaalde tijd voor wie korter dan twee jaar in dienst is, een oproep-, min-max- en inhuurcontract, deeltijd, en schaal en trede uit het functiehuis; daarna een startsaldo en de opbouw van dit jaar |

## Week 52 (21 tot en met 25 december)

| Versie | Wat |
|---|---|
| 0.15.3 | **Verlof doorgelicht en Verlofbewaking**: gemiste maanden opbouw worden ingehaald, zonder cao bouwt een contract het wettelijke minimum op, de opbouw stopt bij uit dienst, de aanvraag telt de opbouw die nog komt en andere open aanvragen mee; het rapport Verlofbewaking laat personeelszaken per bedrijf twaalf signalen zien. Het blok om goed te keuren staat bovenaan het formulier, ook op een telefoon |
| 0.15.2 | **Goedkeuringsstromen**: per bedrijf en per soort document (inkooporder, inkoopfactuur, materiaalaanvraag, offerte, declaratie) instellen wie er achter elkaar tekent, elk vanaf een eigen bedrag; niet indienen voor elke stap akkoord is, vier ogen, een vervanger bij afwezigheid, een herinnering en een spoor van elk besluit dat niet te wijzigen is. Zonder stroom blijven de grenzen van 0.15.1 gelden. Verder: het overzicht Nazorgmeldingen voor wie de woningen mag zien (zonder rechten op de Issues), en in de demo een feestdagenlijst voor elk bedrijf |
| 0.15.1 | **Ronde 1, goedkeuren en opleveren**: inkooporders en inkoopfacturen boven een grens niet indienen zonder akkoord van de projectleider of de budgethouder (grenzen per bedrijf, in Nog te doen); de oplevering per woning of project in stappen met punten, meterstanden, sleutels en handtekeningen, het proces-verbaal als pdf en de start van de onderhoudstermijn; garantie en nazorg met termijnen per woning, melden in het portaal of zonder account via een link of QR-code, en doorzetten naar de onderaannemer |
| 0.15.0 | **Ronde 1, contractgeld en vragen**: inhoudingen per project en per factuur met een voorstel en vrijgave (een register, er wordt niets geboekt), bankgaranties met een melding voor ze aflopen, vragen aan de ontwerpende partij per project doorgenummerd met te laat en doorlooptijd, en de liquiditeitsprognose per week als rapport |
| 0.14.34 | **De routekaart uit het marktonderzoek**: de functies van ruim zestig bouwpakketten naast Origin gelegd; de 108 onderdelen die nog ontbreken staan als "komt" in de boom van mogelijkheden, in vijf nieuwe takken (calculatie, bouwplaats, koppelingen, duurzaamheid, prefab) en de bestaande |
| 0.14.33 | **De naam is OpenAEC Origin**: XYZ was de werknaam; de schermteksten en de naam in de lijst van apps zijn omgezet, velden (`xyz_`) en de module blijven zoals ze zijn |
| 0.14.32 | **De stand per land**: Nederland is compleet, elk ander land heeft de basis; het scherm Mogelijkheden zegt per land van je bedrijven waar het staat en wat er nog niet is |

## Week 51 (14 tot en met 18 december)

| Versie | Wat |
|---|---|
| 0.14.31 | **ISO 9001 en het kwaliteitshandboek**: processen, contextanalyse met belanghebbenden, risico's en kansen, de dekking per paragraaf en het handboek als PDF; **juridische zaken** met zittingen in de agenda; **afdelingen met een hoofd en een dashboard** per afdeling (omzet, leads, pijplijn, debiteuren, verloop …); verlegde btw geboekt op 1540/1580; ERPNext-teksten met vaste termen en je; demo met vijf jaar personeelsgeschiedenis, een verkooptrechter en lopende rechtszaken |
| 0.14.30 | **ERPNext in goed Nederlands** (ruim 3.700 ontbrekende teksten vertaald, 371 doctypenamen rechtgezet) en **btw verlegd volgens de Nederlandse regels**: het vinkje op klant, leverancier en factuur werkt, de vermelding met het btw-nummer van de afnemer, verlegde inkoop tegen 9%, goederen en diensten in de opgaaf ICP |
| 0.14.29 | **KAM, de rest van het managementsysteem**: CO2-footprint, V&G-plan, TRA en LMRA, auditplanning, directiebeoordeling, leveranciersbeoordeling, klanttevredenheid en klachten, de registers van eisen, milieuaspecten en gevaarlijke stoffen, het noodplan |
| 0.14.28 | **KAM: kwaliteit, arbo en milieu**: toolboxen, de RI&E met plan van aanpak, afvalafvoer, doelstellingen die zichzelf meten, afwijkingen en verbeteracties, en een KAM-overzicht per bedrijf |
| 0.14.27 | **Repository van het woningtype op de Git-server**: organisatie, repository, moedermodel en lagen van de opties worden aangemaakt waar ze ontbreken |
| 0.14.26 | **Soort bedrijf**: aannemer, installateur, adviesbureau, handel en meer zet in één keer de passende onderdelen aan en uit |
| 0.14.25 | **Documenten in het klantenportaal**: de map Voor de klant uit Storage en het consumentendossier, alleen voor wie ingelogd is |
| 0.14.24 | **Functiehuis**: functieprofielen per sector en cao, salarisschalen met treden, het loon in het contract uit schaal en trede, een loonafspraak met één knop door alle schalen |
| 0.14.23 | **Meerwerk factureren**: goedgekeurd meerwerk van een koper met één knop op een conceptfactuur; **de woning in 3D** voor de koper en de leverancier; de tekeningen van de demo in het projectdossier van Storage |
| 0.14.22 | **De koper kiest zelf en richt in**: opties kiezen in het portaal, de woning inrichten, een lijst met wat hij nog moet regelen, delen met een leverancier; een contract per koper en het model per bouwnummer als .ifcx op de Git-server |
| 0.14.21 | **De plek van een werk** en de lopende werken op de kaart; het demonstratiebedrijf uitgebreid met projecten, plekken, planningen en tekeningen |
| 0.14.20 | **Website per bedrijf** met pagina's in de huisstijl; een **eigen variant** van het sjabloon die na een push wordt gepubliceerd |
| 0.14.19 | **Meetpunten** (waarden van sensoren, grenzen bewaken); **loonkoppeling** (aanlevering en loonjournaalpost); **boekhoudpakket** (export met RGS); **Peppol** tot aan het toegangspunt |
| 0.14.18 | **Eén lijst nog te doen** uit alle onderdelen; **de assistent boekt voor** (pdf-factuur lezen, project, rekening en btw-code voorstellen); **incasso** (SEPA, met machtiging, storno); **concern** (tegenfactuur, onderlinge posities, consolidatie) |
| 0.14.17 | **Kopersbegeleiding**: woningtypen met een moedermodel en een optielijst, bouwnummers, eigen wensen aanwijzen in het model, akkoord van de koper in het portaal; **wijzigingen met goedkeuring** door meerdere partijen, ook voor het model van een leverancier |
| 0.14.16 | **Service en onderhoud**: onderhoudscontracten met terugkerend onderhoud, storingen, de werkbon op de telefoon van de monteur; **Installatietechniek**: installaties bij een klant, met het product van de groothandel |

## Week 50 (7 tot en met 10 december)

| Versie | Wat |
|---|---|
| 0.14.15 | **Lokalisaties**: wat Nederlands is, staat als zodanig in de boom en geldt alleen voor een bedrijf in Nederland; de laatste Nederlandse resten in het Engels; een Engelse README |
| 0.14.14 | **Materieel** per stuk met QR-sticker, keuring en uitgifte, doorbelasten en verhuur; **Handel**: afhalen en bezorgen, de balie, zaagwerk op maat |
| 0.14.13 | **Verslagen bij elk document** (lead, kans, klant, project) en een **gespreksverslag inspreken** dat het taalmodel uitwerkt |
| 0.14.12 | **Magazijn**: aanvragen, besteladvies, bestellijst, levering aannemen, telronde, verplaatsen, werken zonder bereik, verbruik tegen budget, prijslijst van een leverancier |
| 0.14.11 | **Uren en weekstaat**: indienen en goedkeuren, doorbelasten, kilometers en onkosten op de week, automatisch klaarzetten per bedrijf of medewerker |
| 0.14.10 | **Projectbewaking** (budget, werkelijk, prognose einde werk) en **onderaanneming** (Wet ketenaansprakelijkheid, mandagenregister) |
| 0.14.9 | **Handboek** op het intranet, met lezen verplicht |
| 0.14.8 | **Keuringen en inspecties** op installaties, met vervaldatum |
| 0.14.7 | **Kwaliteit en veiligheid**: werkplekinspecties, incidenten, certificaten van mensen |
| 0.14.6 | **Engels**: de app volgt de taal van ERPNext |
| 0.14.5 | **Codes en etiketten**: QR-stickers voor magazijnen, installaties, ruimten en artikelen |
| 0.14.4 | **Mogelijkheden per bedrijf** in een groep; het menu volgt het bedrijf |
| 0.14.1 tot 0.14.3 | Koppelingen op het model; installeren en migreren op een omgeving met Y en Z |

## Week 49 (30 november tot en met 6 december)

| Versie | Wat |
|---|---|
| 0.14.0 | **De laag van XYZ**: Y en Z op één model, eigen velden met het voorvoegsel `xyz_` |
| 0.13.0, 0.13.1 | **Kwaliteitsborging** (Wkb): borgingsplan, risico's, momenten, afwijkingen; borging in het veld |
| 0.12.0 | **Y op het model**; vergaderverslagen met deelnemers en actiepunten |
| 0.11.0 | **Vergunningen** met termijnen en voorwaarden |
| 0.10.0 | **Intranet** per bedrijf en huisstijl |
| 0.9.0 | **Voorraad en magazijn**, stap 1: producten met een streepjescode, de scanner op de telefoon; de boom van mogelijkheden |
| 0.8.1 | **Vastgoed en beheer**, stap 2: kaart en 3D |

## Week 48 (23 tot en met 29 november)

| Versie | Wat |
|---|---|
| 0.8.0 | **Vastgoed en beheer**, stap 1: locaties, gebouwen, ruimten en installaties |
| 0.7.0 | **Klantenportaal**, stap 1 |
| 0.6.0 | **Personeel**: verlof in uren, cao's met een looptijd, Bedrijfsinstellingen |
| 0.5.0 | Fundament voor een **groep** van bedrijven, en het demonstratiebedrijf |
| 0.3.0, 0.4.0 | **Nederlandse administratie**: rekeningschema met RGS, btw en ICP, auditfile, SEPA, bankafschriften, UBL |
| 0.2.0 tot 0.2.3 | Startscherm Bouwbedrijf, rustig menu, btw-aangifte, begin van loon |

## Week 47 (20 tot en met 22 november)

| Versie | Wat |
|---|---|
| 0.1.0 | De app: de inrichting van ERPNext voor de bouw, in modules die aan en uit kunnen |
