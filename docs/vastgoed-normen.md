# Normen en regels achter Vastgoed en beheer

Stand 28 november 2026. Welke normen en regels er gelden voor het vastleggen en beheren van vastgoed, en wat ze voor
de gegevens in XYZ betekenen. Hoort bij `docs/vastgoed-en-beheer.md`.

**Hoe dit tot stand kwam.** De normteksten zelf (NEN, ISO) zijn betaald en zijn niet ingezien; dit overzicht steunt op
openbare bronnen (overheid, normbeheerders, handboeken) en op algemene vakkennis. De kolom **Zeker?** zegt hoe hard
een regel is: *bron* = in een openbare bron nagelezen, *vakkennis* = algemeen bekend maar hier niet tegen de tekst
gecontroleerd, *nalopen* = moet een vakman of de normtekst bevestigen voor we erop bouwen. Lijsten uit een norm
(gebreken, elementen) nemen we niet over in de app zonder dat het recht daarop geregeld is.

## 1. Wat is het en waar ligt het

| Norm of register | Waar het over gaat | Wat het in XYZ wordt | Zeker? |
|---|---|---|---|
| **BAG** (Basisregistratie Adressen en Gebouwen) | Pand, verblijfsobject en nummeraanduiding, elk met een eigen identificatie van 16 cijfers; bouwjaar, gebruiksdoel, oppervlakte | Velden BAG-pand en BAG-verblijfsobjecten op het gebouw; later ophalen bij PDOK | vakkennis |
| **BRK** (Kadaster) | Perceel: kadastrale gemeente, sectie, perceelnummer, grootte; rechten (eigendom, erfpacht, opstal) | Het niveau Perceel met die velden; het veld Eigendom op locatie en gebouw | vakkennis |
| **WOZ** | Objectnummer en waarde per peildatum | Velden WOZ-objectnummer, waarde en peildatum op het gebouw | vakkennis |
| **NEN 3610** (basismodel geo-informatie) | Hoe geo-objecten en hun identificatie worden vastgelegd; de basis onder BAG, BGT en IMKAD | We bewaren de identificaties van de registers ongewijzigd; coördinaten in WGS 84 én RD (EPSG:28992) | bron (bestaat en is in 2023 herzien), inhoud vakkennis |
| **NEN 2660-1 en -2:2022** (ordeningsregels gebouwde omgeving) | Het denkraam: fysieke objecten en ruimtelijke gebieden zijn verschillende dingen, elk met een eigen boom van delen; informatie over een ding is weer iets anders dan het ding | Precies onze indeling: `Location` = ruimtelijk (locatie, gebouw, bouwlaag, ruimte), Gebouwelement = fysiek (lamp, ketel), en het model en de documenten zijn informatie daarover | bron (norm en openbaar model op w3id.org/nen2660); de namen van de klassen nalopen |
| **BBL** (Besluit bouwwerken leefomgeving) | Gebruiksfuncties van een gebouw: wonen, bijeenkomst, cel, gezondheidszorg, industrie, kantoor, logies, onderwijs, sport, winkel, overige | De keuzelijst Gebruiksfunctie op het gebouw en de ruimte | vakkennis |

## 2. Oppervlakten en inhoud

| Norm | Waar het over gaat | Wat het in XYZ wordt | Zeker? |
|---|---|---|---|
| **NEN 2580:2007 + C1:2008** | Oppervlakten en inhouden van gebouwen: bruto vloeroppervlak (BVO), netto vloeroppervlak (NVO), verhuurbaar vloeroppervlak (VVO), gebruiksoppervlakte (GO), bruto en netto inhoud; met de meetregels | Op gebouw, bouwlaag en ruimte vier aparte velden (BVO, NVO, VVO, GO) en de bruto inhoud, plus de datum en de versie van de norm waarmee gemeten is. Nooit één veld "oppervlakte": de vier getallen verschillen tot tientallen procenten | bron (de regelgeving wijst deze versie aan); of er een nieuwere uitgave is: nalopen |
| **BBL** | De gebruiksoppervlakte uit de regelgeving volgt NEN 2580 | GO is het getal voor vergunning, BAG en energielabel | bron |
| Meetcertificaat | Een verhuurder of koper vraagt vaak een meetrapport NEN 2580 | Het rapport als document bij het gebouw | vakkennis |

Uit IFC lezen we wat het model geeft (`Qto_SpaceBaseQuantities`, `Qto_BuildingBaseQuantities`), maar dat zijn
modeloppervlakten. Ze vullen de velden alleen als die leeg zijn; een gemeten waarde in ERPNext wint altijd.

## 3. Het model: IFC en de afspraken eromheen

| Norm of afspraak | Waar het over gaat | Wat het in XYZ wordt | Zeker? |
|---|---|---|---|
| **NEN-EN-ISO 16739-1** (IFC) | Het open formaat voor het model; `GlobalId` per ding; `IfcSite`, `IfcBuilding`, `IfcBuildingStorey`, `IfcSpace`, `IfcZone`, elementen en hun eigenschappen | De lezer leest IFC 2x3 en IFC 4; koppeling op `GlobalId` | vakkennis |
| **BIM basis ILS** | De Nederlandse basisafspraken voor een IFC-model: ruimten als `IfcSpace` met functie, zones als `IfcZone`, bouwlagen eenduidig genummerd, elk object een NL/SfB-code van vier cijfers, het model op de juiste plek | We lezen juist die dingen: ruimte met nummer en functie, zone, NL/SfB-code uit de classificatie, de ligging | bron |
| **NL/SfB** (elementenmethode) | De indeling van bouwdelen en installaties in Nederland (21 buitenwanden, 56 warmteopwekking, 63 verlichting…) | Het veld NL/SfB op elk element, uit `IfcClassificationReference`; hierop filter en groepeer je | vakkennis |
| Standaard-eigenschappen van IFC | `Pset_ManufacturerTypeInformation` (merk, model), `Pset_ManufacturerOccurrence` (serienummer), `Pset_Warranty`, `Pset_ServiceLife`, `Pset_Condition`, `Pset_SpaceCommon`, `Pset_BuildingCommon` | Worden bij het lezen de velden merk, type, serienummer, garantie, levensduur en conditie; alle andere eigenschappen blijven als regel bij het ding bewaard | vakkennis |
| **NEN-EN-ISO 19650** (deel 1–3) | Informatiebeheer met BIM; deel 3 gaat over de beheerfase: wie levert welke informatie, wanneer, aan het beheer | Het model is een levering met een versie; XYZ is het beheerbestand (asset information model) | vakkennis |
| **COBie** | De internationale lijst van wat het beheer van een gebouw wil weten per ruimte, type en ding (serienummer, installatiedatum, garantie, levensduur, vervangingswaarde) | De velden op het Gebouwelement volgen die lijst; een uitvoer naar COBie kan later | vakkennis |
| **RVB BIM-specificatie** (Rijksvastgoedbedrijf) | Wat het Rijk van een model eist, onder meer ruimten volgens NEN 2580 | Goed voorbeeld van een strenge opdrachtgever; toetsen hoort in Open Requirements Studio | bron (bestaat), inhoud nalopen |

## 4. Conditie en onderhoud

| Norm | Waar het over gaat | Wat het in XYZ wordt | Zeker? |
|---|---|---|---|
| **NEN 2767-1:2019** (conditiemeting) | De technische staat van een bouwdeel als conditiescore **1 (nieuwbouw) tot 6 (zeer slecht)**. De score volgt uit de gebreken: per gebrek de **ernst** (gering, serieus, ernstig), de **omvang** (aandeel van het bouwdeel) en de **intensiteit** (begin-, gevorderd of eindstadium). Scores tellen op naar element en gebouw. Score 3 geldt in de praktijk als "voldoende" | Velden Conditie (1–6) en datum op element, ruimte en gebouw (stap 1). De inspectie zelf, met gebreken, ernst, omvang en intensiteit en het uitrekenen van de score, is stap 5 | bron (schaal en de drie kenmerken); de tabellen waarmee de score volgt: nalopen in de norm |
| **NEN 2767**, decompositie | De indeling waarop je inspecteert: beheerobject → element → bouwdeel → materiaal. De lijsten met elementen en gebreken horen bij de norm | Ons Gebouwelement is het element of bouwdeel; NL/SfB ordent ze. De gebrekenlijst van de norm nemen we pas op als het recht daarop geregeld is | bron |
| Meerjarenonderhoudsplan (MJOP) | Geen norm maar vaste praktijk: per element de cyclus, de kosten en het jaar, meestal 10 tot 25 jaar vooruit, gevoed door de conditiemeting | Stap 5: uit levensduur, installatiedatum, conditie en vervangingswaarde per element; velden daarvoor staan er nu al | vakkennis |
| **NEN-ISO 15686** (levensduurplanning) | Hoe je de te verwachten levensduur van een bouwdeel bepaalt | Veld Levensduur in jaren en het berekende jaar van vervanging | vakkennis |
| **NEN 2699** (investerings- en exploitatiekosten van vastgoed) | De vaste indeling van kosten van een gebouw, van grond en bouw tot energie, onderhoud en schoonmaak | Later: de kostensoorten van vastgoed op de rekeningen van het schema, zodat kosten per m² vergelijkbaar zijn | nalopen |
| **NEN-ISO 55000** (assetmanagement) en **NEN-EN-ISO 41001** (facilitair management) | Managementsystemen: beleid, doelen, risico's, verbeteren | Geen velden; wel de reden voor het logboek, de geschiedenis en vaste keuzelijsten | vakkennis |

## 5. Keuringen en wettelijke plichten

Elke regel hieronder wordt een **soort keuring** met een termijn; per element of gebouw komt er een keuring met een
vervaldatum (module Installatietechniek, na stap 1). Termijnen hangen van vermogen, gebruik en polis af; de
standaardlijst is daarom een voorzet die een installateur naloopt.

| Onderwerp | Regel | Termijn (voorzet) | Zeker? |
|---|---|---|---|
| Stookinstallaties | BBL en Bal; keuring door een bedrijf met SCIOS-certificaat (scopes 1–7) | Vanaf 20 kW, eens per 4 of 2 jaar, afhankelijk van vermogen en brandstof | bron; de bronnen spreken elkaar tegen over gas boven 100 kW: **nalopen** |
| Verwarmings- en aircosystemen | EPBD-keuring boven 70 kW; rapport mag ten hoogste 5 jaar oud zijn; afmelden in het register | 5 jaar | bron |
| Gebouwautomatisering (GACS) | BBL, uit de EPBD: een utiliteitsgebouw met meer dan 290 kW aan verwarming of koeling moet sinds 2026 een gebouwautomatiserings- en controlesysteem hebben; **vanaf 1 januari 2030 al boven 70 kW**; automatische lichtregeling vanaf 2028 | n.v.t. | bron |
| Elektrische installatie | NEN 1010 (aanleg), NEN 3140 (veilig gebruik en periodieke inspectie); SCIOS scope 8, en scope 10 (brandrisico) als de verzekeraar het eist | Volgens risico, vaak 3 tot 5 jaar | bron (scopes; niet wettelijk maar via de polis); termijn nalopen |
| Zonnestroom | SCIOS scope 12: eerste inspectie en daarna periodiek | Volgens de polis | bron |
| Arbeidsmiddelen | NEN 3140, SCIOS scope 9 | Volgens risico, vaak jaarlijks | vakkennis |
| Brandmeld- en ontruimingsinstallatie | NEN 2535 en NEN 2575 (aanleg), NEN 2654 (beheer, controle en onderhoud) | Maandelijkse controle door de beheerder, jaarlijks onderhoud | bron (NEN 2654); termijnen nalopen |
| Noodverlichting | BBL, NEN-EN 50172 | Jaarlijks | bron (norm); termijn nalopen |
| Blusmiddelen | NEN 2559 (draagbare blustoestellen), brandslanghaspels | Jaarlijks | vakkennis |
| Liften | Warenwetbesluit liften | Periodieke keuring, 18 maanden | nalopen |
| Legionella | Drinkwaterbesluit, voor gebouwen met een verhoogd risico (zorg, logies, zwembad); NEN 1006 voor de installatie | Risicoanalyse en beheersplan, periodiek monsters | bron (plicht); alleen voor prioritaire gebouwen |
| Koelmiddelen | Europese F-gassenverordening: lekcontrole naar de inhoud in ton CO₂-equivalent, met logboek | 3, 6 of 12 maanden | vakkennis |
| Energielabel | Label bij verkoop, verhuur en oplevering, geregistreerd in EP-Online, bepaald volgens NTA 8800; kantoren minimaal label C | 10 jaar geldig | vakkennis |
| Energiebesparing | Energiebesparingsplicht en informatieplicht boven een verbruiksgrens | Rapporteren eens per 4 jaar | vakkennis |
| Asbest | Asbestinventarisatie bij gebouwen van vóór 1994, bij verbouw of sloop | – | vakkennis |

## 6. Live gegevens (stap 3 en 4)

| Norm of afspraak | Waar het over gaat | Wat het in XYZ wordt | Zeker? |
|---|---|---|---|
| **BACnet** (NEN-EN-ISO 16484-5), Modbus, KNX | Hoe een gebouwbeheersysteem zijn punten aanbiedt | De koppelingen waar een meetpunt zijn waarde vandaan haalt | vakkennis |
| **Brick**, **RealEstateCore**, **Project Haystack** | Open indelingen voor meetpunten: wat meet dit punt, van welk apparaat, in welke ruimte. Een vergelijking uit 2026 noemt Brick en RealEstateCore het volledigst; een vaste koppeling met IFC heeft geen van drie | Het Meetpunt krijgt een grootheid en een soort uit één van deze lijsten (voorkeur Brick), zodat een koppeling niet per gebouw opnieuw benoemd hoeft te worden | bron |
| GACS (zie 5) | Wat een gebouwautomatisering moet kunnen: verbruik volgen, afwijkingen melden, binnenmilieu bewaken | Dit is precies wat stap 3 en 4 laten zien; voor gebouwen tussen 70 en 290 kW is het vanaf 2030 verplicht | bron |

## 7. Sectoren met een eigen standaard

| Standaard | Voor wie | Wat we ermee doen |
|---|---|---|
| **VERA** en **CORA** | Woningcorporaties: gegevens en processen | Bij de eerste corporatie nalopen; onze velden sluiten er waar mogelijk op aan |
| **GEBORA** (digiGO) | Referentiearchitectuur voor gegevens van gebouwen, gebouwd op NEN 2660 | Volgen; het bevestigt de scheiding tussen ding en informatie |
| **BOEI** (Rijksvastgoedbedrijf) | Inspecties op Brand, Onderhoud, Energie en Inzicht in wet- en regelgeving, op NEN 2767 | Voorbeeld voor de inspectie in stap 5 |

## Wat dit voor stap 1 betekent

1. Vier oppervlakten volgens NEN 2580 in plaats van één, met datum en normversie.
2. Identificaties van BAG, Kadaster en WOZ als eigen velden, ongewijzigd bewaard.
3. Gebruiksfunctie volgens het BBL als keuzelijst.
4. Elementen krijgen NL/SfB en de velden van COBie; de standaard-eigenschappen van IFC vullen ze.
5. Conditie 1–6 volgens NEN 2767 op element, ruimte en gebouw.
6. Ruimtelijk (plek) en fysiek (ding) zijn aparte doctypes, zoals NEN 2660 het wil.
7. Keuringen, inspecties met gebreken, MJOP en meetpunten bouwen hierop en volgen in de latere stappen.

## Bronnen

- [NEN 2660 – begrippen en model](https://w3id.org/nen2660)
- [Gebruiksoppervlakte in het BBL (IPLO)](https://iplo.nl/regelgeving/regels-voor-activiteiten/technische-bouwactiviteit/rijksregels-bouwactiviteit/gebruiksoppervlakte-bbl/)
- [BIM basis ILS (buildingSMART)](https://ucm-ccs.buildingsmart.org/use-case-details/2594/nl)
- [ILS voor ruimten in de Omgevingswet (digiGO)](https://www.digigo.nu/wp-content/uploads/2025/05/250321_ILS_voor_ruimten_in_de_omgevingswet_DEF.pdf)
- [NEN 2767 bij collectieve installaties (Feenstra)](https://feenstra.com/zakelijk/diensten/verwarming/collectieve-installaties/nen-2767)
- [Workshop conditiegestuurd onderhoud NEN 2767 (NIPV)](https://archief.nipv.nl/documenten/workshop-conditiegestuurd-onderhoud-nen-2767)
- [Decompositiekader NEN 2767 (Rijkswaterstaat)](https://open.rijkswaterstaat.nl/publish/pages/4683/decompositiekader-nen-2767-rws-versie-1-0-20151001.pdf)
- [GACS (RVO)](https://www.rvo.nl/onderwerpen/wetten-en-regels-gebouwen/epbd-iii/systeemeisen-technische-bouwsystemen/gacs)
- [GACS bestaande bouw (IPLO)](https://iplo.nl/thema/energiebesparing/epbd-richtlijn/gebouwautomatiserings-controlesysteem-gacs/)
- [Technische keuringen verwarmings- en aircosystemen (RVO)](https://www.rvo.nl/onderwerpen/wetten-en-regels-gebouwen/epbd-iii/technische-keuringen-verwarmings-en-aircosystemen)
- [Keuring en onderhoud stookinstallaties (IPLO)](https://iplo.nl/regelgeving/regels-voor-activiteiten/kleine-middelgrote-stookinstallaties-standaard/keuring-onderhoud-stookinstallaties/)
- [SCIOS, deelregelingen](https://www.scios.nl/img/upload/pdf/SCIOS-Brochure-Deelregelingen-v3.pdf)
- [Checklist wettelijke keuringen van installaties (Bouwstenen)](https://www.bouwstenen.nl/sites/default/files/uploads/Checklist_wettelijke_keuringen_van_installaties.pdf)
- [Handboek samenvatting keuringseisen (Rijksvastgoedbedrijf)](https://rijksvastgoedbedrijf.nl/binaries/rijksvastgoedbedrijf/documenten/richtlijn/2021/01/25/handboek-samenvatting-keuringseisen/A4_Handboek_Samenvatting_keuringseisen_TG_PDFA-okt-24.pdf)
- [Vergelijking van indelingen voor gebouwgegevens (arXiv, 2026)](https://arxiv.org/abs/2603.14374)
