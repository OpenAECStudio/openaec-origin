# Vastgoed en beheer: van de kaart van Nederland tot de lamp in een ruimte

Stand 30 november 2026. Stap 1 en 2 zijn gebouwd (0.8.0 en 0.8.1); de rest is ontwerp. Een standaardmodule van XYZ, **Vastgoed en beheer**: alles wat een
bedrijf aan plekken, gebouwen en installaties heeft, in ERPNext vastgelegd en op een kaart te zien. Op de kaart van
Nederland zie je de locaties, je klikt op een locatie en ziet de gebouwen in 3D, je gaat een gebouw in, een verdieping,
een ruimte, en ziet daar de verlichting, de installatie en hoe warm het is.

Het is de beheerkant (FM) van wat de BIM Suite aan de ontwerpkant doet. Hetzelfde geldt voor een bedrijf dat zijn eigen
panden beheert (de eigen vestigingen) als voor een installateur of beheerder die het voor zijn klanten doet.

De normen en regels waar dit op steunt (NEN 2580, NEN 2767, NEN 2660, NL/SfB, BIM basis ILS, BAG en Kadaster, de
keuringen en de plicht tot gebouwautomatisering) staan in `docs/vastgoed-normen.md`.

## De grens tussen ERPNext en IFC

De regel: **ERPNext is de bron van alles wat je over een ding weet; IFC is de bron van waar het staat en hoe het
eruitziet.** Zo veel en zo gedetailleerd mogelijk in ERPNext.

| | In ERPNext | In het IFC-model |
|---|---|---|
| **Wat** | Naam, soort, codering (NL-SfB), merk, type, serienummer, leverancier, installatiedatum, garantie, levensduur, conditie (NEN 2767), onderhoud en keuringen, kosten, eigenaar, contract, documenten, storingen, meetpunten | Alleen wat het model nodig heeft om het ding te tekenen en te vinden |
| **Waar** | De plek in de boom: locatie, perceel, gebouw, bouwlaag, ruimte; adres, kadastraal perceel, BAG-pand, oppervlakten volgens NEN 2580 | Geometrie, plaatsing, de ruimtelijke indeling zoals ontworpen |
| **Hoe ze elkaar vinden** | Het `GlobalId` uit IFC op elk record, plus het model (Docs-bestand en versie) waar het uit komt | Het `GlobalId` zelf; bij uitvoer naar IFC een propertyset `Pset_OpenAEC_Beheer` met wat ERPNext weet |
| **Wie het wijzigt** | De beheerder, de monteur, de boekhouding; de geschiedenis blijft | De ontwerper of modelleur, bij een verbouwing een nieuwe versie |

Gevolgen:

- Een nieuw of verbouwd model **lezen** maakt of werkt records bij op `GlobalId`; wat er in ERPNext over het ding staat
  blijft. Een element dat uit het model verdwijnt wordt niet weggegooid maar "niet meer in het model" (gesloopt,
  vervangen), met de datum.
- Een ding zonder model (een losse brandblusser, een gebouw waar geen IFC van is) bestaat gewoon in ERPNext. Het model is
  een aanvulling, geen voorwaarde.
- **Live meetwaarden** (temperatuur, lamp aan of uit, energie) horen in geen van beide: ze komen uit het gebouwbeheer
  (GBS) of losse sensoren, staan in een tijdreeks naast ERPNext, en ERPNext kent het **meetpunt** met de laatste waarde
  en de grenzen. Zie *Live gegevens*.

## De boom

De plekken staan in `Location` van ERPNext (een boom, met coördinaten en een kaartvlak). De dingen staan in een eigen
doctype, **Gebouwelement**. Dat is geen `Asset`: een `Asset` in ERPNext is een regel in het register van vaste activa,
met een aanschafwaarde en afschrijving, en staat op de balans. Een lamp in een gehuurd pand hoort daar niet. Een
element dat wél op de balans staat (de eigen warmtepomp, het gebouw zelf) verwijst naar zijn `Asset`. Zo volgt de
indeling ook NEN 2660: een plek en een ding zijn verschillende soorten dingen, elk met een eigen boom.

| Niveau | In ERPNext | IFC | Wat XYZ erbij vastlegt |
|---|---|---|---|
| **Portefeuille** of vestiging | `Location` (groep), gekoppeld aan `Branch` en `Company` | – | Bedrijf, vestiging, kostenplaats |
| **Locatie** (terrein, complex) | `Location` met kaartvlak | `IfcSite` | Adres, coördinaten (WGS 84 en RD), eigendom of huur, contract |
| **Perceel** | `Location` | `IfcSite` (deel) | Kadastrale gemeente, sectie, nummer, oppervlakte, grens uit PDOK; bestemming |
| **Gebouw** | `Location`; in eigendom ook een `Asset` (het gebouw als bezit, met afschrijving) | `IfcBuilding` | BAG-pand en verblijfsobjecten, WOZ, bouwjaar, gebruiksfunctie (BBL), BVO, NVO, VVO en GO (NEN 2580), energielabel, monument, asbest, conditie, het model |
| **Bouwlaag** | `Location` | `IfcBuildingStorey` | Peil, oppervlakte |
| **Ruimte** | `Location` | `IfcSpace`, zone uit `IfcZone` | Ruimtenummer, functie, zone, NEN 2580-oppervlakten, hoogte, bezetting, gewenste temperatuur, conditie |
| **Element en installatie** | `Gebouwelement`, met een verwijzing naar een `Asset` als het op de balans staat | `IfcElement`, vooral `IfcDistributionElement` (verlichting, ketel, warmtepomp, luchtbehandeling, sensor) | NL/SfB, merk, type, artikelnummer, serienummer, leverancier, installatiedatum, garantie, levensduur, vervangingswaarde, conditie (NEN 2767), en elke eigenschap uit het model als regel |
| **Meetpunt** | `Meetpunt` (nieuw) bij een asset of ruimte | `IfcSensor` (als het in het model staat) | Grootheid en eenheid, bron (GBS, sensor, meter), adres in de bron, laatste waarde, grenzen, melding bij overschrijding |

De velden van een plek komen als vaste velden op `Location` (zoals de andere velden van XYZ), niet in een eigen
doctype per niveau; het veld Soort zegt welk niveau het is. Omdat een naam in `Location` maar één keer mag voorkomen,
heet een bouwlaag of ruimte voluit ("Kantoor Hessenpoort - 0.03 Spreekkamer") en staat de korte naam in een eigen veld.

**IFC lezen.** Op een locatie of gebouw: de knop *IFC inlezen*. De lezer (`openaec_bouw/ifc.py`, eigen code, geen
afhankelijkheid) leest IFC 2x3 en IFC 4: de ruimtelijke boom, de elementen met hun type, eigenschappen, hoeveelheden,
NL/SfB-code en zone, het adres en de ligging (breedte en lengte, of RD via `IfcMapConversion`). De schil van het
gebouw (wanden, vloeren, daken, kolommen) wordt standaard niet als element aangemaakt; dat kan wel, met een vinkje.

## Wat je ziet

Een werkscherm in XYZ, **Vastgoed**, voor wie de module heeft:

1. **De kaart.** De achtergrondkaart van PDOK (BRT), de locaties van het bedrijf als punten of vlakken, gekleurd naar
   wat je wilt zien: open storingen, keuringen die verlopen, energielabel, temperatuur buiten de grenzen. Filters op
   bedrijf, vestiging en soort.
2. **De locatie.** Inzoomen: percelen (kadaster) en de gebouwen in 3D. Eigen gebouwen uit het IFC-model; de omgeving
   uit 3D BAG als grijze blokken, zodat je ziet waar het staat. Ernaast de kaart van de locatie in ERPNext.
3. **Het gebouw.** Klikken op een gebouw opent het model in de viewer. Verdiepingen los te zetten, door de gevel heen.
   Ernaast de gegevens: BAG, oppervlakten, label, contracten, onderhoudsplanning.
4. **De ruimte.** Een verdieping of ruimte kiezen: de ruimten gekleurd naar temperatuur, bezetting of functie. In de
   ruimte de elementen: lampen, radiatoren, sensoren, met hun kaart uit ERPNext.
5. **Het ding.** Klikken op een lamp of de warmtepomp: merk, type, serienummer, laatste keuring, open storingen, het
   onderhoud, de documenten, en de live waarde (aan, uit, temperatuur, vermogen) met een lijn van de laatste dagen.
   Vanuit hier een storing melden of een werkbon maken (module Service en onderhoud).

Het omgekeerde werkt ook: vanuit een asset of storing in ERPNext "Toon in het model" opent de viewer op dat ding.

**Wat er staat (0.8.1).** Het werkscherm `/desk/vastgoed` doet de kaart (1), de locatie in 3D op de luchtfoto met de
panden uit 3D BAG eromheen (2), het gebouw per bouwlaag (3), de ruimten gekleurd naar functie, zone of gewenste
temperatuur (4) en de kaart van een ding uit ERPNext (5), en "Toon in 3D" vanaf een plek of element. De vormen komen
uit het IFC-model zelf, met een eigen eenvoudige lezer (`ifc_vorm.py`): blokken, uitgetrokken profielen en
vlakkenmodellen, geen gaten, bogen of gebogen vlakken. Kleuren op de kaart naar storingen, keuringen en temperatuur,
de live waarde bij een ding en een storing melden wachten op stap 3 tot en met 5. De kaart en de luchtfoto haalt de
browser bij PDOK; de panden van 3D BAG haalt de server op (en bewaart ze een week).

Voor zware of ingewikkelde modellen blijft het doel de viewer die de werkplek al heeft (het model uit Docs of Speckle
van de omgeving); de kaart en de 3D BAG-omgeving zijn nieuw. De BIM Suite rekent al met RD-coördinaten en vraagt PDOK om percelen en gebouwen
(`bim-gis`); dat gebruiken we ook hier, zodat een model op de goede plek op de kaart staat.

## Live gegevens

| Onderdeel | Hoe |
|---|---|
| **Bron** | Een koppeling per bron: het GBS (BACnet of Modbus, via een kleine gateway op locatie), KNX, of de cloud-API van een fabrikant (warmtepomp, slimme meter). Eerst één bron werkend, de rest volgt |
| **Opslag** | Een tijdreeks per meetpunt, naast ERPNext, op de server van de omgeving. Niet in de database van ERPNext: duizenden waarden per uur per gebouw maken die zwaar |
| **In ERPNext** | Het `Meetpunt`: bij welk ding of welke ruimte, de laatste waarde en het tijdstip, de grenzen. Overschrijding wordt een melding en eventueel een storing |
| **In het scherm** | Kleuren per ruimte, de waarde bij het ding, een lijn van de laatste dagen |
| **Schakelen** | Lezen eerst. Iets aan- of uitzetten vanuit XYZ pas later en alleen met een uitdrukkelijke keuze per meetpunt |

## In de demo

Bij het demonstratiebedrijf (`docs/demonstratiebedrijf.md`) heeft de groep zijn eigen vastgoed: vier locaties met zes
gebouwen, 58 ruimten en 538 installaties. Verzonnen, maar elk gebouw staat op een kavel van een bestaand bedrijventerrein (op Hessenpoort een open kavel, elders
de plek van een bestaand bedrijfspand van ongeveer dezelfde maat); de adressen, de
kadastrale nummers en de merken zijn verzonnen, en alles is gehuurd (zo staat er geen gebouw op de balans).

| Locatie | Van | Gebouwen |
|---|---|---|
| Hoofdkantoor Zwolle | Holding, Bouw, Materieel | Kantoor Hessenpoort (twee bouwlagen, kantine, serverruimte, lift, warmtepomp, zonnepanelen) en de Materieelloods |
| Vestiging Zwolle Installatietechniek | Installatietechniek | Bedrijfspand Voorst: kantoor, werkplaats en magazijn |
| Vestiging Deventer | Installatietechniek, Advies | Bedrijfspand Bergweide: beneden installatie, boven het adviesbureau |
| Houtwerf Kampen | Hout, Sonderingen | Loods en zagerij, en het werfkantoor |

`openaec_bouw.demo_vastgoed.maak` (draait mee met `demo.maak`) schrijft per gebouw een IFC 4-model en leest dat in met
dezelfde lezer als de knop. De modellen zijn eenvoudig (blokken) maar geldig: ze zijn met IfcOpenShell gecontroleerd
(geen schemafouten, elke vorm tekenbaar), staan op hun plek in RD en bevatten ruimten met nummer, functie en zone, de
schil, en de installaties met type, merk, serienummer, garantie, levensduur en NL/SfB-code. Daarna zet de demo erbij wat
alleen het beheer weet: conditie, leverancier, vervangingswaarde, huur en energielabel. Meetpunten en meetwaarden
(de gesimuleerde week met een ruimte die te warm wordt) komen in stap 3.

## Wat er nog niet is (na stap 2)

- **De 3D-weergave is eenvoudig.** Ze tekent wat de eigen lezer uit het model haalt; een model met veel gebogen of
  uitgesneden vormen komt er onvolledig uit (het scherm zegt hoeveel onderdelen ontbreken). Percelen staan nog niet
  op de kaart.
- **Het model komt als bestand bij het gebouw**, nog niet uit Docs of Speckle van de omgeving.
- **Een groot model** (boven 5 MB) wordt op de achtergrond gelezen. De lezer is eigen code in Python en is getest op de
  demomodellen, niet op een groot model uit de praktijk.
- **Oppervlakten uit het model zijn geen meting** volgens NEN 2580; ze staan er als "uit het model, niet gemeten".
- **Keuringen, inspecties, MJOP en meetpunten** zijn ontwerp (stap 3 tot en met 5).

## Stappen

| Stap | Wat |
|---|---|
| 1 | **Gebouwd (0.8.0).** De boom en de velden op `Location`, het doctype Gebouwelement; IFC lezen naar ERPNext op `GlobalId` (locaties, gebouwen, bouwlagen, ruimten, installatie-elementen); het demovastgoed met zes gebouwen |
| 2 | **Gebouwd (0.8.1).** Het werkscherm Vastgoed: kaart, locatie in 3D met luchtfoto en 3D BAG, gebouw per bouwlaag, ruimte, de kaart van een ding. Nog niet: percelen op de kaart, de viewer van de werkplek voor zware modellen |
| 3 | Meetpunten en de tijdreeks, met gesimuleerde waarden in de demo; kleuren per ruimte |
| 4 | Een echte bron (eerst één GBS of één fabrikant), meldingen bij overschrijding |
| 5 | Keuringen met vervaldatum (de lijst in `docs/vastgoed-normen.md`), inspecties volgens NEN 2767 met gebreken (ernst, omvang, intensiteit) op de telefoon, meerjarenonderhoudsplan uit levensduur en conditie, terugschrijven naar IFC (`Pset_OpenAEC_Beheer`), onderhoud en storingen vanuit het model |

## Open vragen

- Waar de tijdreeks staat: een kleine eigen dienst per server, of een bestaande (TimescaleDB, InfluxDB).
- Welke bron eerst: een GBS bij een klant, of een fabrikant met een open API.
