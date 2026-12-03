# Y en Z gaan op in XYZ: één app, één model

Stand 3 december 2026. Ontwerp, nog niet gebouwd. Besluit van de eigenaar op 3 december 2026: Y-Next en Z-Next worden
samengevoegd in XYZ, zodat er één app met één datamodel is. Alles wat Y en Z aanvullend op ERPNext doen, komt in XYZ;
ook nieuwe onderwerpen zoals vergunningen worden een object in die ene app.

Dit stuk bouwt op drie eerdere: `docs/voorstel-xyz.md` (wat XYZ is), `docs/velden-harmonisatie.md` (welk veld blijft
en welk vervalt) en `docs/routekaart.md` (de volgorde van de sectoren). Wat daar al besloten is, staat hier niet
opnieuw; dit stuk gaat over **hoe** de drie apps één worden, zonder dat een klant iets kwijtraakt.

## Waar we nu staan

| | X: `openaec_bouw` | Y: `y_next` | Z: `z_next` |
|---|---|---|---|
| Wat | Inrichting en Nederlandse administratie, modules, voorraad, vastgoed, portaal, intranet | De werkschermen: projecten, uren, agenda, post, berichten, offertes, facturen, rapporten | Aannemersmaatwerk: planning, calculatie, termijnstaten, bouwdagboek, projectbewaking, Bouw7 |
| Versie | 0.10.0 | 0.41.0 | 0.1.0 |
| Bron | openaec-xyz | Y-app-ERPNext (Foundation), tak `brainstorm`; hier alleen het gebouwde resultaat | openaec-xyz |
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

- **Eén Frappe-app** op elke omgeving met ERPNext: `openaec_bouw` (de technische naam blijft tot een eigen
  hernoemstap; voor de klant heet het product XYZ). `y_next` en `z_next` staan nergens meer.
- **Eén bron**: de repo openaec-xyz, met de Python-app, de werkschermen (de React-app van Y) en de installer.
- **Eén model**: elk begrip één keer, met één naam, zonder voorvoegsel van X, Y of Z. Waar ERPNext het begrip al
  heeft, is het dat van ERPNext. Wat een omgeving niet gebruikt, staat uit als module.
- **Eén ingang**: de werkschermen van Y zijn de app (`/xyz`; `/y-next` blijft werken als doorverwijzing). Het
  bureaublad van ERPNext blijft voor de beheerder en de boekhouder.
- **De boom van mogelijkheden** (`/desk/mogelijkheden`) toont alles, ook wat uit Y en Z kwam, als onderdelen van
  XYZ in plaats van als "komt uit een andere app".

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
| `Y Bericht`, `Y Onkosten`, `Y Km Registratie` | `Bericht`, `Onkosten`, `Kilometerregistratie` |
| `Y Next Setting` | onderdeel van de instellingen van XYZ |

Wat in `docs/velden-harmonisatie.md` al een standaard van ERPNext krijgt (`Zapp Uurtarief` wordt `Activity Cost`,
`Zapp Contacturenlog` wordt `Timesheet`, de offerte-sjablonen worden `Terms and Conditions`), wordt niet hernoemd maar
overgezet: een patch maakt de standaardrecords en het oude doctype vervalt na de overgang.

De werkschermen verwijzen naar doctypes op naam. Die verwijzingen gaan in dezelfde versie mee; een test in de
schermen bewaakt dat er geen oude naam achterblijft.

### Velden: van fixture naar code, en van het bedrijf af

- De 357 velden van Z volgen `docs/velden-harmonisatie.md`: naar een standaardveld, naar een eigen doctype, naar
  Bedrijfsinstellingen (bestaat al, met `neem_z_over`), of naar een klantmodule.
- Wat blijft, staat in code (`create_custom_fields` bij elke migratie), zoals X en Y het al doen, met één voorvoegsel
  voor alles wat XYZ op ERPNext zet. Geen fixtures meer.
- Server Scripts en Client Scripts van Z worden Python en gewone JavaScript van de app. Een script dat alleen voor
  één klant werkt, gaat naar de klantmodule.

### De werkschermen

De bron van de React-app van Y (`packages/frontend`) komt in openaec-xyz, naast de Python-app. Het bouwen gebeurt in
de CI van openaec-xyz bij elke versie; het resultaat zit in de app, zoals nu bij `y_next`. Android en de desktopvorm
van Y (`packages/android`, `packages/desktop`) gaan mee; de desktopvorm wordt "Eén app, twee vormen" uit het voorstel.

Wat Z nu alleen in het bureaublad heeft (planning, termijnstaat, bouwdagboek), krijgt per module een scherm in de
werkschermen. Tot dat scherm er is, opent het onderdeel het formulier in het bureaublad; er gaat niets verloren.

### Klantmodules

Wat maar één klant gebruikt, is een klantmodule: een module zoals elke andere, die alleen op die omgeving aan staat.
De eerste is **Bouw7** (de koppeling, de vier doctypes, de `custom_bouw7_*`-velden), daarna de map in Dropbox en de
velden van de overgang uit een ander boekhoudpakket. Klantmodules staan niet in de boom van mogelijkheden van andere
omgevingen.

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

## Volgorde

Elke stap is een versie van XYZ, eerst op model en klant0, dan op een kopie van een klantomgeving, dan bij de klant.

| Versie | Wat | Raakt klanten |
|---|---|---|
| 0.11 | **Bron samen**: de React-app en de Python-kant van Y in openaec-xyz, met hun tests in de CI. `y_next` wordt vanuit hier gebouwd en blijft als app bestaan; voor de klant verandert niets | Nee |
| 0.12 | **Vergunningen** als module (kan los van de rest, want het is nieuw) | Nee, standaard aan alleen waar de module aan gaat |
| 0.13 | **Y op in XYZ**: de doctypes, de api, de rechten en de schermen van Y in `openaec_bouw`; de namen zonder voorvoegsel; `/xyz` met `/y-next` als doorverwijzing; `y_next` van de site gehaald zonder tabellen te wissen | Ja: elke omgeving met Y. XYZ komt er voor in de plaats |
| 0.14 | **Het bedrijf leeg en Z naar standaard**: de velden van Z naar Bedrijfsinstellingen en standaardvelden, de Nederlandse administratie op de namen van X; daarna past Frappe HR | Ja: de twee omgevingen met Z |
| 0.15 | **Z op in XYZ**, per module: planning, bouwdagboek en mandagenregister, termijnen en meerwerk, calculatie en offerte, projectbewaking met bewakingscodes, onderaanneming. Bouw7 als klantmodule | Ja: de twee omgevingen met Z |
| 0.16 | **Opruimen**: de laatste Server Scripts naar Python, oude doctypes na de overgangstermijn weg, de tegel en de naam XYZ | Ja, zonder iets wat de klant merkt |

De routekaart schuift daarmee op: Installatietechniek, Onderaanneming en de andere sectoren komen na 0.16, en bouwen
dan op het ene model. `docs/routekaart.md` wordt in dezelfde PR als 0.11 bijgewerkt.

### Een omgeving overzetten

1. Back-up van de site, en dezelfde stap eerst op een kopie van de site.
2. De nieuwe versie van XYZ erop (`install-app` als hij er nog niet stond, anders migreren).
3. De patches van de versie: doctypes omzetten, hernoemen, velden overzetten. Elke patch controleert achteraf: zoveel
   rijen voor, zoveel na, en stopt met een melding als het niet klopt.
4. De oude app uit de lijst van de site.
5. Nalopen met een vaste lijst per omgeving: aantal projecten, facturen, uren, planitems; de werkschermen openen;
   het foutenlogboek.

Een omgeving met alleen Y (de meeste) krijgt in 0.13 XYZ voor het eerst. XYZ vult alleen aan: een bestaand
rekeningschema, bestaande btw-sjablonen en stamgegevens blijven zoals ze zijn. Dat wordt per omgeving gecontroleerd
op de kopie, voordat het bij de klant gebeurt.

## Wat jij moet beslissen

1. **De bron van Y**: naar openaec-xyz (OpenAEC Studio) en de repo Y-app-ERPNext van de Foundation daarna alleen-lezen
   met een verwijzing; of openaec-xyz naar de Foundation. Voorstel: alles in openaec-xyz, omdat de app daar nu
   gebouwd en uitgegeven wordt.
2. **De namen zonder voorvoegsel** (de tabel hierboven), of de oude namen houden en alleen de module verhuizen.
   Voorstel: hernoemen, nu het nog op een handvol omgevingen staat.
3. **Het adres van de werkschermen**: `/xyz`, of iets anders zolang de productnaam er nog niet is.
4. **Volgorde van de klanten**: voorstel model en klant0, dan openaec-studio, dan de omgevingen met alleen Y, en de
   klant met Z als laatste, na een proef op een kopie van zijn gegevens.
5. **Vergunningen**: of de lijst soorten en velden klopt, en of de module standaard aan staat voor elke omgeving of
   alleen voor aannemers en adviesbureaus.
