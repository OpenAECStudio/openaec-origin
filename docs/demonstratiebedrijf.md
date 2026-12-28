# Het demonstratiebedrijf

Stand 25 november 2026. Eén verzonnen bouwgroep in één ERPNext-omgeving, zo compleet dat je er alles op kunt laten
zien: de administratie, de werkschermen, het intranet, de post en de rapportages. Bedoeld voor de demo-omgeving
`klant0` van de SuperCloud. Alle namen, nummers en bedragen zijn verzonnen.

Het fundament eronder (waarom welke dingen vooraf moeten staan) staat in `docs/openaec-bouw-fundament.md`.

## De groep

| Bedrijf | Soort | Mensen | Projecten | Werkt met | Verhaal |
|---|---|---|---|---|---|
| Noorderkade Holding BV | holding | 6 | – | ERPNext | Belast directie, financiën, personeelszaken en ICT door |
| Noorderkade Bouw BV | aannemer | 34 | 20 | Z-app | Verlies in het eerste jaar door twee werken die uitliepen; G-rekening; onderhanden werk |
| Noorderkade Installatietechniek BV | installateur | 26 | 18 | eigen app op ERPNext | Vestigingen Zwolle en Deventer; service naast projecten |
| Noorderkade Advies BV | adviesbureau | 14 | 18 | Y-app | Verlies in het laatste jaar: twee grote opdrachten vielen weg |
| Noorderkade Sonderingen BV | sondeerbedrijf | 9 | 16 | ERPNext | Verlies in het middelste jaar: de sondeerwagen stond stil |
| Noorderkade Hout BV | houthandel | 12 | 15 | ERPNext | Voorraad en grijpvoorraad; tropisch hardhout van buiten de EU |
| Noorderkade Materieel BV | materieelverhuur | 8 | 15 | ERPNext | Veel vaste activa en afschrijving |

Boven de holding komen nog de **aandeelhouders**: een paar persoonlijke holdings van de directeuren, die een
managementvergoeding factureren en dividend ontvangen.

## Wat er staat

Gemaakt door `openaec_bouw.demo.maak`, alles als **concept** (er wordt niets geboekt tot dat besloten is):

- de groep zoals ERPNext hem bedoelt: holding als groepsbedrijf, dochters met de holding als moeder, overal hetzelfde
  Nederlandse rekeningschema met RGS-codes;
- per bedrijf een bankrekening (en bij de aannemer en de installateur een G-rekening), afdelingen, medewerkers met
  functie, en bij de installateur twee vestigingen met een eigen kostenplaats;
- de bedrijven als interne klant en leverancier van elkaar; de holding belast per maand door, met een factuur aan
  beide kanten;
- een beginbalans per bedrijf;
- projecten met verkoopfacturen (termijnen of maanddeclaraties), meerwerk, en inkoopfacturen met een pdf als bijlage:
  binnenlands, btw verlegd, binnen de EU en buiten de EU;
- maandelijkse lonen en vaste kosten;
- banktransacties van alle betalingen, ook op de G-rekening;
- afboekingen van klanten die niet betalen;
- per bedrijf per kwartaal een **Btw-aangifte** (het nieuwe doctype) met journaalpost en betaling.

Samen ongeveer 5.500 documenten over drie jaar; het maken duurt tien minuten.

## Wat er nog bij komt

In deze volgorde. De eerste drie zijn fundament: ze moeten er zijn vóór er geboekt wordt.

| Nr | Wat | Toelichting |
|---|---|---|
| 1 | **Voorraad bij de houthandel** | Gebouwd: magazijnen, grijpvoorraad, voorraadartikelen met keurmerk, partijen met herkomst, beginvoorraad, inkoop met ontvangst, verkoop met aflevering, zaagwerk |
| 1a | **Magazijn bij de aannemer** | Gebouwd (`demo_magazijn.maak`): de aannemer en de houthandel houden voorraad bij, de andere bedrijven niet (Bedrijfsinstellingen). De aannemer heeft een werf, artikelen met producten en een code, en op zijn vier grootste lopende werken een container uit een standaardvoorraad, met dertig werkdagen verbruik op het project. Nog niet: aanvragen, bestellingen en tellingen |
| 2 | **Vaste activa** | Gebouwd: register per bedrijf met afschrijving. Nog niet: keuringen met vervaldatum |
| 3 | **Onderhanden werk** | Gebouwd: stand per kwartaal met journaalpost. Nog niet: aansluiting op de termijnstaat van de Z-app |
| 3a | **Vaste gezichten en portretten** | Gebouwd: per bedrijf een handvol mensen met naam, functie en karakter, en per medewerker een opdracht voor een beeldgenerator (`demo.portretten`). Nog niet: de foto's zelf en de accounts om in te loggen |
| 4 | **Rollen per soort gebruiker** | Directeur, financieel medewerker, projectleider, uitvoerder, monteur, magazijn: elk met eigen rechten en een eigen startscherm, en een gebruiker hoort bij één bedrijf tenzij hij voor de groep werkt |
| 5 | **Huisstijl** | Een logo en kleuren per bedrijf en voor de groep, in de SuperCloud, op elk document: offerte, factuur, brief, en in de e-mailondertekening van elke medewerker |
| 6 | **Intranet** | Per bedrijf en voor de groep, met verzonnen nieuws, persberichten en mededelingen; toegang volgt het bedrijf van de medewerker |
| 7 | **Aandeelhouders** | Persoonlijke holdings met managementvergoeding en dividend |
| 8 | **Post** | Honderden verzonnen e-mails tussen medewerkers, klanten en leveranciers, gekoppeld aan projecten en facturen en in categorieën; met fouten en misverstanden erin |
| 9 | **Het circus** | Een klant die niet betaalt met aanmaningen en zijn reactie, een geschil dat bij de rechter komt, een factuur die dubbel is gestuurd, een creditnota, een leverancier die te laat levert |
| 10 | **Rapporteren aan de groep** | Elke dochter levert per kwartaal haar cijfers aan bij de holding; de directeur stuurt ze, de financieel directeur van de holding stelt er een vraag over |
| 11 | **Jaarrekeningen** | Per bedrijf en geconsolideerd, per jaar, met de jaarafsluiting |
| 12 | **Grafieken en inzichten** | Per bedrijf en voor de groep: omzet, resultaat, wat openstaat, liquiditeit, onderhanden werk |
| 13 | **Projecten in Docs** | Elk project een map met contract, tekeningen, facturen en notulen |
| 14 | **Uren** | Urenstaten per medewerker per project, als bron voor facturen en projectbewaking |
| 15 | **De apps per bedrijf** | Y bij het adviesbureau, Z bij de aannemer, een eigen app bij de installateur; alle drie op dezelfde ERPNext |
| 16a | **Intranet per bedrijf** | Elk bedrijf een eigen kleur en eigen nieuws, en berichten van de holding voor de hele groep: `bench --site <site> execute openaec_bouw.demo_intranet.maak` (0.10.0) |
| 16 | **Website, domein en e-mail per bedrijf** | Elk bedrijf een eigen website in de SuperCloud, met de bron op de Git-server van de omgeving, een eigen domeinnaam en e-mailadressen voor de medewerkers. Zolang er geen echte domeinen geregistreerd zijn: een subdomein van de demo-omgeving per bedrijf, en e-mailadressen op dat domein. Ontwerp met het portaal en het intranet als subpagina's: `docs/website-portaal-intranet.md` |

## Boeken

Zolang alles concept is, zijn het grootboek, de balans en de rapporten van ERPNext leeg. Het boeken is een eigen stap,
na het fundament: in volgorde van datum, met na elk jaar een afsluiting, en daarna het afletteren van de
banktransacties tegen de facturen. Pas dan zijn de jaarrekeningen, de grafieken en de rapportage aan de groep te maken.

## Draaien

    bench --site <site> execute openaec_bouw.demo.maak
    bench --site <site> execute openaec_bouw.demo.stand
    bench --site <site> execute openaec_bouw.demo_magazijn.maak
    bench --site <site> execute openaec_bouw.demo_mogelijkheden.maak
    bench --site <site> execute openaec_bouw.demo_veiligheid.maak
    bench --site <site> execute openaec_bouw.demo_keuringen.maak
    bench --site <site> execute openaec_bouw.demo_handboek.maak
    bench --site <site> execute openaec_bouw.demo_bewaking.maak
    bench --site <site> execute openaec_bouw.demo_uren.maak
    bench --site <site> execute openaec_bouw.demo_bestellen.maak
    bench --site <site> execute openaec_bouw.demo_materieel.maak
    bench --site <site> execute openaec_bouw.demo_service.maak
    bench --site <site> execute openaec_bouw.demo_kopers.maak
    bench --site <site> execute openaec_bouw.demo_contracten.maak
    bench --site <site> execute openaec_bouw.demo_dagelijks.maak
    bench --site <site> execute openaec_bouw.demo_oplevering.maak
    bench --site <site> execute openaec_bouw.demo_goedkeuring.maak

`demo_dagelijks` vult wat in standaard ERPNext en Frappe HR anders leeg blijft: verlof (een feestdagenlijst per
bedrijf voor wie geen cao heeft, kalenders, saldo, opbouw en aanvragen), offerteaanvragen met offertes van leveranciers, meldingen van klanten, vacatures met sollicitanten (met competenties bij de functies, gesprekken met interviewers uit het bedrijf, hun beoordeling, assessments en vervolgacties; een tweede keer vult aan zonder iets dubbel te maken), het
wagenpark, opleidingen, flexplekken en de aanlevering voor het loonpakket. Draai het na `demo_uren` en de demo van
het functiehuis, want verlof en loon rekenen met de contracten en de weekstaten. Wie dan nog geen arbeidscontract
heeft, krijgt er een (`demo_contracten`, ook los te draaien): met de cao van zijn bedrijf, een contractsoort die bij
zijn functie en jaren in dienst past, en schaal en trede uit het functiehuis.

`demo_oplevering` hoort na `demo_kopers`: het zet bij de aannemer de grenzen voor het goedkeuren van inkoop met een
budgethouder en drie projectleiders met een account (adressen op `noorderkade.example`) en een twintigtal
conceptfacturen in elke stand van de goedkeuring; in Woonwijk Noorderveld elf opnames (drie woningen opgeleverd met
een getekend proces-verbaal, één met de oplevering gepland, twee in de voorschouw); zes garantietermijnen; en negen
meldingen van bewoners, nieuw, doorgezet en opgelost. De wijk krijgt een begindatum die bij de opleveringen past.
De sleutel van een meldlink wordt niet bewaard: maak op het bouwnummer een nieuwe link om de pagina zonder inloggen
te laten zien.

`demo_goedkeuring` hoort na `demo_oplevering`: het zet bij de aannemer drie goedkeuringsstromen (inkoopfacturen langs
de projectleider, vanaf € 25.000 de budgethouder en vanaf € 100.000 de directie, met vier ogen; offertes vanaf
€ 50.000 langs het hoofd verkoop; declaraties langs de leidinggevende), een vervanging (de directie tekent deze week
voor de budgethouder) en een twaalftal conceptfacturen in elk stadium, met hun spoor. De conceptfacturen die onder de
grenzen van `demo_oplevering` al gevraagd of beoordeeld waren, beginnen onder de stroom opnieuw; de inkooporder
heeft geen stroom en houdt de grenzen.

De eerste maakt wat er nog niet is; de tweede geeft per bedrijf en per jaar de omzet, de inkoop, de lonen en het
resultaat uit de concepten. Een startgetal (`zaad`) bepaalt de gegevens; hetzelfde getal geeft hetzelfde bedrijf.


De vierde zet per bedrijf uit wat het niet gebruikt (de holding geen projecten, het adviesbureau geen bouwplaats): in
het scherm Mogelijkheden kies je het bedrijf, en het menu Bouwbedrijf volgt het bedrijf van de gebruiker.

De derde zet de module Voorraad en magazijn aan en maakt het magazijn van de aannemer, ook als concept. Voorraad die als
concept staat, ligt er nog niet: het werkscherm en de scanner tonen dan lege magazijnen. Met
`--kwargs "{'boek': 1}"` worden alleen deze voorraadmutaties geboekt, in volgorde van datum.