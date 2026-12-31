# Versies van OpenAEC Bouw

Elke stap van de inrichting is een versie van deze app. Een versie komt eerst op de modelomgeving
(`model.cloud.open-aec.eu`), daarna met de gewone uitrol bij elke omgeving die de app heeft. De routekaart staat in
`docs/routekaart.md`.

## 0.15.6 (31 december 2026): schoon wisselen van rekeningschema

Een bedrijf dat al btw-sjablonen had en daarna het Nederlandse rekeningschema kreeg (`zet_rekeningschema`), hield per
sjabloon twee btw-regels over: de nieuwe op bijvoorbeeld 1510, en de oude op een rekening die er niet meer was. ERPNext
haalt bij het wisselen de sjablonen weg maar niet hun regels, en een nieuw sjabloon met dezelfde naam kreeg die er weer
bij.

- **Btw-sjablonen** voor verkoop en inkoop gaan nu met hun regels weg voordat het schema wisselt; daarna heeft elk
  sjabloon één regel, op een rekening van het nieuwe schema.
- **Btw-sjablonen voor artikelen** (Item Tax Template, bijvoorbeeld de VAT 21% en VAT 6% die ERPNext zelf zet) gaan mee
  weg, net als de verwijzing ernaar op artikelen en artikelgroepen. Ze wezen naar rekeningen die niet meer bestonden.
- **4060 Onkostendeclaraties** staat in het schema, onder 4000 Personeelskosten en met RGS-code, en de
  declaratiesoorten van Frappe HR boeken erop. Eerst maakte Frappe HR die rekening zelf aan, zonder nummer en onder
  9900 Belastingen. Een bedrijf dat al een rekening met die naam heeft, krijgt er bij het aanvullen van het schema geen
  tweede naast.

Een bedrijf waar het schema al eerder is gewisseld, wordt hiermee niet hersteld: kijk daar de btw-sjablonen na.

## 0.15.5 (28 december 2026): werving en sollicitatiegesprekken

Sollicitatiegesprekken als object: een functie met sollicitanten, hun score ten opzichte van het functieprofiel, een
assessment erbij, de datum van het gesprek en de vervolgacties met bij wie ze liggen. Zoveel mogelijk Frappe HR: de
functie is de `Designation` met zijn competenties (Skills), de vacature de `Job Opening`, de sollicitant de
`Job Applicant`, het gesprek het `Interview` met de interviewers en de beoordeling per interviewer de
`Interview Feedback` met een score per competentie. Uitleg in `docs/werving.md`.

- **Match met het functieprofiel** (`werving.match`): per competentie van de functie het gemiddelde van alle scores uit
  ingediende beoordelingen en assessments, daarna het gemiddelde over de competenties met een score. Wat nog geen score
  heeft, telt niet mee en staat apart als nog niet beoordeeld; een lege ster (nul) telt niet. Op de sollicitant in de
  laag: `xyz_match`, `xyz_beoordeelde_competenties`, `xyz_laatste_gesprek` en `xyz_volgende_actie`, bijgewerkt bij
  indienen en annuleren van een beoordeling of assessment, bij elk gesprek en bij een andere functie. Op het formulier
  per competentie een balk met de score, wat nog niet beoordeeld is, de open vervolgacties en de assessments.
- **Assessment** (eigen doctype, indienbaar): sollicitant, vacature, functie en bedrijf (opgehaald), soort
  (persoonlijkheid, capaciteiten, vakkennis, praktijkproef, referentiecheck, anders), aanbieder, datum, uitslag
  (geschikt, twijfel, niet geschikt; nodig om in te dienen), scores per competentie in de tabel Skill Assessment van
  Frappe HR, advies en rapport. De scores beginnen met de competenties van de functie. Voor HR Manager, HR User en
  System Manager.
- **Vervolgacties** per gesprek (`xyz_vervolgacties`, tabel Vervolgactie, ook na indienen te wijzigen): actie, wie,
  uiterlijk, status, opmerking. Elke open actie is een ToDo van Frappe voor die gebruiker met het gesprek als
  referentie (in de toewijzingen en in Nog te doen); zo nodig wordt het gesprek met hem gedeeld om te lezen. Gedaan
  sluit de ToDo, een verwijderde regel of een geannuleerd gesprek annuleert haar, een andere persoon krijgt een nieuwe;
  wie de ToDo zelf sluit of heropent, zet de actie op Gedaan of Open.
- **Rapport Werving**: per vacature de sollicitanten met status, match, beoordeelde competenties, aantal gesprekken,
  laatste en volgend gesprek, uitslag van het laatste assessment en de open vervolgacties met bij wie; filters bedrijf,
  vacature, functie en status. In het menu naast Verlofbewaking, met Assessments, en in de boom van mogelijkheden.
- **Demo** (`demo_dagelijks`, deel werving): zeventien vacatures verspreid over de bedrijven (vier al vervuld), elk met
  zes tot veertien sollicitanten; competenties bij de functies van de vacatures, per functie een eerste
  en tweede gesprek als soort (met de competenties als verwachte set), per sollicitant gesprekken met een of twee
  interviewers uit het bedrijf en hun beoordeling, assessments en vervolgacties bij medewerkers met een gebruiker. Vult
  ook aan als de vacatures er al staan, en maakt bij een tweede keer niets dubbel.

## 0.15.4 (28 december 2026): een contract voor elke demomedewerker

Op de demo-omgeving had driekwart van de medewerkers geen arbeidscontract: de demo voor de uren gaf alleen een paar
mensen per bedrijf er een. Zonder contract is er geen rooster en geen opbouw, en Verlofbewaking meldde ze terecht als
fout.

- **`demo_contracten`** geeft elke actieve medewerker zonder contract er een. Cao per bedrijf: de aannemer en de
  sonderingen Bouw & Infra (bouwplaats of UTA naar de functie), de installateur Technisch Installatiebedrijf, de
  houthandel Houthandel, het adviesbureau Architectenbureaus; de holding, het materieelbedrijf en de directie hebben
  geen cao en bouwen het wettelijke minimum op. Wie korter dan twee jaar in dienst is, heeft bepaalde tijd (een of
  twee jaar, het lopende jaar van de keten); een leerling heeft BBL; bij de houthandel een oproep- en een
  min-maxcontract, bij het materieelbedrijf een ingehuurde kracht. Uren: voltijd, 38 of 36 uur, vier of drie dagen.
  Wie een functie uit het functiehuis heeft binnen de cao van zijn bedrijf, krijgt schaal en trede. Wie al een
  contract heeft, blijft zoals hij is.
- **`demo_dagelijks`** roept dat eerst aan, geeft iedereen met een contract zonder startsaldo er een, boekt de opbouw
  van de afgelopen maanden van dit jaar en maakt aanvragen bij de bedrijven met nieuwe contracten.

## 0.15.3 (24 december 2026): verlof doorgelicht en Verlofbewaking

Het verlof in uren is breed getest (twee cao's, elke soort contract, in en uit dienst, wissels, verval, aanvragen) en
waar het stuk was hersteld. Personeelszaken krijgt één plek die laat zien of het goed gaat.

- **Inhaalslag** (`personeel.opbouw_inhalen`). De opbouw werd alleen geboekt als de planner op de laatste dag van de
  maand draaide; viel die dag uit (uitrol, storing), dan kwam de maand nooit meer. De dagelijkse taak boekt nu elke
  volledig afgelopen maand waarin nog niemand opbouw kreeg. Begrensd: hooguit twaalf maanden terug en nooit vóór de
  eerste opbouwboeking van de site. Een site die nog nooit opbouw had, begint bij de eerstvolgende maandafsluiting
  en krijgt niets met terugwerkende kracht.
- **Wettelijk minimum zonder cao.** Een contract zonder cao, of met een cao-periode zonder verlofrechten, bouwde niets
  op. Nu bouwt het per maand het wettelijke minimum op: vier keer de uren per week per jaar, naar rato van de dagen;
  bij nul-uren en oproep 4/52 per gewerkt uur. Inhuur en stage bouwen zonder cao niets op. In de
  Bedrijfsinstellingen (tab Werktijden en planning → Verlof zonder cao): aan of uit (standaard aan), de verlofsoort
  (leeg: Vakantie (wettelijk)) en de vervalregel (standaard zes maanden na het jaar). **Verandert voor bestaande
  omgevingen**: wie geen cao heeft, bouwt vanaf de eerstvolgende maandafsluiting op; eerdere maanden alleen als
  personeelszaken op *Opbouw inhalen* drukt.
- **Uit dienst.** Een medewerker met een datum uit dienst en een contract zonder einddatum bouwde door. De opbouw
  stopt nu op de datum uit dienst.
- **Afronding.** Elke maand werd op twee decimalen afgerond: twaalf keer 13,33 is 159,96 en geen 160. Een boeking
  bewaart nu vier decimalen; het saldo blijft op twee en een heel jaar telt op tot het jaarrecht.
- **Aanvraag** (`personeel.beschikbaar`). De toets keek alleen naar wat geboekt was: in januari kon je de
  zomervakantie niet aanvragen, en twee open aanvragen die elk pasten gingen er samen door. Beschikbaar is nu het
  saldo op de begindatum, plus de opbouw die tot dan nog komt, min de uren van andere open aanvragen van dezelfde
  soort; staat er later al verlof, dan geldt de krapste van die dagen. De melding noemt de drie getallen. Een
  verlofsoort die onder nul mag, wordt niet getoetst, zoals voorheen.
- **Verlofbewaking** (rapport, `verlofbewaking.stand`; menu Verlofbewaking, voor HR Manager, HR User en System
  Manager). Per bedrijf twaalf signalen met ernst (fout, let op, in orde), aantal en een klik naar de betrokken
  medewerkers, aanvragen of boekingen: opbouw van een afgelopen maand ontbreekt; opbouw wijkt af van de herberekening;
  actieve medewerker zonder lopend contract; contract zonder cao-periode met verlofrechten; geen feestdagenlijst;
  negatief saldo; saldo boven anderhalf keer het jaarrecht; uren die binnen negentig dagen vervallen; uit dienst met
  een restsaldo; aanvraag langer dan een week open; goedgekeurde aanvraag zonder verlofboeking; opname zonder
  goedgekeurde aanvraag. Bovenaan de aantallen per ernst en de datum van de laatste opbouw en het laatste verval.
  De knop **Opbouw inhalen** (HR Manager en System Manager) boekt binnen het venster van de inhaalslag de opbouw
  van wie die in een maand mist; wat al geboekt is, blijft zoals het is.
- Het rapport **Verlofsaldo** stond niet in het menu; het staat er nu, naast de Verlofbewaking.
- **Demo**: `demo_dagelijks` haalt op een bestaande site de ontbrekende opbouw in en maakt daarna de ontbrekende
  aanvragen; de uitvoer telt startsaldo, opbouw, ingehaald en aanvragen. De opbouw loopt tot en met de laatste volle
  maand.
- Tests: `test_verlof_breed` (33), `test_verlofbewaking` (11) en een test van de demo.

Niet gewijzigd, wel gezien: een startsaldo zonder cao-periode vervalt nooit, en uren die vóór een toekomstige
vakantie vervallen, telt de aanvraag nog mee (de Verlofbewaking meldt wat binnen negentig dagen vervalt).

## 0.15.2 (24 december 2026): goedkeuringsstromen

Goedkeuren was in 0.15.1 één stap met twee grenzen, alleen voor de inkooporder en de inkoopfactuur. Nu stelt een
bedrijf zelf in wie er achter elkaar tekent, per soort document. Daarnaast twee herstellingen.

- **Goedkeuringsstroom** (`goedkeuring.py`, doctype Goedkeuringsstroom met Goedkeuringsstap; menu Administratie →
  Goedkeuringsstromen). Een stroom geldt voor één bedrijf en één soort document, desgewenst alleen tussen twee
  bedragen, voor één afdeling of voor één project. De stappen staan in volgorde; per stap wie tekent (een vaste
  gebruiker, iedereen met een rol, de projectleider van het project, de budgethouder van het bedrijf, het
  afdelingshoofd of de leidinggevende van de aanvrager) en vanaf welk bedrag zonder btw de stap geldt: een klein
  document slaat de latere stappen over. Gelden er meer stromen, dan gaat die van het project voor, dan die van de
  afdeling, dan die met de hoogste ondergrens. Een stroom kan aanwijzen wie tekent als een stap niemand oplevert
  (een project zonder projectleider met een account); anders kan het document niet verder en zegt de melding welke
  stap dat is.
- **Soorten documenten**: inkooporder, inkoopfactuur, materiaalaanvraag, offerte en declaratie. Ze staan als één
  lijst in `goedkeuring.SOORTEN` (het doctype met het veld van het bedrag, het project, het bedrijf, de partij en de
  datum); een soort erbij is één regel daar en een migratie. De module hangt met `*` aan elk document en doet alleen
  iets bij een soort uit de lijst. Een materiaalaanvraag heeft geen totaal: het bedrag is de som van de regels.
- **Niet indienen zonder akkoord op elke stap.** Akkoord vragen zet de eerste stap bij wie tekent in Nog te doen,
  met een melding, en deelt het document met hem om te lezen; na een akkoord krijgt de volgende stap bericht.
  Afwijzen vraagt een reden en stopt de stroom: de aanvrager ziet het in Nog te doen, past het document aan en
  vraagt opnieuw. Verandert het bedrag terwijl de stroom loopt of klaar is (hoger of lager), dan begint hij opnieuw.
  Wie zelf alle stappen die nog open staan mag tekenen en het document indient, tekent ze daarmee.
- **Vier ogen** (per stroom): wie het document maakte of om akkoord vroeg, en bij een declaratie de medewerker zelf,
  tekent niet, ook niet met de juiste rol en ook niet door in te dienen.
- **Vervanger** (doctype Vervanging; menu Administratie → Vervangingen): wie afwezig is, wijst voor een periode een
  vervanger aan. Die ziet in Nog te doen wat op de afwezige wacht (met voor wie) en mag tekenen; de afwezige zelf
  ook nog. Een vervanger wijs je alleen voor jezelf aan; personeelszaken, de administratie en de beheerder mogen
  het voor een ander.
- **Spoor** (doctype Goedkeuringsbesluit; menu Administratie → Spoor van goedkeuringen): elke vraag, elk akkoord,
  elke afwijzing, elke herinnering en elke keer dat een akkoord vervalt, is een eigen record met de stap, wie, voor
  wie (bij een vervanger), wanneer en voor welk bedrag. Alleen de module schrijft het: geen rol heeft het recht een
  besluit te maken, te wijzigen of te verwijderen, en het record weigert het ook van de beheerder via een formulier
  of de API. Het spoor staat op het formulier onder Goedkeuring, met de stappen en wie ze tekent, ook na het
  indienen. De stand op het document zelf (`xyz_akkoord_…`) wordt bij elk opslaan teruggezet naar wat er stond.
- **Herinnering**: per stroom na hoeveel dagen wie tekent opnieuw bericht krijgt (dagelijkse taak); de herinnering
  staat in het spoor, de volgende komt na weer zoveel dagen.
- **Op het formulier** van alle vijf soorten: Akkoord vragen, Goedkeuren en Afwijzen, bovenaan en als grote knoppen
  bij het spoor (voor de telefoon). Nog te doen heet voor dit onderdeel nu Goedkeuren en toont de stap, het bedrag
  in de valuta van het bedrijf en voor wie je vervangt.
- **Wat er was, blijft.** Een bedrijf zonder actieve stroom voor de inkooporder of de inkoopfactuur houdt de twee
  grenzen uit de Bedrijfsinstellingen, met dezelfde velden, knoppen en meldingen als in 0.15.1; zodra er voor een
  soort een stroom is, gaat die voor. De tests van 0.15.1 zijn niet gewijzigd. Nieuw voor iedereen: ook zonder
  stroom komt elke vraag en elk besluit in het spoor.
- **Nazorgmeldingen** (rapport, `nazorg.overzicht`). De menuregel opende de lijst Issues en gaf *Pagina niet
  gevonden* voor wie de rol Support Team niet heeft. Het is nu een eigen overzicht van de meldingen bij de woningen
  die iemand mag zien (de rechten van het bouwnummer), met filters op project, woning, stand en *alleen mijn
  woningen*. Een klik op een melding toont haar, met doorzetten naar een onderaannemer en oplossen. De rechten van
  Issue zijn niet verruimd en niemand krijgt er een rol bij: de klantenservice van het bedrijf blijft dicht voor de
  kopersbegeleiding. Op het bouwnummer en in Nog te doen opent een melding in dit overzicht voor wie de Issue niet
  mag openen.
- **Demo**: `demo_goedkeuring` zet bij de aannemer drie stromen (inkoopfacturen langs projectleider, budgethouder
  en directie; offertes vanaf € 50.000; declaraties), een vervanging en facturen in elk stadium.
  `demo_dagelijks` geeft elk bedrijf van de groep een feestdagenlijst van Frappe HR voor dit en volgend jaar
  (Holiday List Assignment op het bedrijf): vier bedrijven zonder cao hadden er geen, waardoor hun verlofaanvragen
  werden overgeslagen. Een tweede keer draaien maakt die aanvragen alsnog.
- **Wat het niet doet.** Een stap is klaar met één akkoord: geen stap waar twee mensen samen moeten tekenen, geen
  stappen naast elkaar en geen meerderheid. Geen voorwaarden anders dan bedrag, afdeling en project (niet per
  leverancier, kostensoort of budget dat overschreden wordt). De budgethouder is er één per bedrijf (die uit de
  Bedrijfsinstellingen), niet per project of afdeling. Een vervanger heeft zelf geen vervanger, en een vervanging
  geldt voor alle stromen. Er is geen escalatie naar een ander als een stap te lang wacht, alleen de herinnering.
  Een ingediend document wordt niet teruggehaald als de stroom daarna verandert. Wie de stroom mag wijzigen
  (administratie, beheerder), kan zichzelf een stap geven: de wijziging staat in de versies van de stroom, niet in
  het spoor van het document. De declaratie houdt daarnaast de eigen goedkeuring van Frappe HR (de status
  Goedgekeurd van de declaratiegoedkeurder); de stroom komt daar bovenop en vervangt haar niet. De wijziging met
  goedkeuring uit de kopersbegeleiding (Goedkeuringsregel) is met rust gelaten: daar tekenen partijen naast elkaar,
  ook de koper in het portaal, en er wordt niets ingediend. Het rapport Nazorgmeldingen toont de bijlagen en de
  berichten bij een melding niet; daarvoor is de Issue zelf nodig. De feestdagenlijst per bedrijf is er alleen in
  de demo: een echt bedrijf zonder cao stelt haar in Frappe HR in.

## 0.15.1 (23 december 2026): ronde 1, goedkeuren en opleveren

Drie volgende onderdelen van ronde 1 uit de routekaart. In de boom van mogelijkheden staan ze niet meer op *komt*.

- **Inkooporders en inkoopfacturen goedkeuren** (`inkoopgoedkeuring.py`). In de Bedrijfsinstellingen (tab Inkoop en
  offertes) per bedrijf of inkooporders en inkoopfacturen langs een goedkeurder gaan, vanaf welk bedrag zonder btw de
  projectleider van het project akkoord geeft, vanaf welk bedrag de budgethouder, en wie de budgethouder is. Op de
  inkooporder en de inkoopfactuur staat de stand (Niet nodig, Akkoord nodig, Wacht op akkoord, Goedgekeurd,
  Afgekeurd), van wie het akkoord moet komen, wie tekende, wanneer en voor welk bedrag. **Boven de grens kan het
  document niet ingediend worden zonder akkoord.** Akkoord vragen geeft de goedkeurder een melding, deelt het
  document met hem om te lezen en zet het in zijn Nog te doen; goedkeuren of afkeuren (met een reden) doet hij met een
  knop op het formulier, ook op de telefoon. De velden van het akkoord zet alleen de module: wat een formulier of de
  API meestuurt, wordt teruggezet. Wordt het bedrag hoger dan waarvoor akkoord is gegeven, of krijgt het document een
  andere goedkeurder, dan vervalt het akkoord. Een factuur die helemaal binnen een goedgekeurde, ingediende
  inkooporder valt (met de eerdere facturen op die order erbij), hoeft niet opnieuw langs als het bedrijf dat aanzet.
  Zonder fixtures en zonder Workflow: eigen velden `xyz_akkoord_…` en instellingen.
- **Oplevering** (`oplevering.py`, doctype Oplevering met Opleverpunt, Oplevering Meterstand en Oplevering Sleutel).
  Eén opname per stap: de voorschouw door de koper, de vooroplevering en de oplevering, bij een bouwnummer of (zonder
  bouwnummer) bij het hele project. Bij de opname de punten (gebrek, nog uit te voeren of opmerking, met de plek, de
  onderaannemer en een foto), de meterstanden en de sleutels. Ondertekenen gebeurt op het scherm door de koper of
  opdrachtgever en het bedrijf (een vooroplevering tekent alleen het bedrijf) en legt de opname vast: daarna
  verandert alleen nog het herstel van de punten. Een oplevering is Aanvaard, Aanvaard met punten of Niet aanvaard.
  **Volgende stap** maakt de volgende opname met de punten die nog open staan. `oplevering.overzicht` geeft per
  project de stand per woning en de open punten per onderaannemer; in Nog te doen staan de getekende opnames waarvan
  de punten binnen een week hersteld moeten zijn.
- **Het proces-verbaal** (`oplevering.proces_verbaal`, knop *Proces-verbaal (pdf)*) volgt uit wat is vastgelegd:
  partijen, uitkomst, punten, meterstanden, sleutels, de onderhoudstermijn en de handtekeningen. Een opname die nog
  niet getekend is, geeft een concept zonder handtekeningen.
- **De onderhoudstermijn** begint op de datum van een getekende, aanvaarde oplevering en duurt het aantal maanden op
  de oplevering, anders dat uit de Bedrijfsinstellingen, anders zes. Het bouwnummer gaat op Opgeleverd met de datum
  en het einde van de termijn; bij een oplevering van het project komt de datum op het project
  (`xyz_opleverdatum`, als dat veld er is) en, als die nog leeg is, in *Inhouding valt vrij op*.
- **Garantie en nazorg** (`nazorg.py`, doctype Garantietermijn, eigen velden op Issue). Per project de
  garantietermijnen (onderdeel, maanden vanaf de oplevering, wie de garantie geeft); per woning staan op het
  bouwnummer de onderhoudstermijn, de garantietermijnen, de garantie van de installaties op de plek van de woning
  (`garantie_tot` op het gebouwelement) en de meldingen. Een melding is een Issue van ERPNext (soort Nazorg) met het
  bouwnummer, de plek, de melder en waar zij op de dag van de melding onder valt. Het bedrijf zet haar door naar een
  onderaannemer met een datum van herstel (desgewenst met een e-mail, zonder de gegevens van de bewoner), ziet wat
  te laat is en legt de oplossing vast. In Nog te doen: de open meldingen, voor wie de rol Support Team heeft en
  voor de kopersbegeleider van de woning.
- **Melden door de bewoner.** In het klantenportaal ziet de koper na de oplevering bij zijn woning de termijnen en
  zijn meldingen met de stand, en meldt hij een gebrek. Zonder account kan het met een **meldlink of QR-code per
  woning** (`/nazorg/<sleutel>`): de sleutel is niet te raden (256 bits), alleen de hash wordt bewaard, de pagina
  toont niets van de woning en het antwoord zegt alleen dat de melding is ontvangen. Begrensd op tien verzoeken per
  uur per adres op het internet, vijf meldingen per woning per dag en vijfentwintig open meldingen per woning; een
  foto of pdf tot 8 MB wordt afgeschermd bewaard.
- In het menu staan Opleveringen, Garantietermijnen en Nazorgmeldingen; op het bouwnummer de knoppen onder
  *Oplevering en nazorg*.
- **Demonstratiebedrijf** (`demo_oplevering.maak`): de grenzen en een twintigtal conceptfacturen in elke stand van
  de goedkeuring, elf opnames in de woonwijk van `demo_kopers` (drie woningen opgeleverd), zes garantietermijnen,
  een meldlink per opgeleverde woning en negen meldingen.

Wat het niet doet:

- **Goedkeuren**: één goedkeurder per document, geen keten van twee handtekeningen en geen vervanger bij afwezigheid
  (de budgethouder mag wel altijd in plaats van de projectleider tekenen). Het is een bevoegdheidsgrens, geen
  vier-ogenprincipe: een goedkeurder mag zijn eigen document goedkeuren, en als hij het zelf indient, is dat zijn
  akkoord. Er is geen toets tegen het budget van het project, en geen eigen scherm voor de telefoon: goedkeuren
  gebeurt op het gewone formulier. Een concept dat er al stond toen de instelling aanging, krijgt zijn stand bij het
  eerstvolgende opslaan; indienen zonder akkoord kan ook dan niet. Goedkeuren zegt niets over betaalbaar stellen.
- **Oplevering**: punten staan in een lijst, niet op de tekening of in het model, en een onderaannemer krijgt geen
  bericht of link om een punt gereed te melden (dat is het onderdeel *Punten op de tekening*). De koper vult de
  voorschouw niet zelf in het portaal in; de begeleider legt haar vast. De handtekening is een getekende
  handtekening op het scherm, geen gekwalificeerde elektronische handtekening. Het proces-verbaal wordt niet als
  bestand bij de opname bewaard: het wordt steeds opnieuw gemaakt uit de vastgelegde opname. De tekst is algemeen
  en volgt geen model van een garantie-instituut.
- **Garantie en nazorg**: waar een melding onder valt, volgt alleen uit de datums; of een gebrek onder de garantie
  valt, beoordeelt het bedrijf. De garantietermijnen gelden per project, niet per woning. De meldlink is alleen
  bij het maken te zien (een nieuwe link maakt de oude ongeldig) en staat dus niet vanzelf op het proces-verbaal.
  Via de meldlink ziet de bewoner zijn meldingen niet terug en krijgt hij geen bevestiging per e-mail; in het
  portaal ziet hij de stand wel. Een melding zonder e-mailadres staat in de Issue op naam van de gast. De
  onderaannemer meldt niet zelf gereed, en er wordt geen werkbon voor een eigen monteur gemaakt. Wie de Issue zelf
  opent, heeft de rol Support Team van ERPNext nodig; het overzicht op het bouwnummer werkt ook zonder.

## 0.15.0 (23 december 2026): ronde 1, contractgeld en vragen

De eerste drie onderdelen van ronde 1 uit de routekaart. In de boom van mogelijkheden staan ze niet meer op *komt*.

- **Inhoudingen** (`inhoudingen.py`). Op het project het percentage dat wordt ingehouden, het maximum over het hele
  werk en de datum waarop de inhouding vrijvalt (het einde van de onderhoudstermijn). Op de verkoop- en de
  inkoopfactuur het ingehouden bedrag en een vinkje met datum voor de vrijgave; vrijgeven kan ook na het boeken. Een
  nieuwe verkoopfactuur op een project met een percentage krijgt een voorstel (over het bedrag zonder btw, tot het
  maximum van het project); wie zelf een bedrag invult, houdt dat. `inhoudingen.overzicht` geeft per project wat er
  bij opdrachtgevers staat, wat er op onderaannemers is ingehouden, wat is vrijgegeven en wat wanneer vrijvalt.
  **Er wordt niets in het grootboek geboekt**: het is een register naast de facturen.
- **Bankgarantie** (nieuw doctype): bankgarantie, concerngarantie, borgtocht of waarborgsom, afgegeven aan een
  opdrachtgever of ontvangen van een onderaannemer of leverancier, met bank, nummer, bedrag, looptijd (tot een
  einddatum, tot de oplevering of tot het einde van de onderhoudstermijn), provisie en bijlage. Een lopende garantie
  tot een einddatum gaat na die datum op Verlopen; de eigenaar krijgt 30 dagen vooraf een melding. In Nog te doen: de garantie die
  binnen 30 dagen afloopt en de inhouding die vrijvalt.
- **Vragen aan de ontwerpende partij** (`projectvragen.py`, doctype Projectvraag; elders een RFI): doorgenummerd per
  project, met onderwerp, discipline, de tekening of het element waar het om gaat, aan wie, wanneer het antwoord
  nodig is, het antwoord en de gevolgen voor kosten en planning. Een gestelde vraag is na de datum te laat: dat staat
  in de lijst, op het formulier en in Nog te doen van wie de vraag stelde. `projectvragen.overzicht` telt per project
  de open en te late vragen en de gemiddelde doorlooptijd. Een antwoord met gevolgen wordt nog geen meerwerk.
- **Liquiditeitsprognose** (rapport, `liquiditeit.py`): per week voor de komende dertien weken het beginsaldo van de
  bank uit het grootboek, de openstaande verkoop- en inkoopfacturen op hun vervaldatum, de nog niet gefactureerde
  termijnen van verkooporders en bestelde inkoop, lonen en vaste lasten als gemiddelde van drie maanden
  journaalposten, de btw uit de laatste kwartaalaangifte (alleen een Nederlands bedrijf) en het eindsaldo. Wat over
  de vervaldatum is, staat in de eerste week; conceptfacturen tellen mee met het filter *Met concepten*. Het
  rekenwerk is een functie zonder database (`liquiditeit.prognose`).
- Bij een project staan de garanties en de vragen onder de verbindingen; in het menu staan Projectvragen, Garanties
  en de Liquiditeitsprognose.
- **Demonstratiebedrijf** (`demo_contractgeld.maak`): bij de aannemer inhoudingen op zeven werken (alleen op
  conceptfacturen), twaalf garanties en vijfentwintig projectvragen in elke stand.

Nog niet: de inhouding telt niet mee in de liquiditeitsprognose (een factuur staat er met het hele openstaande
bedrag), en een garantie tot de oplevering verloopt niet vanzelf.

## 0.14.34 (23 december 2026): de routekaart uit het marktonderzoek

De functies van ruim zestig pakketten voor de bouw (Nederland, België en internationaal; 952 functies) zijn naast
Origin gelegd. Het verslag staat in `docs/marktonderzoek.md`: de dekking per domein, waar Origin sterk is en de lijst
van wat ontbreekt.

- **108 onderdelen die nog komen** staan in de boom van mogelijkheden met de ronde erbij (`gepland`: ronde 1, 2 of 3).
  Het scherm Mogelijkheden toont ze als *komt*, zodat een bedrijf ziet wat er aankomt.
- **Vijf nieuwe takken**: Calculatie en aanbesteding, Uitvoering op de bouwplaats, Koppelingen en standaarden,
  Duurzaamheid, Prefab en productie.
- **Andere landen**: wat alleen in België, Duitsland, het Verenigd Koninkrijk of de Verenigde Staten geldt, heeft de
  landcode en verschijnt alleen bij een bedrijf in dat land.
- **Demonstratiebedrijf, dagelijks werk** (`demo_dagelijks`): verlof in uren met kalenders, saldo, opbouw en
  aanvragen, offerteaanvragen met offertes van leveranciers, meldingen van klanten, vacatures en sollicitanten, het
  wagenpark, opleidingen, flexplekken en de loonaanlevering. Daarmee is geen lijst in de demonstratie meer leeg.
- De stand per land telt alleen wat er staat: een onderdeel dat nog komt, telt niet mee als eigen onderdeel van een
  land.

## 0.14.33 (23 december 2026): de naam is OpenAEC Origin

XYZ was de werknaam; het geheel heet nu **OpenAEC Origin** (de repo `openaec-origin`). Deze app blijft `openaec_bouw`.

- De teksten in de schermen en in de code zeggen Origin in plaats van XYZ; de app heet in de lijst van apps OpenAEC
  Origin (`app_title`).
- De werkruimte, de zijbalk en de tegel **Bouwbedrijf** heten op het scherm **Origin**, in het Nederlands en het
  Engels. Het record en het adres (`/desk/bouwbedrijf`) blijven zoals ze zijn, zodat koppelingen en eigen zijbalken
  blijven werken; de vertaling zet de naam om.
- Ongewijzigd: de module OpenAEC Bouw, het voorvoegsel `xyz_` op velden en de namespace `oxyz::` in IFCX. Die staan in
  de database en in bestanden van omgevingen.

## 0.14.32 (23 december 2026): de stand per land

De app is voor elk land, maar alleen Nederland is helemaal ingericht. Dat staat nu in het scherm zelf.

- **Stand per land** (`landen` in `mogelijkheden.json`): Nederland is *compleet*; elk ander land is *basis*: alles wat
  voor elk land geldt werkt, en wat per land verschilt (belasting, rekeningschema, personeel en loon) komt uit
  standaard ERPNext.
- **Mogelijkheden** toont bovenaan per land van de bedrijven waar dat land staat. Een bedrijf buiten Nederland ziet
  welke onderdelen er voor zijn land nog niet zijn, in plaats van alleen *Alleen in NL* per regel.
- `mogelijkheden.overzicht` geeft `lokalisatie`; `stand_van_land(code)` zegt het voor code.

## 0.14.31 (18 december 2026): ISO 9001, juridische zaken en een dashboard per afdeling

Wat ISO 9001 verder vraagt, op KAM (`iso9001`):

- **Processen** (4.4): de procedures van ERPNext krijgen de soort (besturend, primair, ondersteunend), het doel, de
  input en output, de afnemer, de doelstelling die het proces meet en de paragrafen van de norm. De eigenaar en de
  stappen staan al in de procedure.
- **Contextanalyse** (4.1–4.3): per bedrijf en jaar de sterkten, zwakten, kansen en bedreigingen, de belanghebbenden
  met hun verwachtingen, en het toepassingsgebied met wat niet van toepassing is. Vaststellen vraagt van elk iets.
- **Risico's en kansen** (6.1): het register `Kwaliteitsrisico` per proces, kans maal impact; een hoog risico heeft een
  maatregel, die met één knop een verbeteractie wordt.
- **Dekking van de norm**: per paragraaf (4.1 tot en met 10.3) of het bedrijf het geregeld heeft en waar, uit wat er in
  het systeem staat. Op het KAM-overzicht.
- **Kwaliteitshandboek**: alles van één bedrijf in één document in de volgorde van de norm, met het beleid en de
  hoofdstukken uit het handboek op het intranet; als PDF vanaf het KAM-overzicht.
- Demo: `demo_iso.maak` (ook via `demo_kam.maak`): per bedrijf de context, de proceskaarten, risico's en kansen en het
  kwaliteitshandboek; de vaste gezichten krijgen een uitgeschakeld account om proceseigenaar te zijn.
- Demo: `demo_loopbaan.maak`: vijf jaar personeelsgeschiedenis. Per medewerker een cv (opleiding, eerdere werkgevers),
  een loopbaan met promoties, een keten van contracten met periodieken (niet na een onvoldoende beoordeling),
  jaarlijkse functioneringsgesprekken met wisselende uitkomsten en vaardigheden; de groep groeit en er gaan mensen weg.

**Juridische zaken** (`juridisch`): een geschil of procedure met de wederpartij (klant, leverancier, medewerker of
overheid), onze rol, het forum (Raad van Arbitrage voor de Bouw, kantonrechter, rechtbank, kort geding …), zaaknummer,
advocaat, vordering, kans en voorziening. De zittingen staan in de zaak; een geplande zitting komt in de agenda en de
behandelaar en het hoofd juridische zaken krijgen zeven dagen en één dag ervoor een melding. De kosten zijn de
inkoopfacturen met `xyz_juridische_zaak`. Een geschikte of afgehandelde zaak laat geplande zittingen vervallen.

**Afdelingen en een dashboard per afdeling** (`afdelingen`, pagina `/desk/afdeling`): een afdeling (`Department`)
krijgt een soort (`xyz_soort`) en een hoofd (`xyz_hoofd`). Het dashboard rekent per soort: verkoop de omzet, nieuwe
leads, open verkoopkansen, de pijplijn (gewogen en totaal), uitstaande offertes, de scoringskans en de
orderportefeuille; calculatie de uitgebrachte offertes; uitvoering de lopende werken, wat over de einddatum is, de uren en
de incidenten; inkoop het volume, open en te late orders en het oordeel over leveranciers; financiën de debiteuren, wat
meer dan 30 dagen over tijd is, de crediteuren en DSO; personeelszaken de bezetting, in- en uitstroom, het verloop,
aflopende contracten en de gemiddelde beoordeling; KAM de cijfers van het KAM-overzicht; juridische zaken de lopende
zaken, zittingen, vorderingen en voorzieningen; de directie het geheel. Met dezelfde periode vorig jaar ernaast en
grafieken per maand. Een afdeling van de holding kijkt naar de hele groep; wie hoofd is, krijgt zonder keuze zijn eigen
afdeling.

**Btw verlegd geboekt.** Een inkoopfactuur met btw naar ons verlegd boekt de btw op 1580 (te vorderen) en 1540 (af te
dragen) tegen het tarief van de factuur; samen nul, de aangifte telt hem één keer.

**ERPNext-teksten, tweede ronde.** 2.341 bestaande vertalingen van Frappe, ERPNext en Frappe HR met de vaste termen
(Memoriaalboeking, Activum, Artikel, Relatie, Werkbon, Productieorder …) en overal je in plaats van u.

- Demo: `demo_organisatie.maak` draait in volgorde `demo_loopbaan`, `demo_afdelingen` (per bedrijf een volledige
  indeling met hoofden en wie aan wie rapporteert; de Engelse standaardafdelingen gaan uit), `demo_verkoop` (twee jaar
  leads, verkoopkansen en offertes; gewonnen, verloren met reden of verlopen) en `demo_juridisch` (acht verzonnen zaken
  met zittingen, waarvan de eerste in januari, en de advocaatkosten).

## 0.14.30 (18 december 2026): btw verlegd volgens de Nederlandse regels, en ERPNext in goed Nederlands

**ERPNext in het Nederlands.** Frappe, ERPNext en Frappe HR hadden ruim 4.000 teksten zonder Nederlandse vertaling,
en de bestaande vertaling was wisselend ("Asset" werd "aanwinst", "Timesheet" "Rooster", "Quotation" "Citaat").
`translations/nl.csv` vult dat aan (3.766 teksten) en zet 371 namen van doctypes recht, met vaste termen
(Grootboekrekening, Memoriaalboeking, Activum, Urenstaat, Offerte, Medewerker, Declaratie). Frappe laadt de vertaling
van XYZ na die van ERPNext, dus deze gaat voor. Na een update van ERPNext zegt `vertaling.nl_ontbreekt` wat er nog
mist; `vertaling.nl_schrijf` voegt vertalingen toe.


Btw verlegd zat er deels in (het sjabloon, de rubrieken 1e en 2a, de e-factuur); nu ook de rest (`btw_verlegd`).

- **Het vinkje BTW verlegd werkt.** Op de klant en de leverancier zet het een nieuwe factuur op het verlegde
  btw-sjabloon (`VVERL`, `IVERL`); het vinkje op de factuur doet hetzelfde, en een factuur met dat sjabloon krijgt het
  vinkje. Het vinkje bestond alleen op omgevingen die van Z kwamen en deed daar niets; nu staat het overal.
- **Wat er op de verkoopfactuur moet staan.** Bij btw verlegd de vermelding "Btw verlegd", bij een levering binnen de
  EU "Intracommunautaire levering", beide met het btw-nummer van de afnemer, vooraan in de voorwaarden (een btw-regel
  van nul wordt standaard niet afgedrukt). Zonder btw-nummer van de afnemer boekt zo'n factuur niet.
- **Verlegde inkoop tegen 9%.** De inkoopfactuur heeft het tarief van de verlegde btw (`xyz_verlegd_tarief`, 21 of 9);
  de aangifte rekent rubriek 2a en de aftrek in 5b daarmee, in plaats van altijd 21%.
- **Opgaaf ICP**: per afnemer de leveringen van goederen en de diensten apart, zoals de opgaaf ze vraagt.
- Nog niet: de verlegde btw boeken op de rekeningen 1540 en 1580 (de aangifte rekent hem uit, de boekhouding houdt
  hem niet bij); een eigen afdrukformaat voor de factuur.

## 0.14.29 (18 december 2026): KAM, de rest van het managementsysteem

Wat een certificaat (ISO 9001, ISO 14001, VCA, de CO2-Prestatieladder) naast de RI&E, de toolboxen en de doelen nog
vraagt. Code in `kam_systeem`; het hoort bij het onderdeel KAM.

- **CO2-footprint** (`CO2 Emissie`): verbruik per bron met de emissiefactor, de uitstoot per scope. De factoren zijn
  standaardwaarden (`kam_systeem.EMISSIES`); per regel aan te passen naar het rapportagejaar.
- **V&G-plan** (`VG Plan`) per project: coördinator, risico's met Fine en Kinney, en of het werk gemeld moet worden
  (meer dan 500 mandagen, of langer dan 30 werkdagen met meer dan 20 mensen).
- **Taakrisicoanalyse** (`Taakrisicoanalyse`): een TRA, of een LMRA met vijf vragen; één nee en de status is Niet starten.
- **Auditplanning** (`Interne Audit`): een uitgevoerde audit komt op het bedrijfscertificaat; de knop *Afwijking*
  maakt een `Non Conformance` met de audit als bron.
- **Directiebeoordeling**: een `Quality Meeting` met de vaste agendapunten en de KAM-cijfers van dat jaar, vanaf het
  KAM-overzicht.
- **Leveranciersbeoordeling**: vijf cijfers en een oordeel dat ook op de leverancier staat (`xyz_oordeel`).
- **Klanttevredenheid en klachten**: `Quality Feedback` met bedrijf, project en het gemiddelde cijfer; een klacht is
  een `Non Conformance` met de soort Klacht en de klant.
- **Registers**: `Wettelijke Eis` (hoe het bedrijf voldoet, wanneer getoetst), `Milieuaspect` (ernst × frequentie)
  en `Gevaarlijke Stof` (veiligheidsinformatieblad, met een signaal als het ontbreekt of ouder is dan vijf jaar).
- **Noodplan en oefeningen** (`Noodplan`, `Noodoefening`), met het aantal BHV'ers met een geldig certificaat.
- Vijf metingen erbij voor de doelstellingen: CO2-uitstoot, interne audits, klachten, klanttevredenheid en
  noodoefeningen. Het KAM-overzicht toont ze, met de auditplanning, de eisen die aandacht vragen, leveranciers die
  niet zonder meer zijn goedgekeurd en stoffen zonder actueel blad.
- Een kantoor (adviesbureau, architect, holding) heeft het V&G-plan en de TRA niet in het menu.
- Hersteld: het KAM-overzicht en het concernscherm laadden na de eerste keer niet opnieuw bij een ander bedrijf of
  een andere periode; *Deelnemers van het project* op de toolbox miste de lopende week als de week op de omgeving
  niet op maandag begint; de demo gaf bij opnieuw draaien steeds meer persoonscertificaten.
- Demo: `demo_kam_systeem.maak` (ook via `demo_kam.maak`).

## 0.14.28 (18 december 2026): KAM, kwaliteit, arbo en milieu

Kwaliteit en veiligheid heet nu **KAM: kwaliteit, arbo en milieu** en is uitgebreid. Waar ERPNext het al heeft, komt
het uit de Quality-module; de laag zet er het bedrijf, het project en de bron bij (`kam.VELDEN`).

- **Toolboxen** (`Toolbox`): onderwerp, project, de inhoud (ook uit het handboek) en de deelnemers met wie er was. De
  knop *Deelnemers van het project* haalt ze uit de weekstaten. In de Bedrijfsinstellingen staat hoeveel toolboxen
  iemand per jaar bijwoont (standaard 10).
- **RI&E** (`Risicoinventarisatie`): risico's met Fine en Kinney (waarschijnlijkheid × blootstelling × effect) en de
  klasse; vaststellen vraagt een maatregel bij elk risico boven Aanvaardbaar, en de toets door een kerndeskundige als
  het bedrijf meer dan 25 medewerkers heeft of geen erkend branche-instrument gebruikt. Het **plan van aanpak** is een
  preventieve verbeteractie (`Quality Action`) met een regel per maatregel; een afgeronde regel rondt de maatregel af.
- **Afvalafvoer**: per project en afvalstroom, met de euralcode, het gewicht, de verwerker en de begeleidingsbrief
  (verplicht bij gevaarlijk afval). Daaruit volgt hoeveel er gescheiden is.
- **Doelstellingen die zichzelf meten**: een `Quality Goal` met bedrijf en jaar, en per doel een meting (LTIF,
  ongevallen, incidenten, inspecties, toolboxen, toolboxdeelname, certificaten geldig, open maatregelen, afval
  gescheiden). Een beoordeling (`Quality Review`, ook de periodieke die ERPNext zelf maakt) vult de gemeten waarden in
  en zet elk doel op gehaald of niet.
- **Afwijkingen en verbeteracties** (`Non Conformance`, `Quality Action`) met bedrijf, project en bron.
- **KAM-overzicht** (`/desk/kam`): per bedrijf en periode de LTIF, incidenten, inspecties, toolboxen en wie achterloopt,
  certificaten, open maatregelen uit elke bron, afval, de RI&E en de stand van de doelen.
- Demo: `demo_kam.maak` (RI&E met plan van aanpak, toolboxen, afval, doelen met een beoordeling, een interne audit).

## 0.14.27 (17 december 2026): de repository van het woningtype op de Git-server

- **Repository op de Git-server** op het woningtype (`woning.zorg_voor_repo`): maakt wat ontbreekt (de organisatie,
  de repository) en zet het moedermodel en de lagen van de opties op hun pad; wat anders is, wordt een nieuwe versie,
  wat gelijk is blijft staan. Daarna verwijst het model van elk bouwnummer (`bouwnummers/<nr>.ifcx`) naar bestanden die
  er echt zijn. Voorheen moest de repository al bestaan.
- Een optie kreeg **Laag als bestand**: het IFC-bestand met wat de optie aan het moedermodel toevoegt.
- De demo van de rijwoningen zet aan het eind de repository, de lagen en de vier bouwnummers op de Git-server van de
  omgeving (`demo_rijwoningen.naar_git`, ook los te draaien); zonder Git-server slaat zij dat over.

## 0.14.26 (17 december 2026): soort bedrijf

- **Soort bedrijf** in het scherm Mogelijkheden (naast het gekozen bedrijf, of meteen als de omgeving één bedrijf
  heeft): aannemer, installateur, ingenieurs- of adviesbureau, architect, geotechniek, handel, materieelverhuur of
  holding. Het zet in één keer uit wat zo'n bedrijf niet gebruikt en de rest aan, en zet de vinkjes die erbij horen
  (een aannemer en een handel houden een magazijn bij). Daarna kiest het bedrijf per onderdeel zelf verder; er gaan
  geen gegevens weg (`mogelijkheden.kies_bedrijfstype`, `BEDRIJFSTYPEN`).
- Het soort staat in de Bedrijfsinstellingen (*Soort bedrijf*). De demo deelt de zeven bedrijven van de groep zo in.

## 0.14.25 (17 december 2026): documenten in het klantenportaal

- **Documenten** op de projectpagina van het portaal: de bestanden in de map *Voor de klant* van de projectmap in
  Storage, en het consumentendossier van de Wkb zodra het er is (`portaal.documenten`). Het bedrijf zet daar zelf neer
  wat de klant mag zien; de rest van de projectmap blijft intern.
- **Downloaden** (`portaal.document`) alleen ingelogd, als klant met toegang of als medewerker, niet met een kijklink.
  Een bestand uit Storage gaat via een kortlevende link van de opslag; het downloaden staat in het portaallogboek.
- In het portaal ziet een medewerker waar de klant zijn documenten vandaan krijgt, of dat het project nog geen
  projectmap heeft.

## 0.14.24 (17 december 2026): het functiehuis

Logica in `functiehuis.py`; het overzicht is het rapport *Functiehuis*.

- **Functie** is de `Designation` van ERPNext, met in de laag de cao, de functiegroep, de salarisschaal en het
  functieprofiel: taken, verantwoordelijkheden en kwalificaties.
- **Salarisschaal** is de `Employee Grade` van Frappe HR, met in de laag de cao, de functiegroep en de **treden**
  (doctype `Salaristrede`): het maandloon bij voltijd, en het uurloon uit de normuren van de cao (maandloon / (normuren
  × 13 / 3)). Treden op volgorde, elk nummer één keer, oplopend in loon.
- **Het arbeidscontract** neemt de schaal van de functie als er geen staat. Met het nieuwe vinkje *Loon volgt de
  schaal* komen het maandloon (naar rato van de contractfactor) en het uurloon uit de trede.
- **Loonafspraak**: op de cao-periode zet *Loonafspraak toepassen op de schalen* een verhoging (percentage, bedrag of
  beide) in één keer in alle schalen van die cao, en rekent daarna de lopende contracten die de schaal volgen opnieuw.
  Elke afspraak één keer (`toegepast_op` op de loonafspraak).
- **Het rapport Functiehuis**: per functie de sector, cao, functiegroep en schaal met het laagste en hoogste loon en
  het aantal medewerkers; of per medewerker de schaal, trede en het loon, en of er nog een periodiek in de schaal zit.
- **Demo** (`demo_functiehuis.maak`): functieprofielen voor de functies van de groep, schalen voor Bouw & Infra
  (bouwplaats en UTA), het Technisch Installatiebedrijf, de Houthandel en de Architectenbureaus, en de lopende
  contracten op schaal en trede. De bedragen zijn voorbeeldbedragen, geen loontabel uit een cao.

## 0.14.23 (17 december 2026): meerwerk factureren, de woning in 3D en tekeningen in Storage

- **Meerwerk factureren**: op het bouwnummer zet de knop *Meerwerk factureren* het goedgekeurde meerwerk dat nog niet
  gefactureerd is op één conceptfactuur aan de koper, per wijziging een regel (`kopers.factureer_meerwerk`). De
  wijziging onthoudt haar factuur, zodat niets twee keer gefactureerd wordt. Vervalt meerwerk van een conceptfactuur,
  dan gaat die factuur weg en staat de rest weer open; staat het op een geboekte factuur, dan eerst crediteren. Een
  verwijderde of geannuleerde factuur geeft het meerwerk weer vrij.
- **De woning in 3D** voor de koper en voor de leverancier met een link (`public/js/woning_3d.js`): elke ruimte een
  vloer met wanden in de kleuren die de koper koos, per verdieping op elkaar, de ruimtes van een gekozen optie erbij.
  Draaien, zoomen, per verdieping kijken; een klik op een ruimte opent het paneel om haar in te richten, en een nieuwe
  vloer of wand kleurt meteen mee. Er is geen model voor nodig: de maten komen van het woningtype.
- **De tekeningen van de demo in Storage** (`demo_werken.naar_storage`, ook aan het eind van `demo_werken.maak`): de
  tekeningenset van elk werk in de projectmap, in het projectdossier onder de fase van het werk (ontwerp, uitvoering,
  oplevering) en de discipline van het blad, en een **IFC-model per werk** (`demo_werken.model`: dezelfde maten als de
  tekeningen, met bouwlagen, schil, ruimtes en inrichting zoals vastgoed ze schrijft) in de map van het 3D-model.
  Herhaalbaar: wat er al staat, blijft staan.

## 0.14.22 (17 december 2026): de koper kiest zelf, richt in en deelt zijn woning

Logica in `woning.py`; de pagina van de koper is `/portaal/w/<bouwnummer>`.

- **Het bedrijf bepaalt wat mag**, per project (vier vinkjes op het project): zelf opties kiezen, de woning inrichten,
  de lijst met wat de koper nog moet regelen, en delen met een leverancier. Alles staat uit tot het bedrijf het aanzet.
- **Zelf kiezen**: de koper kiest in het portaal uit de optielijst van zijn woningtype. Zijn keuze is zijn akkoord. Per
  optie zegt het bedrijf of de koper haar zelf mag kiezen; wat definitief is, haalt de koper niet meer weg.
- **Ruimtes op het woningtype**, met maten en een plek op de plattegrond. Een ruimte kan bij een optie horen: met de
  aanbouw is de woonkamer dieper en de tuin korter.
- **Inrichten**: de koper klikt op de plattegrond een ruimte aan en kiest een vloer, een wand, een plafond en
  raambekleding uit de **afwerkingen** van het bedrijf (met kleur en richtprijs). Het blijft bewaard.
- **Wat u nog moet regelen**: de **regelpunten** van het bedrijf, uitgerekend voor deze woning: vloerbedekking per
  ruimte in m² met snijverlies, plinten in meters, raambekleding per raam, met een richtbedrag bij de gekozen
  afwerking. Een punt vervalt als de koper een betaalde optie koos waarmee het bedrijf het regelt. De koper vinkt af.
  `woning.standaardlijst` zet een eerste lijst van tien punten neer.
- **Delen met een leverancier**: een link (`/woning/d/<sleutel>`) met de plattegrond, de maten en naar keuze de
  inrichting en de gekozen opties. Zonder de naam van de koper en zonder prijzen; de link verloopt en is in te trekken.
- **Contract**: de knop Contract maken op het bouwnummer maakt een Contract van ERPNext met de koopsom en de
  definitieve opties.
- **Het gesprek is per klant**: een koper ziet in het portaal alleen zijn eigen gesprek en wat het bedrijf aan alle
  klanten van het project schreef. Voorheen zagen alle klanten van één project elkaars berichten. Het bedrijf kiest
  bij een bericht aan wie het gaat.
- **Het model op de Git-server**: het woningtype wijst naar een repository en een moedermodel, een optie naar haar
  laag. Het model van een bouwnummer (`woning.samenstelling`) is een `.ifcx` met het moedermodel, de lagen van de
  definitieve opties en de inrichting (`oxyz::inrichting`); het wordt naar de Git-server van de omgeving geschreven
  zodra een wijziging definitief is, en met de knop op het bouwnummer.
- **Demonstratiebedrijf** (`demo_rijwoningen.maak`): vier rijwoningen met vier kopers (naam, adres, contactpersoon),
  een aanbouw en een dakkapel als optie, contracten, een gesprek per koper, de inrichting van bouwnummer 1 en een link
  voor de keukenleverancier.

Nog niet: het schrijven naar de Git-server is alleen getest tegen een nagebootste server, en het BIM Platform leest de
`.ifcx` van een bouwnummer nog niet; de koper ziet zijn woning als plattegrond, niet in 3D; een optie die de koper koos,
geeft nog geen meerwerkfactuur.

## 0.14.21 (17 december 2026): de plek van een werk, en een groter demonstratiebedrijf

- **Werk** is een nieuwe soort plek (`Location`): de plek van een project, met adres en ligging. Het project wijst
  ernaar met **Plek van het werk** (`xyz_locatie`). Een werk is geen vastgoed van het bedrijf: het staat niet tussen
  de locaties.
- **Lopende werken op de kaart**: de kaart van Vastgoed toont de plekken van de lopende projecten als ruit, aan en uit
  te zetten; klikken opent het project (`vastgoed_scherm.werken`).
- **Demonstratiebedrijf** (`demo_werken.maak`): 64 nieuwe projecten in de orderportefeuille van de zes
  werkmaatschappijen; voor elk project een plek en een adres in de plaats uit de naam, een werkvoorbereider en een
  uitvoerder, en de fasen van het vak als taken met een stand die past bij vandaag.
- **Tekeningen** (`demo_tekeningen`): per project een set op schaal met kader en onderhoek: situatie, plattegrond,
  gevels en doorsnede, en naar het vak een funderingsplan, een installatietekening of een sondeerplan. Elk blad als
  SVG (om te bekijken) en als DXF op ware grootte met lagen (om in een CAD-programma te openen); bij lopend werk alle
  bladen ook als één pdf. De bestanden hangen aan de plek van het werk, omdat ERPNext op een project maar vier
  bijlagen toestaat.

Nog niet: de tekeningen in de projectmap van Storage (dat is een andere app), een tekeningenlijst met wijzigingen, en
een IFC-model per project. De tekeningen zijn verzonnen: ze lijken op een tekening, het is geen ontwerp.

## 0.14.20 (17 december 2026): website per bedrijf en een eigen variant

Stap 13 van de routekaart. Logica in `website.py`.

- **Websitepagina**: de pagina's van de website van een bedrijf, met één voorpagina die de andere als tegels toont.
  De website gaat aan in de Bedrijfsinstellingen (tabblad met de huisstijl), waar ook het adres, de regel onder de
  naam en het contact onderaan staan.
- **Het adres** is `/w/<naam>` en `/w/<naam>/<pagina>`. Een bedrijf zonder website en een pagina die niet is
  gepubliceerd, bestaan voor een bezoeker niet (404). Een eigen domein wordt bij het bedrijf onthouden; het moet in
  de SuperCloud naar de omgeving wijzen.
- **Het sjabloon** is één HTML-bestand met Jinja en één stylesheet (`templates/website/`), buiten het paginasjabloon
  van Frappe om. Menu met het klantenportaal en het intranet, de kleur uit de huisstijl.
- **Websitevariant**: een eigen sjabloon en stijl voor één bedrijf. `publiceer` neemt ze aan van de Git-server, met de
  sleutel van de variant; een sjabloon dat op proef een fout geeft, wordt geweigerd en de vorige versie blijft staan.
  Geeft een variant bij het tonen toch een fout, dan valt de pagina terug op het standaardsjabloon.
- **Afgesloten**: een sjabloon van buiten draait in een afgesloten Jinja-omgeving zonder Frappe en zonder database,
  alles wat het toont is tekst behalve de tekst van de pagina zelf, en de pagina gaat de deur uit met een
  Content-Security-Policy zonder scripts.
- Demo: `demo_website.maak`.

Nog niet, en waarom: het **eigen domein** en de **haak in de Git-server** die na een push publiceert, zijn van de
SuperCloud (de ingang en de Git-server per omgeving), niet van deze app. Een eigen variant van het **portaal en het
intranet**: die volgen de huisstijl. **Eigen app**: eigen Python vraagt een eigen bench per klant; dat is een keuze
in de SuperCloud en staat nog op "komt".

## 0.14.19 (17 december 2026): meetpunten en de koppelingen naar buiten

Stap 12 van de routekaart: wat een partij van buiten vraagt, gebouwd tot waar het zonder die partij kan. Per
koppeling staat in `docs/koppelingen.md` wat er werkt, wat er ontbreekt en wie dat levert.

- **Meetpunten** (`meetpunten.py`, doctypes Meetpunt en Meetwaarde): een sensor of gebouwbeheersysteem stuurt waarden
  in met de sleutel van het meetpunt (`meet`, `meet_reeks`); er hoort geen account bij en met de sleutel is niets te
  lezen. Onder- en bovengrens en stilvallen worden bewaakt: bij de overgang een melding, en als dat is ingesteld een
  storing (werkbon) voor de klant van de installatie. Het meetpunt toont de grafiek van de laatste dagen. Oude waarden
  worden opgeruimd.
- **Loonkoppeling** (`loonkoppeling.py`, doctype Loonaanlevering): per bedrijf en periode één CSV met de gewerkte
  uren, het verlof, de feestdagen, de kilometers en de onkosten uit de goedgekeurde weekstaten, het verlof uit Frappe
  HR, en de mutaties (in dienst, uit dienst, nieuw contract). Wat ontbreekt (een week die nog niet is goedgekeurd)
  staat erbij. De loonjournaalpost uit het pakket wordt een concept-journaalpost.
- **Koppeling met een boekhoudpakket** (`boekhoudpakket.py`, doctype Boekhoudkoppeling): relaties, rekeningschema met
  RGS-codes en boekingen per boekstuk als zip met CSV-bestanden; elke export gaat verder waar de vorige ophield.
- **Peppol** (`peppol.py`, doctype Peppolbericht): het Peppol-ID bij het bedrijf en de klant, een verkoopfactuur
  klaarzetten (vanzelf bij klanten die dat willen), versturen naar een toegangspunt en ontvangen facturen inlezen als
  concept-inkoopfactuur. Zonder toegangspunt blijft de factuur klaarstaan en zegt het scherm wat er ontbreekt.
- Menu: Meetpunten onder Vastgoed; Peppol, Boekhoudpakket en Loonaanlevering onder Administratie.
- Demo: `demo_meetpunten.maak`.

Nog niet, en waarom: **Digipoort** (een aangifte in XBRL is alleen te toetsen met een PKIoverheid-certificaat tegen
de proefomgeving); de rechtstreekse stekkers naar Exact, AFAS, Twinfield en een loonpakket (een ontwikkelaarsaccount
per pakket); een toegangspunt voor Peppol met zijn vertaler.

## 0.14.18 (17 december 2026): nog te doen, voorboeken, incasso en concern

Stap 10 en 11 van de routekaart.

- **Eén lijst nog te doen** (`nogtedoen.py`, `/desk/nog-te-doen`): wat op iemand wacht, uit alle onderdelen: wat in
  Frappe is toegewezen, weekstaten, verlof en declaraties om te beoordelen, de eigen weekstaat die nog open staat,
  wijzigingen die op een prijs of op akkoord wachten, actiepunten uit verslagen, werkbonnen, afwijkingen, maatregelen
  na een incident, voorwaarden bij een vergunning, telrondes, de bestellijst, boekingsvoorstellen, incassobatches,
  eigen certificaten en materieel dat gekeurd moet worden. Er wordt niets bewaard: het is de stand van nu, met het
  dringendste bovenaan. Een bron die een fout geeft, wordt overgeslagen.
- **De assistent boekt voor** (`voorboeken.py`): op de lijst met inkoopfacturen **Pdf-factuur laten lezen**: het
  taalmodel van de SuperCloud haalt leverancier, nummers, datums, regels en totalen uit de tekst van de pdf, en dat
  wordt een concept-inkoopfactuur met de pdf als bijlage. Op elke concept-inkoopfactuur **Boeking voorstellen**: per
  regel het project en de rekening, en de btw-code, uit de inkooporder, uit wat de leverancier eerder kreeg, en met
  een taalmodel ook uit de tekst van de factuur. Het model kiest alleen uit de lopende projecten, kostenrekeningen en
  btw-sjablonen die het krijgt aangereikt. Het voorstel staat boven de factuur tot iemand het overneemt of afwijst; de
  factuur blijft een concept. Zonder taalmodel werkt het voorstel uit de geschiedenis; een pdf lezen kan dan niet, en
  een scan zonder tekstlaag ook niet.
- **Incasso** (`incasso.py`, doctype Incassobatch): de machtiging staat bij de klant (kenmerk, datum, doorlopend of
  eenmalig, particulier of zakelijk, IBAN), de incassant-ID in de Bedrijfsinstellingen. Een batch verzamelt de
  openstaande facturen van klanten met een machtiging; **Bestand voor de bank maken** geeft pain.008.001.02 met de
  eerste, vervolg- en eenmalige incasso's in eigen blokken. Als de bank heeft geïnd, boekt de batch per factuur de
  betaling; een storno trekt die ene betaling in en de factuur kan in een volgende batch.
- **Concern** (`concern.py`, `/desk/concern`): **Concern inrichten** maakt voor elk bedrijf van de groep de interne
  klant en leverancier. Een geboekte verkoopfactuur aan een bedrijf uit de groep zet daar de inkoopfactuur klaar als
  concept (per bedrijf uit te zetten). Het scherm telt omzet, kosten, resultaat en balanstotalen van de bedrijven op,
  haalt eruit wat onderling is, en laat per paar bedrijven zien wat het ene heeft gefactureerd en het andere nog niet
  heeft geboekt. De jaarrekening van de groep blijft werk van de accountant, met het rapport van ERPNext.
- Het btw-nummer van een leverancier wordt vergeleken zonder punten en streepjes, zodat twee schrijfwijzen van
  hetzelfde nummer elkaar vinden.
- Demo: `demo_financien.maak` (machtigingen en een conceptbatch bij de installateur, boekingsvoorstellen,
  toewijzingen).

Nog niet: tekstherkenning op gescande facturen; een afgewezen incasso uit het bankafschrift (pain.002 of camt) vanzelf
verwerken; consolidatie met meerdere valuta's of minderheidsbelangen.

## 0.14.17 (16 december 2026): kopersbegeleiding, en wijzigingen met goedkeuring

Het ontwerp staat in `docs/kopersbegeleiding.md`. Logica in `kopers.py`.

- **Woningtype**, **Kopersoptie** en **Bouwnummer**: een project heeft woningtypen met een moedermodel (IFC) en een
  optielijst; een bouwnummer is een woning van één type met een koper. Opties hebben een prijs, een sluitingsdatum en
  een keuzegroep (van de drie keukens kiest de koper er één).
- **Werkscherm Kopersbegeleiding** (`/desk/kopers`): de bouwnummers van de wijk, en per bouwnummer de optielijst, de
  eigen wensen en het model in 3D. In het model wijs je een onderdeel aan (of kies je het uit de lijst) en zeg je
  hoeveel het verschuift; dat wordt een wens.
- **Wijziging**: alles wat van het moedermodel afwijkt, is eerst een voorstel. Concept, wacht op prijs, in
  goedkeuring, goedgekeurd; of afgewezen of vervallen. Onderweg verandert de inhoud niet meer.
- **Goedkeuringsregel**: per soort wijziging (optie, eigen wens, model van een andere partij) en eventueel per
  project: moet er eerst een prijs komen, en welke partijen geven akkoord. Zonder regel is een wijziging meteen
  definitief.
- **Akkoord**: elke partij tekent haar eigen regel, bij naam of namens; de koper in het klantenportaal. Verandert de
  prijs, dan begint het akkoord opnieuw.
- **Definitief**: het bedrag telt mee op het bouwnummer, en het model van het bouwnummer is het moedermodel met de
  goedgekeurde wijzigingen erop. Een goedgekeurd model van een leverancier wordt het model van het gebouw in Vastgoed.
- **Klantenportaal**: de koper ziet zijn woning, wat hij koos en wat het kost, en geeft akkoord.
- Nieuwe rol **Kopersbegeleider**. Het demonstratiebedrijf: `demo_kopers.maak`.

## 0.14.16 (16 december 2026): service en onderhoud, installatietechniek

Stap 9 van wat nog kwam. Logica in `service.py`.

- **Onderhoudscontract**: met een klant, voor een adres of gebouw. Per regel wat er terugkomt (een installatie, om
  de hoeveel maanden, en of de beurt een keuring is), de prijs per jaar, hoe er gefactureerd wordt, wat het contract
  dekt en binnen hoeveel uur er bij een storing iemand is.
- **Werkbon**: onderhoud, een storing, een inspectie of een installatie; met de monteur, de planning, de uren, het
  materiaal, de bevindingen en de handtekening van de klant.
- **Op de telefoon** (`/werkbon`): de monteur ziet zijn werkbonnen en wat nog van niemand is, gaat erheen en rondt
  af: bevindingen, uren (leeg: de tijd sinds hij begon), materiaal, de uitslag van de keuring en de handtekening.
- **Terugkerend onderhoud** (elke dag): een regel van een lopend contract die binnen dertig dagen aan de beurt is,
  krijgt een werkbon; na het afronden schuift de regel een termijn op.
- **Storing melden** bij de klant of de installatie: een werkbon met spoed; onder een lopend contract staat erbij
  wanneer er uiterlijk iemand moet zijn.
- **Keuring**: een werkbon met een keuringsoort en een uitslag wordt bij het afronden een `Keuring` van de installatie.
- **Materiaal uit de bus** wordt afgeboekt als het magazijn op de werkbon staat en Voorraad en magazijn aan staat.
- **Factureren**: een werkbon op een conceptfactuur (arbeid, voorrijkosten, materiaal; wat het contract dekt blijft
  eraf), en elke periode de contractprijs als conceptfactuur. Uurtarief en voorrijkosten uit de Bedrijfsinstellingen.
- **Installatietechniek**: een plek heeft een klant (`xyz_klant` op `Location`), en wat eronder hangt is van die
  klant. Op het gebouwelement het artikel en het product van de groothandel; merk en artikelnummer komen daaruit. Bij
  de klant staan zijn installaties, contracten en open werkbonnen.
- Het demonstratiebedrijf: `demo_service.maak`.

## 0.14.15 (10 december 2026): lokalisaties, en de laatste resten in het Engels

- **Land in de boom van mogelijkheden**: een onderdeel dat bij één land hoort, heeft `land` (nu alleen `NL`): de
  btw met aangifte en ICP, het rekeningschema met RGS, de auditfile, de G-rekening, onderaanneming (Wka),
  kwaliteitsborging (Wkb), vergunningen, cao's, verlof in uren, loon en de loonkoppeling. Zo'n onderdeel geldt, met
  alles eronder, alleen voor een bedrijf in dat land (het land van het bedrijf in ERPNext): bij een ander bedrijf
  staat het niet in het menu, is het niet aan te zetten en zegt `staat_aan` nee. Een bedrijf zonder land telt overal
  mee. Het scherm Mogelijkheden laat het land zien. `docs/lokalisaties.md` beschrijft wat gedeeld is en wat niet.
- **Engels**: de kopjes en de tellers op de snelkoppelingen van de werkruimte Bouwbedrijf volgen nu ook de taal van
  de gebruiker (`public/js/werkruimte.js`, `mogelijkheden.werkruimte`). *Vernieuwen* is *Refresh*.
- **`README.en.md`**: de README in het Engels.

## 0.14.14 (10 december 2026): materieel en handel

Stap 8 van wat nog kwam. Twee modules die per omgeving aan of uit kunnen.

- **Materieel** (module `materieel`, `materieel.py`): een `Materieel` per stuk met een eigen nummer, een
  `Materieelsoort` met keurtermijn en dagtarieven, en de `Materieeluitgifte`: van wanneer tot wanneer een stuk op een
  project, bij een medewerker of bij een klant was.
- **QR-sticker op materieel** (`codes.py`, soort `g`): scannen opent `/materieel/<naam>` op de telefoon. Daar staat
  wie het heeft, waar het is en hoe het met de keuring staat, met de knoppen *Ik neem het mee* en *Ik breng het terug*.
- **Keuring** op het stuk: de laatste keuring bepaalt de stand. Wat is afgekeurd of verlopen, wordt niet uitgegeven;
  de beheerder krijgt 30 en 7 dagen vooraf en op de dag zelf een melding.
- **Doorbelasten**: een uitgifte op een project kost werkdagen maal het dagtarief en telt in de projectbewaking als
  materieel. Verhuur aan een klant wordt een conceptfactuur.
- **Handel** (module `handel`, `handel.py`): op de verkooporder *Afhalen of bezorgen* met dagdeel en leverinstructie;
  het werkscherm **Balie** met wat er vandaag afgehaald en bezorgd wordt, klaarzetten en meegeven (de pakbon).
- **Zaagwerk op maat**: maat, stukken en sneden op de orderregel; de zaagkosten komen vanzelf op de order, en de
  **zaagstaat** is de lijst voor de zagerij. **Bezorgkosten** komen op een order die bezorgd wordt, tot het bedrag
  waarboven bezorgen gratis is. De artikelen en bedragen staan in de Bedrijfsinstellingen.
- **Prijslijsten per klantgroep** zijn die van ERPNext; de module zet vier klantgroepen met elk een prijslijst.
- Het demonstratiebedrijf: `demo_materieel.maak`.

## 0.14.13 (10 december 2026): verslagen bij elk document, en een verslag inspreken

- **Verslag bij elk document**: een `Vergaderverslag` hangt aan een project of, met *Gekoppeld aan*, aan een lead, een
  kans, een klant, een leverancier of welk document ook. Op het formulier van zo'n document staat de groep
  **Verslagen** met wat erbij hoort; in de tijdlijn staat dat er een verslag is gemaakt. Nieuwe soort
  *Gespreksverslag*; verkoop mag verslagen maken.
- **Verslag inspreken** (`spraak.py`, `public/js/gespreksverslag.js`): de browser neemt de microfoon op en stuurt de
  opname in stukken naar de spraakdienst van de SuperCloud; de tekst verschijnt terwijl je praat. **Maak verslag**
  laat het taalmodel (bij voorkeur Amazon Ergo) er een verslag van maken: titel, samenvatting, besproken punten,
  afspraken, deelnemers en actiepunten. De ingesproken tekst blijft erbij als transcriptie.
- Buiten de SuperCloud, of als het model niet antwoordt, wordt de getypte of ingesproken tekst zelf het verslag.

## 0.14.12 (10 december 2026): het magazijn bestelt, ontvangt en telt

Stap 7 van wat nog kwam; de stappen 2 tot en met 5 van `docs/voorraad-en-magazijn.md`. Nieuwe module `magazijn.py`,
naast `voorraad.py`.

- **Aanvragen** vanuit de scanner: een aanvraag van ERPNext, die het besteladvies meetelt.
- **Besteladvies**: per artikel en magazijn wat er ligt, onderweg is en per week uit gaat (acht weken terug); het
  voorstel is vier weken verbruik of het minimum, op hele verpakkingen van het laatst gekochte product.
- **Bestellijst** (`Bestelregel`): regels opsparen, en per leverancier één inkooporder (concept, of meteen geboekt).
  Een open aanvraag van de bouw hangt aan de order.
- **Levering** in de scanner: scan één product, de open bestelling komt vanzelf; afvinken maakt de ontvangst.
- **Telronde** (`Telronde`, `Telregel`): een regel per artikel dat er ligt, meerdere mensen tellen tegelijk in de
  scanner, goedkeuren boekt de verschillen als voorraadtelling. **Teladvies** zegt wat aan de beurt is; een **partij
  zonder prijs** krijgt een prijs van de beheerder.
- **Verplaatsen** tussen magazijnen in de scanner.
- **Zonder bereik**: wat gepakt, teruggelegd of geteld is, blijft op de telefoon staan en gaat weg zodra er weer
  verbinding is.
- **Verbruik tegen budget**: wat een project uit het magazijn pakt, per artikelgroep, naast het materiaalbudget van
  de projectbewaking. De projectbewaking telt dit verbruik nu mee als materiaal.
- **Prijslijst van een leverancier** inlezen (csv of Excel) bij de leverancier: eerst op proef, daarna echt; wat niet
  bekend is, wordt gemeld en alleen op verzoek aangemaakt.
- Het werkscherm Voorraad en magazijn heeft de tabbladen Bestellen, Tellen en Projecten.
- Het demonstratiebedrijf: `demo_bestellen.maak`.

## 0.14.11 (10 december 2026): uren en weekstaat

Stap 6 van wat nog kwam.

- **Weekstaat**: één week van één medewerker, per regel een project en een activiteit met de uren van maandag tot en
  met zondag. Ernaast wat het rooster van het arbeidscontract vraagt, het goedgekeurde verlof en de vrije dagen; het
  verschil laat zien of de week klopt.
- **Indienen en beoordelen**: de medewerker dient in, de leidinggevende (zonder leidinggevende personeelszaken) keurt
  goed of af met een reden. Goedkeuren zet de uren in een ingediende urenstaat van ERPNext: de projectkosten, de
  projectbewaking en de opbouw van verlof per gewerkt uur rekenen daar al mee. Heropenen annuleert die urenstaat,
  zolang er niets van gefactureerd is. Een medewerker ziet zijn eigen weken en die van wie aan hem rapporteert.
- **Doorbelasten**: een regel met het vinkje gaat als factureerbaar uur de urenstaat in, tegen het tarief van de
  activiteit. Op het project staat wat er open staat; **Uren doorbelasten** zet het op een conceptfactuur, één regel
  per activiteit.
- **Kilometers en onkosten** staan op de week en gaan mee met indienen, goedkeuren en afkeuren. Ze komen uit de
  Kilometerregistratie en de Onkosten; op een site die de kilometers in de reisaanvraag van de maand boekt (instelling
  `km-via-reisaanvraag`) uit die ritten, en declaraties van Frappe HR tellen mee. Een rit zonder bedrag rekent het
  zelf uit met het tarief van de instelling `km-tarief`; een retour telt dubbel.
- **Klaarzetten**: per bedrijf *Niet automatisch*, *Elke week* of *Alleen als ingepland* (Bedrijfsinstellingen →
  Werktijden en planning), per medewerker af te wijken (`xyz_weekstaat`). Bij *Elke week* krijgt een nuluren- of
  oproepcontract alleen een week als hij is ingepland: een planitem van het scherm van Z, een dienst van Frappe HR of
  een toegewezen taak met een datum in die week. De week begint met de regels uit de planning, anders met die van de
  vorige week. De planner doet het elke dag; **Weken klaarzetten** op de lijst doet het met de hand.
- **Herinnering** op maandag aan wie over de week ervoor niets indiende, alleen in een bedrijf dat de weekstaat
  gebruikt.
- Het demonstratiebedrijf: `demo_uren.maak`.

## 0.14.10 (10 december 2026): projectbewaking en onderaanneming

Stap 5 van wat nog kwam.

- **Projectbewaking**: de stand van een project op een peildatum. Per kostensoort het budget, wat er werkelijk is
  uitgegeven (uren tegen kostprijs, inkoopfacturen naar hun grootboekrekening), wat besteld en nog niet gefactureerd
  is, en wat er nog bij komt. Daaruit de prognose einde werk, de afwijking en het verwachte resultaat. Een nieuwe stand
  neemt het budget van de vorige over; een vastgestelde stand verandert niet meer. Concepten tellen mee.
- **Onderaanneming** (Wet ketenaansprakelijkheid): op de leverancier het vinkje Onderaannemer, het
  loonheffingennummer en de verklaring betalingsgedrag (drie maanden geldig). `onderaanneming.dossier` zegt wat er
  ontbreekt; het formulier toont het bovenaan, een inkoopfactuur van een onderaannemer met een gat in het dossier
  krijgt een waarschuwing, en de administratie krijgt een melding voordat een verklaring verloopt.
- **Mandagenregister**: per project, onderaannemer en week wie er werkte, met BSN (afgeschermd), het gecontroleerde
  identiteitsbewijs en de uren.
- Het demonstratiebedrijf: `demo_bewaking.maak`.

## 0.14.9 (10 december 2026): handboek op het intranet

Stap 4 van wat nog kwam.

- **Handboekpagina**: titel, hoofdstuk, tekst en eventueel een bijlage; van één bedrijf of voor de hele groep. Alleen
  wat gepubliceerd is, staat op het intranet, per hoofdstuk en in de gekozen volgorde.
- **Lezen verplicht**: de medewerker bevestigt op de pagina dat hij haar gelezen heeft; op de voorpagina staat wat hij
  nog moet lezen. Met **Nieuwe versie** bevestigt iedereen opnieuw; **Wie las nog niet** geeft HR de namen.
- `/intranet/h/<pagina>`; in het menu Bouwbedrijf bij Handboek.
- Het demonstratiebedrijf: `demo_handboek.maak` (twaalf pagina's, van de groep en van de bedrijven).

## 0.14.8 (10 december 2026): keuringen en inspecties

Stap 3 van wat nog kwam. Hoort bij Vastgoed en beheer en volgt dat onderdeel, ook per bedrijf.

- **Keuring** van een installatie of element: soort, datum, uitslag, rapport en de datum tot wanneer hij geldt. Die
  volgt uit de soort. Een nieuwere keuring van dezelfde soort vervangt de vorige.
- **Keuringsoort** met dertien gangbare soorten op een omgeving die er nog geen heeft (stookinstallatie, elektra,
  brandmeldinstallatie, blusmiddelen, noodverlichting, lift, legionella en meer), elk met zijn norm en zijn termijn.
- **Conditiemeting** volgens NEN 2767: een keuring met een score van 1 tot 6; de laatste score komt op het element.
- **Het element** toont de stand (de slechtste van zijn keuringen) en wanneer de eerstvolgende uiterlijk moet; het
  formulier meldt bovenaan wat verlopen of afgekeurd is. De sticker met de QR-code opent dat formulier.
- Meldingen 60, 30 en 7 dagen vooraf en op de dag zelf, aan wie het onderhoud beheert.
- Het demonstratiebedrijf: `demo_keuringen.maak`.

## 0.14.7 (10 december 2026): kwaliteit en veiligheid

Stap 2 van wat nog kwam (`docs/routekaart.md`). Een nieuwe module, standaard aan; een bedrijf in een groep kan haar
voor zichzelf uitzetten en legt dan niets vast.

- **Werkplekinspectie.** Een ronde langs elf vaste punten, elk met een oordeel. Wat niet in orde is, wordt een taak in
  het project. Afronden kan pas als elk punt een oordeel heeft.
- **Incident.** Ongeval met of zonder verzuim, bijna-ongeval, gevaarlijke situatie, milieu of schade. Iedere
  medewerker mag melden; de maatregelen worden taken, en een taak die klaar is zet de maatregel op gereed. Bij een
  ernstig ongeval herinnert het formulier aan de melding bij de Arbeidsinspectie.
- **Certificaat.** Wat iemand mag (VCA, BHV, heftruck en tien andere soorten als stamgegevens), met de einddatum uit
  de soort. De status schuift elke dag mee; HR en de medewerker krijgen 60, 30 en 7 dagen vooraf en op de dag zelf een
  melding. `veiligheid.mag_werken(medewerker, soort)` zegt of iemand het certificaat nu heeft.
- In het menu Bouwbedrijf onder Veiligheid, en bij het project onder de verbindingen.
- Het demonstratiebedrijf: `demo_veiligheid.maak`.

## 0.14.6 (10 december 2026): de app volgt de taal van ERPNext

De app is in het Nederlands geschreven en was alleen in het Nederlands te lezen. Staat ERPNext (of de gebruiker) op
Engels, dan is de app nu Engels; op Nederlands blijft alles zoals het was.

- **Engelse vertaling** van alle teksten van de app (`translations/en.csv`, bijna 2000 regels): schermen, meldingen,
  de doctypes met hun velden en keuzes, de eigen velden op de doctypes van ERPNext, het menu, de rapporten, de boom
  van mogelijkheden en de modules.
- **De boom en de modules** gingen niet door de vertaling; nu wel.
- **De scanner van het magazijn** had vaste teksten; hij krijgt de vertaling nu mee van de pagina.
- `vertaling.py` verzamelt alle teksten; de test faalt als er een tekst bij komt zonder vertaling of met andere
  invulplekken. Een brontekst die bij Frappe of ERPNext zelf een Engels woord is (Post, Agenda), blijft onvertaald:
  anders verandert dat woord ook daar.
- Niet vertaald: gegevens. De stamgegevens van de modules, het demonstratiebedrijf en de teksten in pdf's blijven
  Nederlands.

## 0.14.5 (10 december 2026): codes en etiketten

De eerste van de onderdelen die in de boom nog op "komt" stonden; de volgorde van de rest staat in
`docs/routekaart.md` (Wat nog komt, in volgorde).

- **QR-code op een magazijn of vak.** Een sticker met het adres `/c/m/<magazijn>`. De scanner herkent hem en weet
  waar je staat; met de camera van de telefoon opent hij de scanner in dat magazijn.
- **QR-code op een installatie of ruimte.** Scannen opent het gebouwelement of de plek (`/c/e/...`, `/c/r/...`).
- **Etiketten afdrukken** (`/etiketten`): een vel A4 met 21 stickers van 63,5 bij 38,1 mm, per soort. Ook voor
  artikelen zonder streepjescode: de sticker draagt de artikelcode, die de scanner al kende.
- Knop **QR-sticker** op het magazijn, het gebouwelement en de plek (ook voor alles wat eronder hangt).
- Er komt geen veld bij: de code is de naam van het document. Na hernoemen druk je een nieuwe sticker af.

## 0.14.4 (10 december 2026): mogelijkheden per bedrijf

Een omgeving is vaak een groep: een holding met dochters. Tot nu toe stond alles voor alle bedrijven tegelijk aan of
uit; alleen het magazijn had een vinkje per bedrijf.

- **Per bedrijf aan of uit.** Het scherm Mogelijkheden heeft een keuze voor het bedrijf. Bij een bedrijf zet een
  beheerder elk onderdeel uit dat het niet gebruikt, ook wat altijd aan staat; wat eronder hangt, volgt. Een holding
  houdt zo een paar onderdelen over. Er gaat niets weg: stamgegevens zijn van de hele omgeving.
- **De groep ziet het verschil.** Bij Hele groep staat bij een onderdeel dat niet overal aan staat bij welke bedrijven
  het aan staat. Een module voor de hele omgeving aan- of uitzetten doe je daar.
- `mogelijkheden.staat_aan(pad, bedrijf)` en `overzicht(bedrijf)` geven de stand bij één bedrijf; de keuze staat in de
  Bedrijfsinstellingen (`mogelijkheden_uit`).
- **Het menu volgt het bedrijf.** Het menu en het overzicht Bouwbedrijf tonen alleen wat het bedrijf van de gebruiker
  aan heeft (zijn standaardbedrijf in de Sessie-standaarden). De boom zegt per onderdeel welke menuregels erbij horen
  (`menu`). Alleen het menu: de rechten blijven zoals ze zijn, en de menu's van ERPNext zelf veranderen niet.
- **Verkoop en Inkoop** staan als onderdeel in de boom, zodat een holding ze uit kan zetten.
- **Het demonstratiebedrijf** laat het zien: elk van de zeven bedrijven gebruikt zijn eigen deel
  (`demo_mogelijkheden.maak`).

## 0.14.3 (10 december 2026): migreren op een omgeving met Y en Z

De eerste echte omgeving met Y en Z strandde bij `migrate` op twee punten die de proefinstallatie niet liet zien.

- **De velden van Z gaan eerder van het bedrijf af.** Dat gebeurde na de migratie, maar de fixtures lopen daarvóór:
  bewaart een app daar een eigen veld op Company, dan werkt Frappe de tabel bij en past er geen kolom meer bij
  ("Row size too large"). De omzetting loopt nu ook als patch, na de doctypes en vóór de fixtures.
- **Een half geïnstalleerde Frappe HR wordt afgemaakt.** Op zo'n omgeving was `install-app hrms` om dezelfde reden
  gestrand: de app stond ingeschreven, zijn velden en kolommen niet. Het profiel faalde daardoor op een onbekende
  kolom. Ontbreekt er een kolom van Frappe HR, dan loopt zijn installatiestap alsnog (`personeel.maak_hr_af`).

## 0.14.2 (8 december 2026): installeren op een omgeving met Y en Z

Een proefinstallatie op een schone site met de oude Y-Next en Z-Next (zoals een bestaande omgeving) bracht vier
fouten aan het licht. Na deze versie lopen `install-app openaec_bouw` en `migrate` daar zonder fouten door.

- **Hernoemen buiten de ontwikkelmodus.** De doctypes van Y kregen hun nieuwe naam alleen op een site in de
  ontwikkelmodus; na een installatie loopt de omzetting niet als patch. Ze zet de vlag nu zelf.
- **Eerst ruimte op het bedrijf.** Een site met de velden van Z heeft op Company geen plaats voor een kolom erbij
  ("Row size too large"). De velden van Z gaan nu als eerste naar Bedrijfsinstellingen, vóór er iets bij komt, ook na
  een installatie. (Frappe HR liep er al eerder op vast; Z-Next maakt daarvoor zelf ruimte, zie de README van Z-Next.)
- **Velden weghalen zonder de wachtrij te vullen.** Het weghalen van honderden oude velden zette per veld een
  achtergrondtaak in de rij; dat gaat nu rechtstreeks.
- **Een dynamische koppeling hernoemt mee.** Het veld dat de soort noemt, kreeg een nieuwe naam terwijl de koppeling
  nog naar de oude wees.
- De omzetting van de velden van Z loopt nu ook na een installatie, niet alleen na een migratie.
- `README.md` herschreven naar de huidige stand en een `CLAUDE.md` voor wie op een nieuwe plek begint.

## 0.14.1 (7 december 2026): koppelingen op het model

- **`koppeling.py`**: wat een koppeling met een ander pakket aanlevert, komt op de standaardplek van ERPNext. E-mail en
  telefoon van een relatie worden een contact, het IBAN een bankrekening, het werkadres een adres bij het project
  (`xyz_adres`), de categorie een projecttype en de vestiging een `Branch`. Aan te roepen uit een Server Script
  (`frappe.call`), zodat een klantmodule het model niet hoeft te kennen. Een tweede keer maakt niets dubbel; wat iemand
  zelf in ERPNext koos, blijft staan.
- De synchronisatie met de bouwadministratie in Z gebruikt deze functies in plaats van de velden die in 0.14.0 zijn
  omgezet.

## 0.14.0 (4 december 2026): de laag van XYZ, Y en Z op één model

Ontwerp: `docs/y-en-z-in-xyz.md` (De laag van XYZ). Fase 1: alleen lokaal gebouwd en getest, niet uitgerold.

- **Eén laag op ERPNext.** ERPNext en Frappe HR eronder zoals ze zijn; wat XYZ toevoegt, is een eigen doctype of een
  veld met het voorvoegsel `xyz_`. Ook de velden van X zonder voorvoegsel (`kvk_nummer`, `rgs_code`, `btw_code`,
  `g_bedrag`, `bsn`, de vastgoedvelden op Location) en die van Y (`custom_…`) heten nu `xyz_…`. `laag.py` zet een
  bestaande omgeving om bij de migratie: hernoemen met de kolom, zonder te kopiëren.
- **Native waar het kan.** De referentie van de klant op de factuur is `po_no`, het bedrijf van een postvak
  `company`; de huisstijl van de e-mailhandtekening staat in Bedrijfsinstellingen.
- **Z op het model** (`z_naar_model.py`): van de 370 velden van Z gaan er 109 naar het standaardveld of een record van
  ERPNext (projecttype, voortgang, vestiging, adres, contactpersoon, bankrekening, betaalvoorwaarde, tarieven per
  uursoort, werkpatroon), naar een veld van X of Y, of naar Bedrijfsinstellingen; 168 komen in de laag
  (`data/velden_z.json`). Wat nog blijft: de klantmodules (Bouw7, Exact, Basecone, Power BI, de map in Dropbox) en de
  velden op de eigen doctypes van Z, die in 0.15 meeverhuizen.
- **De velden van het scherm van Y** staan in `scherm_y.VELDEN`; `y_next` zet geen velden meer. `data/laag.json` geeft
  alle velden per onderdeel, voor de publicatieroute van Y.
- Een verkoopfactuur bij een project krijgt de referentie van de klant in `po_no`.

## 0.13.1 (4 december 2026): borging in het veld

- **De kwaliteitsborger beoordeelt via de link**: akkoord of afkeur per uitgevoerd moment, zonder account; afkeur wordt
  een afwijking van de borger; elk oordeel in het logboek. De link is te maken voor lezen of beoordelen.
- **Herstellink voor de onderaannemer**: eenmalig, zonder account, met foto of pdf als bewijs; de afwijking gaat naar
  hersteld.
- **Op de telefoon** (scherm van Y): `veld_momenten` en `leg_vast` voor foto, meting en opmerking met tijd en plek;
  een foto wordt ook een bouwfoto van het project.
- **Borging in 3D**: een eigen pagina die het model kleurt naar de stand per bouwdeel, met de momenten bij een klik;
  vormen uit IFCX en IFC. Koppelen per woning als het model de woning in de naam heeft.
- Demo: het model met blokvormen voor alle twaalf woningen, een link voor de borger die mag beoordelen, en een
  herstellink bij de open afwijking.

## 0.13.0 (4 december 2026): kwaliteitsborging (Wkb)

Ontwerp en onderzoek: `docs/y-en-z-in-xyz.md` (Kwaliteitsborging). Fase 1: alleen lokaal gebouwd en getest, niet
uitgerold.

- **Borgingsplan** per project met de Wkb-check (gevolgklasse 1, nieuwbouw), de controle op een volledige bouwmelding,
  het toegelaten instrument, risicobeoordeling (kans, gevolg, klasse, aspect van het Bbl), steekproef van
  referentiewoningen en de stand tot en met "klaar voor de gereedmelding".
- **Bibliotheek** voor woningbouw: veertien risico's met hun borgingsmomenten, per referentiewoning, met stoppunten.
- **Borgingsmoment** met verplicht bewijs: waarnemingen (foto, meting, document, verklaring) met tijd, plek en wie;
  het akkoord van de kwaliteitsborger.
- **Afwijking** met herstel en bewijs, heropenen, akkoord van de borger en zijn meldplicht aan het bevoegd gezag.
- **Taken en meldingen** voor momenten en afwijkingen.
- **Dossiers**: dossier bevoegd gezag (art. 2.21 Bbl, d tot en met i) en consumentendossier (art. 7:757a BW) als
  checklist, samengesteld als HTML en als zip met genummerde mappen.
- **Leeslink** voor de kwaliteitsborger (`/borging/<sleutel>`), zonder account, met een vervaldatum.
- **Het model**: bouwdelen uit IFC of IFCX aan de momenten (GlobalId), en de stand als IFCX-laag `oxyz::borging`.
- **Module Kwaliteitsborging (Wkb)** (standaard aan), in de boom en de zijbalk; demo `demo_borging.maak`.

## 0.12.0 (4 december 2026): Y op het model, vergaderverslagen

Ontwerp: `docs/y-en-z-in-xyz.md` (Y op het model; Vergaderverslagen). Fase 1: alleen gebouwd en getest op de lokale
ontwikkelbench, niet uitgerold. Hoort bij de versie van Y-Next zonder eigen doctypes (Y-app-ERPNext, branch
`feat/model-in-xyz`).

- **De doctypes van Y in het model**, zonder het voorvoegsel Y: Instelling, Onkosten, Onkostensoort,
  Kilometerregistratie, Vergaderverslag, Chatbericht, Agenda Koppeling, Agenda Deellink, Office Opslag, Flexplek,
  Flexplekboeking, Flexplek Persoon, Brainstorm Idee, Brainstorm Label, Brainstorm Punt, Ecosysteemapp en
  Ecosysteemapp Lid. De oude en nieuwe namen staan in `scherm_y.NAMEN`.
- **Overzetten zonder kopiëren**: de patch `y_naar_het_model` hernoemt op een site met Y elk doctype (tabel en
  verwijzingen) en telt de rijen voor en na. Ook na `install-app` op een site waar Y al stond.
- **Rechten van het berichtenarchief** (Chatbericht: alleen afzender en ontvanger) in het model; de stamgegevens van
  het scherm (onkostensoorten, kilometertarief) zet XYZ na elke migratie, zonder wat de beheerder veranderde te raken.
- **Vergaderverslag** (in de zijbalk, bij de verbindingen van een project): soort, status (concept of vastgesteld),
  volgnummer en vorig verslag, datum en tijd, locatie en vergaderlink, voorzitter en notulist, agenda en verslag.
  **Deelnemers** intern en extern, **actiepunten** intern (een medewerker) of extern (een partij) met een termijn.
- **Actiepunten worden taken** in het project (intern toegewezen aan de actiehouder, extern bewaakt door de notulist);
  een afgeronde taak zet het punt op gereed. **Open punten overnemen** zet de open punten van het vorige verslag in
  het nieuwe, met dezelfde taak. De vergadering staat in de agenda met de vergaderlink.
- **Het scherm van Y** toont dezelfde verslagen: wat Y schrijft, komt in de tabellen, en andersom.
- **Opname en transcriptie** bij het verslag, als voorbereiding op de transcriptie met Open Speech Studio.
- **Demonstratiebedrijf** (`demo_vergaderingen.maak`): bouwvergaderingen per lopend werk met doorschuivende punten,
  een ontwerpoverleg bij het adviesbureau en een werkoverleg per bedrijf; één verslag uit een transcriptie.
- **Boom van mogelijkheden**: Vergaderverslagen in de tak Projecten.

## 0.11.0 (3 december 2026): vergunningen

Ontwerp: `docs/y-en-z-in-xyz.md` (Vergunningen: een nieuw object). De eerste versie van fase 1 van de samenvoeging van
Y en Z in XYZ: alleen gebouwd en getest op de lokale ontwikkelbench, niet uitgerold.

- **Vergunning** (in de zijbalk, en bij de verbindingen van een project): soort, project, plek uit Vastgoed,
  aanvrager of opdrachtgever, bevoegd gezag, het nummer van het Omgevingsloket en het zaaknummer, de status, leges
  met de factuur, notities en bijlagen.
- **De uiterste beslisdatum** wordt berekend: regulier 8 weken vanaf de ontvangst (eenmaal 6 weken te verlengen),
  uitgebreid 26 weken, plus de dagen dat de termijn was opgeschort. Wie de datum van het bevoegd gezag anders kent,
  vult hem zelf in. Het formulier en de lijst tonen hoe lang het nog duurt en wanneer de termijn verstreken is.
- **Wkb**: bij een soort met een kwaliteitsborger de borger, het borgingsplan, de bouwmelding uiterlijk 4 weken voor
  de start en de gereedmelding uiterlijk 2 weken voor de ingebruikname.
- **Voorwaarden uit het besluit** met een termijn en wie het doet; **Taken maken** zet ze als taken in het project.
  Een taak die klaar is, zet de voorwaarde op gereed.
- **Termijnen in de agenda**: elke termijn een afspraak voor de verantwoordelijke, die meeschuift als de termijn
  verandert en weggaat na het besluit. **Meldingen** twee weken, een week en een dag vooraf, op de dag zelf, en als de
  beslistermijn verstreken is zonder besluit.
- **De module Vergunningen** (standaard aan) zet veertien soorten als stamgegevens: omgevingsvergunning
  bouwactiviteit, bouwmelding en gereedmelding Wkb, omgevingsplanactiviteit (ook buitenplans), rijksmonument,
  milieu, sloopmelding, kap, uitrit, watervergunning, ontheffing, melding activiteit en anders.
- **Demonstratiebedrijf** (`demo_vergunningen.maak`): de aannemer met vergunningen in elke stand bij zijn lopende
  werken, en het adviesbureau met een buitenplanse aanvraag voor een opdrachtgever.
- **Boom van mogelijkheden**: Vergunningen in de tak Projecten.

Nog niet: het scherm van Y (komt met 0.12, als Y op het model gaat), vergunningen in de planning van Z, op de kaart
van Vastgoed en in het klantenportaal.

## 0.10.0 (3 december 2026): intranet per bedrijf en huisstijl

Ontwerp: `docs/website-portaal-intranet.md` (website per bedrijf met het klantenportaal en het intranet eronder, en
zelf een variant of een eigen app bouwen). Dit is stap 1.

- **Intranet op `/intranet`.** Nieuws, collega's, kalender, wat voor jou klaarstaat (verlofsaldo in uren, open taken)
  en snelkoppelingen. Een medewerker ziet het intranet van het bedrijf waar hij in dienst is; HR, de beheerder en wie
  de rol **Intranet alle bedrijven** heeft, zien elk intranet en kiezen bovenaan. Een klant uit het portaal komt er
  niet in.
- **Nieuws** (`Intranetbericht`, in de zijbalk): een bericht hoort bij één bedrijf of is voor de hele groep, heeft
  een begindatum en naar keuze een einddatum, en kan bovenaan worden vastgezet. Alleen gepubliceerde berichten staan
  op het intranet. De tekst wordt schoongemaakt voor hij op de pagina komt.
- **Collega's**: naam, functie, afdeling, zakelijke mail en telefoon, met zoeken. Van een verjaardag staat alleen de
  dag; geboortejaar, privémail en adres komen niet op de pagina.
- **Huisstijl per bedrijf.** In de Bedrijfsinstellingen, tabblad Huisstijl en intranet: logo, kleur, een
  welkomsttekst en eigen snelkoppelingen. Logo en kleur gelden ook op het klantenportaal van dat bedrijf.
- **Demonstratiebedrijf** (`demo_intranet.maak`): elk van de zeven bedrijven een eigen kleur, een welkomsttekst en
  verzonnen nieuws, met berichten van de holding voor de hele groep.
- **Boom van mogelijkheden**: een nieuwe tak Website en portalen, met het klantenportaal, het intranet, de huisstijl
  en wat nog komt (website per bedrijf, eigen variant uit de Git-server, eigen app).

## 0.9.0 (3 december 2026): voorraad en magazijn, stap 1, en de boom van mogelijkheden

**Mogelijkheden** (`/desk/mogelijkheden`, bovenaan in de zijbalk). XYZ wordt een grote app; dit scherm is de kaart
ervan. Alles wat de app kan staat in takken (Bedrijf en inrichting, Projecten, Financiën, Personeel, Voorraad en
inkoop, Klanten, Vastgoed en beheer, Communicatie, Documenten en modellen, AI, Codes en etiketten, Rapportage), en een
onderdeel kan zelf weer onderdelen hebben. Per onderdeel staat of het aan staat, uit staat, niet op deze omgeving
staat, of nog komt (met de versie of de stap). Een beheerder zet modules hier aan en uit; zoeken en kiezen op Aan,
Uit en Komt nog. De boom staat in `openaec_bouw/mogelijkheden.json`: een onderdeel is een module van de app, zit er
altijd in, komt uit een andere app op de omgeving (Y-Next, Storage, CRM, de assistent), of is gepland. Bij een
onderdeel dat per bedrijf aan of uit kan, staat bij welke bedrijven het aan staat. Een nieuw onderdeel van de app
krijgt een regel in dit bestand; de test bewaakt dat elke module in de boom hangt. `mogelijkheden.staat_aan(pad)`
vraagt het vanuit code.

**Voorraad en magazijn, stap 1.**

Ontwerp: `docs/voorraad-en-magazijn.md`. Een module die een omgeving zelf aanzet (ERPNext → Voorraad → Overzicht
magazijnen, of `profiel.zet_module`); uit verandert er niets.

- **Per bedrijf aan of uit.** In de Bedrijfsinstellingen, tabblad Voorraad, staat of een bedrijf voorraad bijhoudt.
  Een aannemer met een werf en containers wel; het ingenieursbureau of de holding in dezelfde groep niet. Alleen de
  magazijnen van bedrijven die voorraad bijhouden staan in de scanner en in het werkscherm, en alleen hun projecten
  krijgen een magazijn op de bouwplaats. Het werkscherm toont de bedrijven en zet het aan of uit. Op een omgeving
  met één bedrijf gaat het vanzelf aan met de module.

- **Artikel en product.** Op het artikel (`Item`) staat de voorraad. Een **Voorraadproduct** is wat je koopt en
  scant: productnaam, merk, verpakking met het aantal erin, EAN-code, leverancier en laatste prijs. Een artikel heeft
  meerdere producten; de code komt ook als streepjescode op het artikel.
- **De scanner** op `/magazijn`: een pagina die zich als app op de telefoon laat zetten. Kies waar je staat en voor
  welk project, scan de verpakking (of typ de code), kies het aantal en pak of leg terug. Eén doos van 200 boekt 200;
  los tellen kan ook. De voorraad en het project worden meteen bijgewerkt (`Stock Entry`, uitgifte of ontvangst).
  De camera leest codes met wat de browser heeft, en met ZXing waar die dat niet kan (Safari op de iPhone).
- **Te veel gepakt houdt niemand tegen.** Ligt er volgens de voorraad te weinig, dan blijft de mutatie als concept
  staan met een melding, en ziet kantoor haar onder "De scanner kon dit niet boeken".
- **Onbekende code:** verder scannen, of het product aanmaken bij een bestaand of een nieuw artikel.
- **Magazijn op de bouwplaats.** Op het project de knop Magazijn → Magazijn op de bouwplaats maken: een magazijn
  dat bij het project hoort, naar keuze gevuld uit een **Standaardvoorraad** (een lijst artikelen met aantallen) en
  een magazijn om uit te vullen. De verplaatsing staat klaar als concept, of wordt meteen geboekt.
- **Werkscherm Voorraad en magazijn** (`/desk/magazijn`): de waarde van de voorraad, per magazijn hoeveel artikelen
  er liggen en wat ze waard zijn, wat er in een magazijn ligt, en wat op kantoor wacht. Een bedrijf zonder
  voorraadrekening wordt genoemd: daar valt niets te boeken.
- **Demonstratiebedrijf** (`demo_magazijn.maak`): de aannemer en de houthandel houden voorraad bij, de andere
  bedrijven niet. De aannemer krijgt een werf, 29 artikelen met 31 producten (verzonnen merken, codes uit de reeks
  29), twee standaardvoorraden, en op zijn vier grootste lopende werken een container met dertig werkdagen verbruik.
  Alles concept; met `boek=1` wordt het in volgorde geboekt en ligt de voorraad er echt.
- **Rol Magazijnmedewerker**, zonder bureaublad: wie alleen scant, ziet alleen de scanner.
- ZXing 0.21.3 (MIT) staat in de app (`public/js/lib`).

Nog niet: aanvragen, besteladvies, bestellijst en leveringen (stap 2); telronde, ongewaardeerde partij en rechten per
project (stap 3); verbruik tegen budget, werken zonder bereik en verplaatsen (stap 4). De grijpvoorraad (pakken
zonder boeking) komt met de telronde. De scanner werkt alleen met verbinding.

## 0.8.1 (30 november 2026): vastgoed en beheer, stap 2: kaart en 3D

- **Werkscherm Vastgoed** (`/desk/vastgoed`, in het menu Vastgoed → Kaart en 3D): de kaart van Nederland (PDOK) met
  de locaties, te kleuren naar energielabel, conditie of eigendom. Klikken op een locatie toont haar gebouwen in 3D
  op de luchtfoto, tussen de panden uit 3D BAG. Klikken op een gebouw gaat erin: per bouwlaag, bouwlagen uit elkaar,
  ruimten gekleurd naar functie, zone of gewenste temperatuur. Klikken op een ruimte en dan op een ding toont de
  gegevens uit ERPNext ernaast. De route in de adresbalk volgt mee, dus terug in de browser werkt.
- **Vormen uit het IFC-model** (`ifc_vorm.py`, eigen code zonder afhankelijkheden): uitgetrokken profielen,
  vlakkenmodellen en herhaalde vormen, met kleur en doorzicht uit het model. Geen volledige geometriekern: gaten,
  bogen en gebogen vlakken worden niet getekend, en het scherm zegt hoeveel onderdelen ontbreken.
- **Toon in 3D** op een plek en **Toon in het model** op een gebouwelement springen naar het ding in het werkscherm.
- **Demonstratiebedrijf:** de gebouwen staan nu op een kavel (gedraaid naar de straat), niet meer op een
  willekeurig punt: op Hessenpoort op een open kavel, elders op de plek van een bestaand bedrijfspand.
- three.js 0.170 (MIT) staat in de app (`public/js/lib`); de kaart gebruikt Leaflet uit Frappe.

Nog niet: percelen op de kaart, de viewer van de werkplek voor zware modellen, en alles wat live is (stap 3).

## 0.8.0 (28 november 2026): vastgoed en beheer, stap 1

Ontwerp: `docs/vastgoed-en-beheer.md`; de normen achter de velden: `docs/vastgoed-normen.md`.

- **De boom van plekken** in `Location`: portefeuille, locatie, perceel, gebouw, bouwlaag en ruimte, met velden voor
  adres en eigendom, kadaster, BAG en WOZ, gebruiksfunctie (BBL), energielabel, asbest, de vier oppervlakten van
  NEN 2580 (BVO, NVO, VVO, GO) met meetdatum, peil, ruimtefunctie, zone en conditie (NEN 2767).
- **Gebouwelement:** nieuw doctype voor de dingen in een gebouw (lamp, radiator, warmtepomp, sensor, lift), met
  NL/SfB, merk, type, serienummer, leverancier, installatiedatum, garantie, levensduur, vervangingswaarde en conditie,
  en elke eigenschap uit het model als regel. Geen `Asset`: dat is in ERPNext het register van vaste activa; een
  element kan er wel naar verwijzen.
- **IFC inlezen** (knop op een locatie of gebouw): leest IFC 2x3 en IFC 4 zonder afhankelijkheden. Plekken en
  elementen worden herkend aan hun `GlobalId`; wat in ERPNext is ingevuld blijft staan, wat uit het model verdwijnt
  wordt "niet meer in het model". Merk, serienummer, garantie, levensduur, NL/SfB, zone en ligging (ook RD) komen
  uit het model. Een groot model gaat naar de achtergrond.
- **In het menu Bouwbedrijf:** Vastgoed → Plekken en Elementen.
- **Demonstratiebedrijf:** vier locaties met zes gebouwen, elk met een eigen IFC-model (`demo_vastgoed`).

## 0.7.0 (27 november 2026): klantenportaal, stap 1

Standaard in elke omgeving met OpenAEC Bouw. Ontwerp: `docs/klantenportaal.md`.

- **Verborgen link** `/portaal/l/<sleutel>`: de klant bekijkt zijn project zonder account. Alleen de hash van de
  sleutel wordt bewaard; de link heeft een einddatum en kan ingetrokken worden (Portaallink).
- **Inloggen** met Apple, Microsoft of Google via de inlog van de SuperCloud: `/portaal` (mijn projecten) en
  `/portaal/p/<project>`. Toegang per project en e-mailadres (Portaaltoegang, rol koper, opdrachtgever of
  hoofdgebruiker); "Uitnodigen" maakt de klant gast van de omgeving (telt niet in het abonnement).
- **Wat de klant ziet:** voortgang, mijlpalen (taken met "zichtbaar voor de klant"), gedeelde bouwfoto's (Bouwfoto,
  ook als het bestand privé is) en, na inloggen, het gesprek met het bedrijf (Portaalbericht). Het bedrijf krijgt
  een melding; de klant een mail met alleen een link naar het portaal.
- **Op het project:** knoppen Zien als de klant, Verborgen link maken, Klant toegang geven en Foto toevoegen.
- **Portaallogboek:** elke inzage, link en elk bericht.

## 0.6.0 (27 november 2026): personeel in uren, cao's, en het bedrijf leeg

Frappe HR hoort er nu altijd bij (vereiste app). Ontwerp: `docs/personeel-cao-verlof.md`.

- **Bedrijfsinstellingen:** nieuw doctype, één per bedrijf, met tabbladen voor facturen, inkoop en offertes,
  projecten, tarieven en toeslagen, werktijden en planning, en documenten. Elk bedrijf krijgt het meteen, met een
  werkweek van vijf dagen van acht uur.
- **Het bedrijf leeg:** de 93 velden van Z op het bedrijf gaan bij de eerstvolgende migratie naar
  Bedrijfsinstellingen; de KvK naar het KvK-nummer van het bedrijf, het IBAN naar een bankrekening, het adres naar een
  adresrecord, de vervaltijd naar de standaardbetaalvoorwaarde. Lukt een van die vier niet, dan staat de waarde als
  opmerking op het bedrijf. Daarna gaan de velden en kolommen weg: van 114 naar 79 tekstkolommen. Er paste nog maar
  één tekstveld bij, dus de volgende versie van ERPNext of Frappe HR had de installatie laten vastlopen
  ("Row size too large").
- **Cao's met looptijd:** doctypes Cao en Cao-periode (per werknemersgroep: geldig van en tot, normuren, verlofrechten
  in uren met vervalregel, welke feestdagen vrij zijn, collectieve dagen, loonafspraken). Wat op een datum geldt,
  volgt uit de datum. Twee maanden voor het einde zonder opvolger komt er een melding; stilzwijgend verlengen maakt
  zelf de volgende periode. Als concept geladen: Bouw & Infra (bouwplaats en uta), Technisch Installatiebedrijf,
  Afbouw, Houthandel en Architectenbureaus, nog na te lopen tegen de cao-teksten.
- **Arbeidscontract:** soort (onbepaalde en bepaalde tijd, nul-uren, min-max, oproep, stage, BBL, inhuur), van en tot,
  uren, werkpatroon per weekdag met week A en B, cao en werknemersgroep. Controleert overlap, waarschuwt bij de
  ketenregeling en de aanzegplicht, en zet het huidige contract en de cao op de medewerker.
- **Verlof in uren:** verlofboekingen (startsaldo, opbouw, opname, verval, uitbetaling, correctie). Opbouw achteraf
  op de laatste dag van de maand, naar rato van contract en dagen, in stukken als contract of cao midden in de maand
  wisselt; bij nul-uren en oproep per gewerkt uur. Verval per opbouwjaar, oudste eerst. De verlofaanvraag stelt de
  uren voor uit het werkpatroon zonder vrije dagen en toetst het saldo in uren; voor soorten in uren slaat hij de
  controles in dagen van Frappe over. Rapport **Verlofsaldo**.
- **Bedrijfskalender:** de vrije dagen van een bedrijf per jaar en cao-groep, uitgerekend uit de cao (ook Goede
  Vrijdag en Bevrijdingsdag eens per vijf jaar); vaststellen maakt de feestdagenlijst van Frappe HR en wijst die toe.
  Op 1 oktober komt de kalender van het volgende jaar als concept klaar.
- **BSN** op de medewerker, alleen zichtbaar voor HR.

Nog niet: de schermen van Y op het saldo in uren, en de rest van de velden van Z op de medewerker
(`docs/velden-harmonisatie.md`, hoofdstuk Personeel).

## 0.5.0 (25 november 2026): fundament voor een groep, en het demonstratiebedrijf

- **Btw-aangifte als document:** nieuw doctype, één per bedrijf per tijdvak. Als concept ververst het de rubrieken
  (desgewenst met conceptfacturen erbij); indienen zet de cijfers vast en kan pas als er in het tijdvak geen concepten
  meer staan. **Journaalpost maken** boekt de btw-rekeningen leeg naar Btw-afdracht.
- **Groep met dochters:** een bedrijf dat onder een moeder met het Nederlandse schema wordt aangemaakt, krijgt van
  ERPNext het schema van de moeder; `neem_schema_over` zet de RGS-codes, de standaardrekeningen en de btw-sjablonen
  erbij.
- **Herstel:** op een omgeving met Frappe HR liep de eerstvolgende opslag vast na "Nederlands rekeningschema zetten",
  omdat een declaratiesoort nog naar een rekening van het oude schema wees.
- **Onderhanden werk als document:** nieuw doctype, één stand per bedrijf per peildatum met een regel per lopend
  project: kosten, gefactureerde termijnen, voortgang, verwacht en genomen resultaat. Het resultaat naar voortgang of
  bij oplevering; een verwacht verlies altijd meteen. **Journaalpost maken** boekt de mutatie naar de balans. Nieuw
  veld **Aanneemsom** op het project en de rekening 8090 Mutatie onderhanden projecten.
- **Hout:** keurmerk op het artikel, en land en gebied van herkomst op de partij.
- **Demonstratiebedrijf** (`openaec_bouw.demo.maak`): een verzonnen bouwgroep met zeven bedrijven en drie jaar
  administratie, alles als concept: voorraad met partijen en grijpvoorraad bij de houthandel, een register van vaste
  activa, onderhanden werk per kwartaal, en vaste gezichten met een lijn van afdelingshoofd tot directeur. Zie
  `docs/demonstratiebedrijf.md`, `docs/openaec-bouw-fundament.md` en `docs/houtherkomst-en-werkstromen.md`.
- De status van een nog niet ingediend document heet in het Nederlands weer Concept (Frappe maakte er Droogte van).

Nog niet: het boeken van het demonstratiebedrijf, de zorgvuldigheidsverklaring voor hout, en de werkstromen.

## 0.4.0 (25 november 2026): Nederlandse administratie, tweede deel

- **Bankafschrift inlezen (CAMT.053):** knop op de lijst met banktransacties. Elke regel wordt een banktransactie op
  de bankrekening met hetzelfde IBAN; een regel die er al staat, komt er niet nog eens bij.
- **Afletteren waar het zeker is:** staat het factuurnummer in de omschrijving en klopt het bedrag met wat openstaat,
  dan wordt de betaling geboekt en gekoppeld. De rest blijft open voor het afstemscherm van ERPNext, waar ook de eigen
  afletterregels gelden. Met **Open regels afletteren** probeer je het later opnieuw.
- **SEPA-betaalbestand (pain.001.001.09):** vink inkoopfacturen aan en kies **Acties → SEPA-betaalbestand**. Het
  kenmerk van elke overboeking is het factuurnummer, zodat het afschrift de betaling daarna vanzelf aflettert. Een
  factuur komt niet ongemerkt twee keer in een bestand.
- **G-rekening:** bij de leverancier het IBAN van de G-rekening en het afgesproken percentage; de inkoopfactuur krijgt
  het G-bedrag en het betaalbestand splitst de betaling. Bij het bedrijf de eigen G-rekening; een verkoopfactuur met
  een G-bedrag wordt in twee delen afgeletterd (bank en G-rekening).
- **UBL (NLCIUS) uit en in:** knop **Nederland → UBL downloaden** op een geboekte verkoopfactuur (ook creditnota's),
  en **UBL-factuur inlezen** op de lijst met inkoopfacturen: dat maakt een concept met het bestand als bijlage.
- Nieuw veld **KvK-nummer** op het bedrijf (staat op de UBL-factuur).

Nog niet: versturen en ontvangen over Peppol; meer dan één btw-tarief op één UBL-factuur; incasso (pain.008). Het
betaalbestand en de UBL zijn niet bij een bank of tegen de officiële validatie van NLCIUS aangeboden.

## 0.3.0 (24 november 2026): Nederlandse administratie, eerste deel

- **Eigen rekeningschema:** `Nederland - OpenAEC Bouw (RGS)`, een compact Nederlands schema voor een bouwbedrijf
  (onderhanden projecten, G-rekening, onderaanneming, btw-rekeningen), met de standaardrekeningen van het bedrijf erbij.
  Een nieuwe Nederlandse omgeving krijgt het vanzelf; op een bestaand bedrijf zonder boekingen zet je het met de knop
  **Nederland → Nederlands rekeningschema zetten** op het bedrijf. Een bedrijf waar al op geboekt is, houdt zijn schema.
- **RGS-code per rekening** (veld op de grootboekrekening). Rapporten en de auditfile lezen die code, niet de naam.
  Bestaande rekeningen krijgen een voorstel op rekeningtype; wat al ingevuld is, blijft staan.
- **Btw-code per btw-sjabloon**, die de rubriek van de aangifte bepaalt. Nieuw: btw binnen en buiten de EU.
- **Btw-aangifte** nu ook met rubriek 3a, 3b, 4a en 4b, en een rapport **Opgaaf ICP** per btw-nummer.
- **Auditfile (XAF 3.2)** van een boekjaar: knop **Nederland → Auditfile (XAF)** op het bedrijf.
- Herstel: na een mislukte poging onthield de cache dat een module aan stond terwijl de database dat niet wist.

Nog niet: de RGS-codes en het schema zijn niet door een boekhouder nagelopen, en de auditfile is niet tegen het
officiële XSD gevalideerd of in een accountantspakket ingelezen.

## 0.2.3 (24 november 2026)

- **Herstel:** het moduleprofiel van het rustige menu wordt rechtstreeks aangemaakt. Via Frappe bleef na een mislukte
  poging een slot op het profiel staan, waar elke volgende migratie op vastliep.

## 0.2.2 (24 november 2026)

- **Herstel:** het rustige menu liep op de modelomgeving nog steeds vast, nu op het DocShare van de gebruiker. De
  lader schrijft het moduleprofiel nu rechtstreeks bij de gebruiker en slaat de gebruiker zelf niet meer op.

## 0.2.1 (23 november 2026)

- **Herstel:** het rustige menu liep op de modelomgeving vast als een gebruiker tijdens de uitrol door een andere
  aanvraag was gewijzigd; daardoor werd het hele profiel van 0.2.0 niet toegepast. De lader leest de gebruiker nu met
  een slot.
- Routekaart: Y-Next en Z-Next gaan samen op in XYZ.

## 0.2.0 (november 2026)

- **Startscherm Bouwbedrijf:** een eigen tegel op het startscherm, met een werkruimte (tegels voor projecten, offertes,
  opdrachten, facturen, uren, taken, klanten en leveranciers) en een zijbalk in het Nederlands.
- **Module Rustig menu:** haalt productie, voorraad, activa, kwaliteit, support, website en de bouwstenen voor
  ontwikkelaars uit de navigatie. Per gebruiker terug te zetten; de gegevens en rechten blijven.
- **Rapport Btw-aangifte:** de rubrieken 1a, 1b, 1c, 1e, 2a en 5a tot en met 5c over een tijdvak. Buitenland (rubriek 3
  en 4) nog niet.
- **Btw 21%** erbij; met het Nederlandse rekeningschema boeken de btw-sjablonen op de rekeningen van dat schema
  (af te dragen en te vorderen, hoog, laag, overig en verlegd).
- **Module Personeel en loon (begin):** Nederlandse looncomponenten, verlofsoorten, dienstverbanden en
  declaratiesoorten voor Frappe HR. Nog geen loonberekening of loonaangifte.
- **Lader:** een module kan apps vereisen (`vereist`) en wacht dan tot die er zijn; een nieuwe standaardmodule gaat
  ook op bestaande omgevingen aan, maar een module die de klant uitzette blijft uit.

## 0.1.0 (november 2026)

- De lader en de modules Basis, Projecten, Ontwerp en engineering, en Uitvoering.
