# Y en Z gaan op in XYZ: één app, één model

Stand 4 december 2026. Ontwerp; 0.11 tot en met 0.13 zijn lokaal gebouwd. Besluit van de eigenaar op 3 december 2026: de gegevens van
Y-Next en Z-Next gaan op in XYZ, zodat er één datamodel is. Alles wat Y en Z aanvullend op ERPNext bijhouden, komt in
XYZ; ook nieuwe onderwerpen zoals vergunningen worden een object in dat ene model.

Aangevuld dezelfde dag: **de schermen blijven apart.** Y houdt zijn eigen scherm, Z krijgt een eigen scherm; beide
werken op dezelfde gegevens van XYZ. En **eerst wordt het helemaal gebouwd bij de voorbeeldklant** (klant0, het
demonstratiebedrijf); pas als het daar af is, gaat het naar de andere omgevingen. Dat kost ontwikkeltijd, en die
krijgt het.

Dit stuk bouwt op drie eerdere: `docs/voorstel-xyz.md` (wat XYZ is), `docs/velden-harmonisatie.md` (welk veld blijft
en welk vervalt) en `docs/routekaart.md` (de volgorde van de sectoren). Wat daar al besloten is, staat hier niet
opnieuw; dit stuk gaat over **hoe** de drie apps één worden, zonder dat een klant iets kwijtraakt.

## Waar we nu staan

| | X: `openaec_bouw` | Y: `y_next` | Z: `z_next` |
|---|---|---|---|
| Wat | Inrichting en Nederlandse administratie, modules, voorraad, vastgoed, portaal, intranet | De werkschermen: projecten, uren, agenda, post, berichten, offertes, facturen, rapporten | Aannemersmaatwerk: planning, calculatie, termijnstaten, bouwdagboek, projectbewaking, Bouw7 |
| Versie | 0.10.0 | 0.41.0 | 0.1.0 |
| Bron | openaec-origin | Y-app-ERPNext (Foundation), tak `brainstorm`; hier alleen het gebouwde resultaat | openaec-origin |
| Eigen doctypes | ruim 30 | 17 | 46, waarvan 9 kindtabellen |
| Eigen velden op ERPNext | enkele tientallen, in code | ruim 30, in code | 357, als fixture |
| Gedrag | Python | Python (api, rechten, berichten) en een React-app van ruim 50 schermen | Server Scripts en Client Scripts |
| Draait op | klant0, model | elke omgeving met ERPNext | twee omgevingen: die van OpenAEC Studio en die van één klant |

Twee dingen maken het samenvoegen meer dan code verplaatsen:

- **Z en Frappe HR passen niet samen.** De 93 velden van Z op het bedrijf vullen de tabel van `Company`; Frappe HR,
  dat XYZ altijd meebrengt, past er dan niet meer bij. XYZ kan dus niet op een omgeving met Z voordat het bedrijf
  is leeggemaakt.
- **Er staan echte gegevens in.** Bij één klant staan bijna honderd projecten in Z; elke omgeving met ERPNext gebruikt Y. Een stap die
  gegevens verplaatst, gaat per omgeving, na een back-up, en eerst op een kopie.

## Het einde: wat er na de samenvoeging is

Twee lagen: **één model eronder, aparte schermen erboven.**

- **Eén model**: alle doctypes, eigen velden, rechten en bedrijfsregels in `openaec_bouw` (de technische naam blijft
  tot een eigen hernoemstap; voor de klant heet het XYZ). Elk begrip één keer, met één naam, zonder voorvoegsel van
  X, Y of Z. Waar ERPNext het begrip al heeft, is het dat van ERPNext. Wat een omgeving niet gebruikt, staat uit als
  module.
- **Het scherm van Y** blijft het scherm van Y: de React-app met zijn eigen adres (`/y-next`), tegel, Android- en
  desktopvorm. Het leest en schrijft voortaan de doctypes van XYZ in plaats van eigen doctypes. `y_next` wordt een
  app met alleen het scherm en zijn api, zonder eigen gegevens.
- **Het scherm van Z** komt er nieuw bij: een eigen werkscherm voor het aannemersmaatwerk (planning, bouwdagboek,
  termijnstaten, calculatie, projectbewaking), met een eigen adres en tegel. Wat Z nu in het bureaublad doet, verhuist
  daarheen. `z_next` wordt net als Y een app met alleen het scherm.
- **Het scherm van X** blijft wat het is: het bureaublad van ERPNext met de werkruimten van XYZ, de portalen en het
  intranet. Voor de beheerder en de boekhouder.
- **Wat in twee schermen voorkomt is één record.** Een project, een uur, een planitem of een vergunning die in Y wordt
  gemaakt, staat meteen in Z en in het bureaublad, en andersom. Geen kopieën, geen koppeling tussen de schermen.
- **De boom van mogelijkheden** (`/desk/mogelijkheden`) toont alles als onderdelen van XYZ, met per onderdeel in welk
  scherm het te zien is.

## Hoe code en gegevens verhuizen

### Doctypes verhuizen zonder dat de gegevens bewegen

Een doctype hoort bij een module, een module bij een app. Verhuizen is: het doctype in de code van `openaec_bouw`
zetten, met een module van die app, en op de omgeving een patch die `DocType.module` en de Module Def omzet. De tabel
in de database blijft dezelfde; er wordt geen rij gekopieerd. Daarna kan de oude app van de site af met "alleen uit de
lijst van apps halen", zonder `uninstall-app`, want die zou de tabellen wissen.

### Namen: de voorvoegsels gaan eraf

Voorstel: in dezelfde stap krijgt elk doctype een naam zonder X, Y of Z (`frappe.rename_doc("DocType", ...)` in een
patch; dat hernoemt de tabel en alle verwijzingen). Een paar voorbeelden:

| Nu | Wordt |
|---|---|
| `Zapp Planitem`, `Zapp Planitem Medewerker` | `Planitem`, `Planitem Medewerker` |
| `Zapp Dagboekdag`, `Zapp Dagboekweek` | `Bouwdagboek`, `Mandagenregister` |
| `Zapp Termijnstaat`, `Zapp Termijn` | `Termijnstaat`, `Termijn` |
| `Z App Bewakingscode` (met hoofdstuk en object) | `Bewakingscode` |
| `Zapp Klacht` | `Klacht` |
| `Y Bericht`, `Y Onkosten`, `Y Km Registratie` | `Chatbericht`, `Onkosten`, `Kilometerregistratie` |
| `Y Meeting Note` | `Vergaderverslag`, met deelnemers en actiepunten als tabellen |
| `Y Next Setting` | `Instelling` |
| `Y Werkplek`, `Y Werkplek Boeking`, `Y Werkplek Persoon` | `Flexplek`, `Flexplekboeking`, `Flexplek Persoon` |
| `Y App`, `Y App Lid` | `Ecosysteemapp`, `Ecosysteemapp Lid` |

Gebouwd in 0.12 (zie hieronder): alle 17 doctypes van Y. `Bericht` en `App` bestaan al in de regelkamer, vandaar
`Chatbericht` en `Ecosysteemapp`; `Flexplek` voorkomt verwarring met de werkplek van de SuperCloud.

Wat in `docs/velden-harmonisatie.md` al een standaard van ERPNext krijgt (`Zapp Uurtarief` wordt `Activity Cost`,
`Zapp Contacturenlog` wordt `Timesheet`, de offerte-sjablonen worden `Terms and Conditions`), wordt niet hernoemd maar
overgezet: een patch maakt de standaardrecords en het oude doctype vervalt na de overgang.

De schermen van Y en Z verwijzen naar doctypes op naam. Die verwijzingen gaan in dezelfde versie mee; een test in
elk scherm bewaakt dat er geen oude naam achterblijft.

### Velden: van fixture naar code, en van het bedrijf af

- De 357 velden van Z volgen `docs/velden-harmonisatie.md`: naar een standaardveld, naar een eigen doctype, naar
  Bedrijfsinstellingen (bestaat al, met `neem_z_over`), of naar een klantmodule.
- Wat blijft, staat in code (`create_custom_fields` bij elke migratie), zoals X en Y het al doen, met één voorvoegsel
  voor alles wat XYZ op ERPNext zet. Geen fixtures meer.
- Server Scripts en Client Scripts van Z worden Python en gewone JavaScript van de app. Een script dat alleen voor
  één klant werkt, gaat naar de klantmodule.

### De schermen

- **Y** houdt zijn React-app (`packages/frontend`, met Android en de desktopvorm). De api van Y (`y_next/api`) gaat
  over op de doctypes van XYZ; de schermen zelf veranderen alleen waar een naam of veld verandert. `y_next` hangt
  daarna af van `openaec_bouw` (`required_apps`) en heeft zelf geen doctypes meer.
- **Z** krijgt een eigen werkscherm, gebouwd zoals dat van Y (dezelfde bouwstenen, een eigen adres en tegel). Per
  module komt er een stuk bij: planning, bouwdagboek en mandagenregister, termijnen en meerwerk, calculatie,
  projectbewaking. Tot een stuk er is, opent het onderdeel het formulier in het bureaublad; er gaat niets verloren.
- **Gedeelde bouwstenen** (inloggen, huisstijl, lijsten, de projectkiezer) staan één keer en worden door beide
  schermen gebruikt, zodat Y en Z er hetzelfde uitzien zonder dezelfde code twee keer.

### Klantmodules

Wat maar één klant gebruikt, is een klantmodule: een module zoals elke andere, die alleen op die omgeving aan staat.
De eerste is **Bouw7** (de koppeling, de vier doctypes, de `custom_bouw7_*`-velden), daarna de map in Dropbox en de
velden van de overgang uit een ander boekhoudpakket. Klantmodules staan niet in de boom van mogelijkheden van andere
omgevingen.

## De laag van XYZ (0.14)

Besluit 4 december 2026: **zoveel mogelijk native, met onze eigen laag erbovenop.**

- **Eronder** ERPNext en Frappe HR zoals ze zijn. Wat ERPNext al kent, gebruikt XYZ zoals ERPNext het heeft: de
  referentie van de klant op de factuur (`po_no`), het bedrijf van een postvak (`company`), het projecttype, de
  voortgang (`percent_complete`), de vestiging (`Branch`), het adres en de contactpersoon als record, de bankrekening
  van een relatie, de betaalvoorwaarde, een tarief per medewerker en uursoort (`Activity Cost`).
- **Erbovenop** de laag van XYZ, herkenbaar aan één voorvoegsel:
  - eigen doctypes in de module van XYZ, zonder voorvoegsel (Vergaderverslag, Borgingsplan, Bedrijfsinstellingen);
  - eigen velden op standaard-doctypes, allemaal `xyz_…`. Zo is te zien wat van XYZ is, en botst een nieuw veld
    van ERPNext nooit;
  - instellingen (parameters) per bedrijf in Bedrijfsinstellingen, niet als velden op het bedrijf.
- De velden staan per onderdeel in code; `laag.velden()` verzamelt ze, `data/laag.json` geeft ze per onderdeel aan
  wie ze zonder Python zet (de publicatieroute van Y). Geen fixtures.
- `laag.py` en `z_naar_model.py` zetten een bestaande omgeving om bij de migratie: eerst de waarden, dan pas weg met
  het oude veld; hernoemen houdt de kolom, er wordt niets gekopieerd.

Afwijking van `docs/velden-harmonisatie.md`: "gefactureerd" op de urenregel heeft in ERPNext 16 geen standaardveld
(`sales_invoice` wordt pas bij het indienen gezet); het blijft `xyz_gefactureerd`.

Nog open na 0.14: de velden op de eigen doctypes van Z verhuizen in 0.15 met hun doctype; de klantmodules (Bouw7 met
zijn synchronisatie, Exact en Basecone, Power BI, de map in Dropbox) worden een module; de schermen van Z gebruiken de
nieuwe namen pas in 0.16. Een gehoste Y-app buiten de SuperCloud heeft in fase 2 dezelfde omzetting nodig.

## Vergunningen: een nieuw object

Vergunningen zijn het eerste onderwerp dat meteen in het ene model komt. Ze horen bij het project en bij de plek
(Vastgoed en beheer), en een bouwbedrijf, een adviesbureau en een beheerder gebruiken ze alle drie.

### Het doctype `Vergunning`

| Veld | Wat |
|---|---|
| Soort | Omgevingsvergunning (bouwactiviteit, omgevingsplanactiviteit, milieu, monument), sloopmelding, melding Wkb (bouwmelding, gereedmelding), kapvergunning, uitrit, ontheffing, melding activiteit, anders. Lijst als stamgegeven, uit te breiden |
| Project, locatie, gebouw | Waarvoor de vergunning is: het project, en de plek uit Vastgoed (locatie of gebouw) |
| Aanvrager, bevoegd gezag | Wie aanvraagt (het bedrijf of de opdrachtgever) en bij wie: gemeente, provincie, waterschap, omgevingsdienst |
| Zaaknummer | Het nummer van het Omgevingsloket en dat van het bevoegd gezag |
| Procedure | Regulier (beslistermijn 8 weken, eenmaal 6 weken te verlengen) of uitgebreid (26 weken) |
| Data | Ingediend, ontvangen, uiterste beslisdatum (berekend, aan te passen bij verlenging of opschorting), besluit, bekendgemaakt, onherroepelijk |
| Status | In voorbereiding, ingediend, in behandeling, aanvulling gevraagd, verleend, verleend onder voorwaarden, geweigerd, ingetrokken, bezwaar of beroep |
| Voorwaarden | Kindtabel: elke voorwaarde uit het besluit met een termijn en wie het doet (bijvoorbeeld "constructieve berekening twee weken voor start"); wordt een taak in het project |
| Leges | Bedrag en de factuur (inkoop) |
| Documenten | De aanvraag, het besluit en de bijlagen in de projectmap in Storage (`Vergunningen/<soort>`) |
| Kwaliteitsborger | Voor de Wkb: de kwaliteitsborger en het borgingsplan; bouwmelding minstens 4 weken voor de start, gereedmelding minstens 2 weken voor ingebruikname |

### Wat het doet

- **Termijnen bewaken.** De uiterste beslisdatum en de termijnen van voorwaarden komen in de agenda en in Vandaag; een
  melding vooraf, en een melding als de beslistermijn verstrijkt zonder besluit.
- **In de planning.** Een vergunning kan een voorwaarde zijn voor de start van een planitem: zolang ze niet verleend
  is, kleurt het planitem.
- **Op de kaart.** Op het werkscherm Vastgoed staan de vergunningen per locatie en gebouw, met hun stand.
- **In het portaal.** Het bedrijf kan de stand delen met de klant (zoals mijlpalen), standaard niet.
- **De assistent** kan een besluit lezen en de voorwaarden als regels voorstellen; een mens bevestigt.

Wat er niet in zit: indienen bij het Omgevingsloket. Dat loket heeft geen open koppeling voor indieners; aanvragen
blijft daar, de vergunning in XYZ houdt bij wat er gebeurt.

### Waar het staat

Een module **Vergunningen** in de tak Projecten van de boom (standaard aan voor aannemers en adviesbureaus), met de
soorten als stamgegevens. Het werkscherm: een lijst over alle projecten met wat binnenkort verloopt, en een tabblad
Vergunningen in het project.

## Y op het model (0.12): hoe het gebouwd is

- **Doctypes.** De 17 doctypes van Y staan in `openaec_bouw`, module OpenAEC Bouw, met de namen hierboven. De
  lijst oud → nieuw staat één keer, in `openaec_bouw/scherm_y.py` (`NAMEN`).
- **Overzetten.** De patch `y_naar_het_model` (vóór het synchroniseren) hernoemt elk oud doctype met `rename_doc`:
  de tabel en alle verwijzingen gaan mee, er wordt geen rij gekopieerd, en hij telt de rijen voor en na. Wie XYZ
  later op een site met Y installeert, krijgt dezelfde stap na `install-app`. Getest op de lokale testsite met de
  oude Y en proefgegevens.
- **Y zonder doctypes.** `y_next` vereist `erpnext` en `openaec_bouw`. Een eigen patch stopt de migratie als XYZ er
  nog niet staat, zodat de gegevens niet wees raken. Api, scherm en tests gebruiken de nieuwe namen; de rechten van
  het berichtenarchief staan in het model. De REST-route (Y op een ERPNext zonder de apps) leest de definities uit
  het model van XYZ.
- **Niet in 0.12.** De eigen velden van Y op ERPNext-doctypes (32, `custom_*`) en de regels rond concepten in de
  post: die gaan in 0.13 mee met de velden van Z.
- **Bekend punt voor fase 2.** De gehoste Y-app (meerdere klanten, ook buiten de SuperCloud) heeft bij sites via de
  REST-route nog de oude namen als maatwerk-doctypes. Die sites hebben een eigen overzetstap nodig voordat de nieuwe
  versie van het scherm daar draait.

## Vergaderverslagen: één object voor elke vergadering

Toegevoegd op 3 december 2026. De vergadernotitie van Y wordt het **Vergaderverslag** van XYZ: de bouwvergadering,
het ontwerpoverleg, het werkoverleg, de oplevering. Gebouwd in 0.12.

| Onderdeel | Wat |
|---|---|
| Kop | Onderwerp, soort, status (concept of vastgesteld), volgnummer per project en soort, datum, begin en einde, locatie, vergaderlink (videobellen), project en bedrijf, voorzitter en notulist (medewerkers), vorig verslag |
| Deelnemers | Tabel: naam, organisatie, rol, intern of extern, aanwezig of afgemeld; intern met de medewerker, extern met de contactpersoon |
| Verslag | Agenda en het verslag zelf |
| Actiepunten | Tabel: nummer, actie, intern of extern, de actiehouder (medewerker, of de externe partij), uiterlijk, status, de taak |
| Opname | Bron (handmatig of transcriptie), de opname en de transcriptie |

Wat het doet:

- **Actiepunten worden taken** in het project. Intern: toegewezen aan de actiehouder. Extern: de notulist bewaakt de
  taak, met de externe partij in het onderwerp. Een afgeronde taak zet het actiepunt op gereed, in elk verslag waar
  het in staat.
- **Open punten schuiven door.** In het volgende verslag van dezelfde soort neemt één knop de open punten over, met
  dezelfde taak. Zo heeft elk verslag de actielijst die op dat moment gold.
- **In de agenda**, met de vergaderlink; bij het project onder de verbindingen; in de boom en de zijbalk.
- **Het scherm van Y** toont dezelfde verslagen. Y schrijft zijn eigen JSON-velden; het model houdt die gelijk met
  de tabellen, zodat een punt dat in Y wordt afgevinkt, ook in het bureaublad gereed is, en andersom.
- **De demo** maakt per lopend werk drie bouwvergaderingen (open punten schuiven door, de laatste is een concept),
  een ontwerpoverleg bij het adviesbureau en een werkoverleg per bedrijf. Eén verslag komt uit een transcriptie.

### Transcriptie: videobellen en Open Speech Studio

Open Speech Studio (OpenAEC Foundation) zet spraak lokaal om met Whisper, en neemt online vergaderingen op (microfoon
en het geluid van de pc). De app kan ook een **transcriptieserver** gebruiken: `POST /api/v1/transcribe` met een
geluidsbestand, achter de login van OpenAEC. Die server is de API die XYZ nodig heeft.

Voorstel, in drie stappen:

1. **Opname naar verslag.** Een opname (uit Open Speech Studio, of een bestand) aan het verslag hangen; XYZ stuurt
   hem naar de transcriptieserver en zet de tekst in `transcriptie`. De assistent maakt daar een concept van: het
   verslag per agendapunt en de actiepunten met actiehouder en termijn. Een mens stelt het vast; niets gaat vanzelf
   de deur uit.
2. **Transcriptie in videobellen.** Jitsi Meet kan een gesprek transcriberen met Jigasi; die praat met een
   Whisper-server. Een kleine brug laat Jigasi de transcriptieserver van Open Speech Studio gebruiken. Met de knop
   "Transcriptie" in de vergadering komt de tekst na afloop vanzelf in het verslag van die vergaderlink.
3. **Sprekers.** De transcriptieserver herkent sprekers (diarisatie); de deelnemerslijst van het verslag geeft ze
   hun naam.

Infrastructuur: de transcriptieserver draait als dienst op de SuperCloud, net als de rekendiensten (op Fargate, met
de GPU waar nodig). Dat is een uitrolstap en een kostenkeuze; die komt pas na fase 1, met een plan en jouw akkoord.

## Kwaliteitsborging (Wkb): borgen, vastleggen en bewaken

Toegevoegd op 3 december 2026. De Wet kwaliteitsborging voor het bouwen geldt sinds 1 januari 2024 voor
gevolgklasse 1. Wat er nu is: de bouwmelding en de gereedmelding als termijn bij een vergunning (0.11). Wat erbij
komt, is het werk van de aannemer: aantonen dat gebouwd is volgens het Besluit bouwwerken leefomgeving, met bewijs.

### Objecten

| Object | Wat |
|---|---|
| **Borgingsplan** | Per project (en vergunning): het instrument, de kwaliteitsborger, de risicobeoordeling en de borgingsmomenten. Versies: wat bij de bouwmelding is ingediend, blijft staan |
| **Risico** | Per bouwdeel: het artikel uit het Bbl, het risico, de beheersmaatregel. Uit een bibliotheek per gebouwtype, aan te vullen |
| **Borgingsmoment** | Wat er wanneer gecontroleerd wordt, door wie (aannemer, onderaannemer, kwaliteitsborger), welk bewijs nodig is (foto, meting, document, verklaring). Gekoppeld aan een planitem (Z) en een taak |
| **Waarneming** | Het bewijs: foto (de bestaande Bouwfoto), meting, document, met tijd, plek en wie. In het veld te maken met de telefoon (scherm van Y) |
| **Afwijking** | Wat niet klopt: een herstelpunt met een taak; pas gesloten met nieuw bewijs |
| **Dossiers** | Het dossier voor het bevoegd gezag (bij de gereedmelding) en het consumentendossier voor de opdrachtgever (bij de oplevering), samengesteld uit het bovenstaande als PDF in de huisstijl |

### Bewaken

- Per project een stand: hoeveel borgingsmomenten gedaan, open, te laat; wat ontbreekt voor de gereedmelding.
- Meldingen zoals bij de vergunningen: een borgingsmoment dat eraan komt, bewijs dat ontbreekt, een afwijking die
  open staat.
- De kwaliteitsborger krijgt een eigen ingang (zoals het klantenportaal): hij ziet het plan, het bewijs en de
  afwijkingen, en zet zijn akkoord; hij ziet niets anders van het bedrijf.
- In de bouwvergadering staat "Kwaliteit en veiligheid (Wkb)" als vast agendapunt; open afwijkingen komen er als
  actiepunt in.

### In het IFCX-model

Het bewijs hoort bij het bouwdeel. Zoals bij Vastgoed staat de metadata in ERPNext en de geometrie in het model,
verbonden op de GlobalId:

- **Lezen.** Uit het .ifcx-model komen de bouwdelen die ertoe doen (brandwerende scheidingen en doorvoeringen,
  constructie, gevel, installaties). Per soort bouwdeel stelt XYZ de borgingsmomenten voor.
- **Schrijven.** De stand gaat terug het model in: per element een eigen component (bijvoorbeeld
  `openaec::borging`) met de status, de datum, wie het controleerde en een verwijzing naar het bewijs. Het model is
  dan zelf het opleverdossier: in de viewer kleurt wat gecontroleerd, open of afwijkend is.
- **Toetsen.** Open Requirements Studio leest dezelfde eisen (Bbl, PvE, bestek) uit en in IFC en toetst ze; de
  borging levert het bewijs bij die toets.

Het schrijven in het model komt na de objecten: eerst borgen en vastleggen in XYZ (met de GlobalId erbij), dan het
model als weergave en als dossier.

### Wat andere tools doen (onderzoek 4 december 2026)

Bekeken: Vastlegg, STA Software, Ed Controls, Dalux Field en Handover, Snagstream (Pro4all), Exact Online Bouw (was
Bouw7), PlanRadar, de toegelaten instrumenten (register TloKB: BKapp 3.5, KGW 3.3, SWK VKB 2022-1.3, KiK 2.3.1,
TIS 1.3, WKI 4.4) en kopersbegeleiding (Volgjewoning, AFAS OutSite). Het meest volledig voor de aannemer is Vastlegg
(Wkb-check, termijnen, risicoregister, foto als verplicht bewijs met GPS, dossier bevoegd gezag met een
compleetheidsmatrix, consumentendossier, leeslink voor de borger); STA Software is het sterkst in het veld
(steekproef van bouwnummers, onderaannemer zonder account, ondertekende rapporten, koppeling met de KiK-tool). Dalux
pint bevindingen op het BIM-object en kent stoppunten. Uit de praktijk: van 1.446 Wkb-projecten in 2024 haalden er 33
de gereedmelding; gemeenten vinden het dossier bevoegd gezag vaak onvolledig. Een controle op volledigheid is dus de
kern.

De wet, als checklist in XYZ:

- **Bouwmelding** (art. 2.19 Bbl), minstens 4 weken voor de start: bouwer, locatie, omschrijving en gebruiksfunctie,
  kwaliteitsborger en instrument, risicobeoordeling, borgingsplan.
- **Dossier bevoegd gezag** bij de gereedmelding (art. 2.21 Bbl, minstens 2 weken voor de ingebruikname), onderdelen
  d tot en met i: de verklaring van de kwaliteitsborger, de maatregelen uit het borgingsplan, de gebruiksfuncties met
  oppervlakten, het bewijs voor constructie, luchtverversing, energie en milieu, de brandveiligheid, en gelijkwaardige
  maatregelen. Een onvolledige gereedmelding geldt als niet gedaan.
- **Consumentendossier** (art. 7:757a BW), bij de oplevering: tekeningen en berekeningen, materialen en installaties,
  gebruiksfuncties, gebruik en onderhoud.
- **Aansprakelijkheid** (art. 7:758 lid 4 BW): de aannemer is ook na de oplevering aansprakelijk voor gebreken die toen
  niet ontdekt zijn, tenzij hij aantoont dat ze hem niet toe te rekenen zijn. Bewijs met tijd, plek en wie het
  vastlegde, is daarom de kern van het systeem.

### Gebouwd in 0.13

- **Borgingsplan** per project: de Wkb-check (gevolgklasse 1, nieuwbouw; verbouw nog niet), de controle op een
  volledige bouwmelding, het instrument uit het register, eindverantwoordelijke, kwaliteitsverklaringen en
  gelijkwaardigheid, versies, en de stand (gedaan, te laat, open afwijkingen, klaar voor de gereedmelding). Gereed
  melden kan pas als alles gedaan is.
- **Risicobeoordeling** met kans, gevolg en klasse, het aspect en hoofdstuk van het Bbl, het bewijs dat nodig is, en
  de stand (open, in uitvoering, geborgd).
- **Bibliotheek** voor woningbouw in gevolgklasse 1: veertien risico's met hun momenten, van heiwerk tot
  luchtdichtheidsmeting. Per referentiewoning uit de **steekproef** (de eerste, de laatste, de eerste van elk type,
  minstens 10%), en **stoppunten** voor het dichtmaken (wapening, isolatie).
- **Borgingsmoment** met de eis, het aantal stukken bewijs dat verplicht is, het akkoord van de borger, en
  **waarnemingen** (foto, meting met eis en waarde, document, verklaring) met tijd, plek (GPS) en wie. Een waarneming
  die niet voldoet, maakt van uitvoeren een afkeur; afgekeurd wordt vanzelf een afwijking.
- **Afwijking** met ernst en termijn, verantwoordelijke of onderaannemer, herstel met bewijs, heropenen, het akkoord
  van de borger, en de meldplicht van de borger aan het bevoegd gezag.
- **Taken** voor open momenten en afwijkingen; **meldingen** vooraf, bij te laat en bij herstel over de termijn.
- **Dossiers**: de onderdelen van beide dossiers als checklist (aanwezig, ontbreekt, n.v.t.), voor een deel
  bijgehouden uit de momenten; samenstellen als HTML (af te drukken als PDF) en een zip met genummerde mappen.
- **Leeslink voor de kwaliteitsborger** (`/borging/<sleutel>`), zonder account, verloopt (standaard 72 uur).
- **Het model**: bouwdelen uit IFC of IFCX lezen en de GlobalId's aan de momenten koppelen; de stand als IFCX-laag
  `oxyz::borging` over het model (pad gelijk aan het element), zonder het model te veranderen.
- **Demo**: een nieuwbouwwerk van twaalf woningen in Hattem met bouwmelding, steekproef, voortgang tot vandaag,
  afwijkingen, een klein IFCX-model, de laag, de dossiers en een leeslink; en een renovatie die buiten de Wkb valt en
  vrijwillig wordt geborgd.

### In het veld (0.13.1)

- **De borger beoordeelt via de link**: per uitgevoerd moment akkoord of afkeur met een opmerking, zonder account;
  afkeur wordt een afwijking van de borger, elk oordeel komt in het logboek. Bij het maken van de link kies je lezen
  of beoordelen.
- **De onderaannemer meldt herstel** via een eenmalige herstellink bij een afwijking: wat er gedaan is en een foto of
  pdf (hoogstens 8 MB). Sluiten blijft aan de aannemer, of aan de borger als hij de afwijking meldde.
- **Op de telefoon** (scherm van Y, pagina Borging): de open momenten van de uitvoerder, en per moment een foto met de
  camera, een meting of een opmerking, met tijd, plek en wie. Een foto wordt ook een bouwfoto van het project (niet
  gedeeld met de klant). Klaar zet het moment op uitgevoerd als het bewijs compleet is.
- **Borging in 3D** (`/desk/borging-3d/<plan>`): het model met elk bouwdeel in de kleur van zijn stand; klikken toont
  de momenten en afwijkingen. Vormen uit IFCX (`usd::usdgeom::mesh` met `usd::xformop`) of IFC. Momenten met een
  bouwnummer horen bij de bouwdelen van die woning als het model de woning in de naam heeft.

### Nog niet gebouwd (volgende stappen)

- Offline vastleggen op de telefoon (nu nodig: verbinding), QR per plek.
- IDS-controle van het model; het as-built model in het dossier.
- Proces-verbaal van oplevering met handtekeningen; overdracht naar Vastgoed en beheer.
- Koppelingen met de KiK-tool en WKI (KYP/CHEPP); indienen via het Omgevingsloket.
- Open afwijkingen als vast agendapunt in de bouwvergadering.

## Volgorde

Twee fasen. **Fase 1: bouwen bij de voorbeeldklant.** Alles wordt gebouwd en getest op de lokale ontwikkelbench,
op de lokale klant0 met de demogegevens van het demonstratiebedrijf als proef. Er wordt in fase 1 niets uitgerold,
ook niet naar klant0 of model op de server; de versies worden wel uitgegeven, maar niet vastgepind in de bench. **Fase 2: uitrollen**, pas als
fase 1 af is en goedgekeurd: per omgeving, eerst op een kopie.

#### Fase 1: bouwen op de lokale klant0

| Versie | Wat |
|---|---|
| 0.11 | **Vergunningen** als module in het model, met de demogegevens; meteen in het bureaublad en in het scherm van Y |
| 0.12 | **Y op het model**: de doctypes van Y in `openaec_bouw`, namen zonder voorvoegsel; de api en het scherm van Y op die doctypes; `y_next` zonder eigen doctypes. **Vergaderverslagen** met deelnemers en actiepunten (intern en extern) als taken, met de demo |
| 0.13 | **Kwaliteitsborging (Wkb)**: borgingsplan, risico's, borgingsmomenten, waarnemingen en afwijkingen, de dossiers; de GlobalId bij het bewijs. Daarna in stappen het IFCX-model (lezen, schrijven, kleuren in de viewer) |
| 0.14 | **De laag van XYZ**: alles wat XYZ op ERPNext zet heet `xyz_…`; de velden van Z en Y naar het standaardveld, Bedrijfsinstellingen of de laag; gebouwd (zie hierboven) |
| 0.15 | **Z op het model**, per module: planning, bouwdagboek en mandagenregister, termijnen en meerwerk, calculatie en offerte, projectbewaking met bewakingscodes. Bouw7 als klantmodule |
| 0.16 | **Het scherm van Z**, per module, op dezelfde gegevens; Y en Z delen hun bouwstenen |
| 0.17 | **De demo compleet**: het demonstratiebedrijf vult Y, Z en X met dezelfde projecten, zodat op klant0 te zien is dat het één model is; opruimen van Server Scripts en oude doctypes |

De transcriptie (Open Speech Studio, videobellen) is een dienst op de SuperCloud; het model is er in 0.12 al op
voorbereid (opname, transcriptie, bron). De dienst zelf volgt na fase 1, met een plan.

Op klant0 staan Y en Z nu niet met eigen gegevens; daar wordt het model dus gebouwd zonder overzetting. De patches
die gegevens van een bestaande omgeving omzetten, worden in fase 1 wel geschreven en getest: op een kopie van
klant0 met de oude Y en Z en de demogegevens erin.

#### Fase 2: uitrollen naar de andere omgevingen

Pas na fase 1. Volgorde: openaec-studio, dan de omgevingen met alleen Y, en de omgeving met Z als laatste, na een
proef op een kopie van zijn gegevens. Elke omgeving volgt de stappen hieronder.

De routekaart schuift daarmee op: Installatietechniek, Onderaanneming en de andere sectoren komen na fase 1, en
bouwen dan op het ene model. `docs/routekaart.md` wordt in de PR van 0.11 bijgewerkt.

### Een omgeving overzetten

1. Back-up van de site, en dezelfde stap eerst op een kopie van de site.
2. De nieuwe versie van XYZ erop (`install-app` als hij er nog niet stond, anders migreren).
3. De patches van de versie: doctypes omzetten, hernoemen, velden overzetten. Elke patch controleert achteraf: zoveel
   rijen voor, zoveel na, en stopt met een melding als het niet klopt.
4. De oude app uit de lijst van de site.
5. Nalopen met een vaste lijst per omgeving: aantal projecten, facturen, uren, planitems; de schermen van Y, Z en X openen;
   het foutenlogboek.

Een omgeving met alleen Y (de meeste) krijgt in fase 2 XYZ voor het eerst. XYZ vult alleen aan: een bestaand
rekeningschema, bestaande btw-sjablonen en stamgegevens blijven zoals ze zijn. Dat wordt per omgeving gecontroleerd
op de kopie, voordat het bij de klant gebeurt.

## Wat jij moet beslissen

Besloten op 3 december 2026:

- Schermen apart (Y, Z, X), gegevens één model; eerst alles op klant0, dan uitrollen.
- **De bron van het scherm van Y** blijft in de repo Y-app-ERPNext van de Foundation; alleen de doctypes verhuizen
  naar openaec-origin. Het scherm van Z komt in openaec-origin.
- **De namen zonder voorvoegsel**, zoals in de tabel hierboven.
- **Vergunningen** met de soorten en velden van dit stuk; de module staat standaard aan voor aannemers en
  adviesbureaus, en is bij elk ander profiel aan te zetten.

Er staat niets meer open. Fase 1 wordt alleen lokaal gebouwd, niet uitgerold (besluit 3 december 2026).
