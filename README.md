# OpenAEC Origin

**ERPNext ingericht voor de bouw.** Eén laag op ERPNext voor de hele sector: van eenmanszaak en installatiebedrijf
tot grote aannemer, houthandel en ingenieursbureau. De boekhouding, de projecten en het personeel blijven die van
ERPNext en Frappe HR; Origin voegt toe wat een Nederlands bouwbedrijf daarbovenop nodig heeft, in modules die per
omgeving en per bedrijf aan of uit kunnen.

**English:** see [`README.en.md`](README.en.md). The app follows the language of ERPNext: Dutch is the source
language, English is complete, and what is specific to the Netherlands is marked as such
([`docs/lokalisaties.md`](docs/lokalisaties.md)).

**Open source onder de MIT-licentie:** je mag het gebruiken, aanpassen en verder verspreiden, ook zakelijk, zolang
de naam van de maker en de licentie erbij blijven staan ([`LICENSE`](LICENSE)).

| | |
|---|---|
| **Voor wie** | bouwbedrijven, installateurs, ingenieurs- en architectenbureaus, handel en verhuur, en groepen met meerdere bedrijven |
| **Draait op** | Frappe 16, ERPNext 16 en Frappe HR 16 |
| **Taal** | Nederlands (brontaal) en Engels (compleet) |
| **Land** | Nederland is compleet; elk ander land heeft de basis ([stand per land](#stand-per-land)) |
| **Versie** | zie de [releases](https://github.com/OpenAECStudio/openaec-origin/releases) en [`CHANGELOG.md`](CHANGELOG.md) |
| **Beginnen** | [Beginnen op een nieuwe plek](#beginnen-op-een-nieuwe-plek) |

Origin heette tijdens de bouw XYZ, naar de drie delen X, Y en Z; die naam staat nog in de code (`xyz_`) en in
oudere documenten. De beelden hieronder zijn van het demonstratiebedrijf, een verzonnen bouwgroep
([`docs/demonstratiebedrijf.md`](docs/demonstratiebedrijf.md)).

![De werkruimte Bouwbedrijf](docs/beelden/bouwbedrijf.png)

- **Wat er veranderde, per week:** [`CHANGELOG.md`](CHANGELOG.md)
- **Hoe een omgeving is ingericht** (ERPNext, Frappe HR, Raven, CRM, Insights): [`docs/inrichting-erpnext.md`](docs/inrichting-erpnext.md)
- **Wat gedeeld is en wat Nederlands:** [`docs/lokalisaties.md`](docs/lokalisaties.md)
- **Wat nog komt:** [`docs/routekaart.md`](docs/routekaart.md)

## Wat het kan

Origin is het punt waar X, Y en Z samenkomen. Het bestaat uit drie delen:

- **X** is het model en de inrichting: de app `openaec_bouw` in `apps/openaec_bouw`. Hier staan alle gegevens.
- **Y** is het scherm voor medewerkers (projecten, uren, agenda, mail): Y-Next.
- **Z** is het scherm en het maatwerk voor aannemers (planning, offertes, termijnstaten): Z-Next.

De gegevens zijn **één model in X**; Y en Z zijn schermen op dat model en hebben geen eigen doctypes of velden meer.
Het ontwerp daarvan staat in `docs/y-en-z-in-xyz.md`.

### Alles in één boom

Het scherm **Mogelijkheden** laat zien wat er is, wat aan staat en wat nog komt. In een groep kiest elk bedrijf voor
zichzelf; het menu volgt.

![Mogelijkheden](docs/beelden/mogelijkheden.png)

### Projecten

Projectbewaking per peildatum: per kostensoort het budget naast wat er is uitgegeven en besteld, de prognose einde
werk en het verwachte resultaat. Daarnaast vergunningen, vergaderverslagen, kwaliteitsborging (Wkb), onderaanneming
volgens de Wet ketenaansprakelijkheid en het mandagenregister.

![Projectbewaking](docs/beelden/projectbewaking.png)

![Het dossier van een onderaannemer](docs/beelden/onderaannemer.png)

### Uren, kilometers en onkosten

Een weekstaat per medewerker, naast het rooster uit het arbeidscontract. De leidinggevende keurt goed; dat wordt een
urenstaat van ERPNext. Kilometers en onkosten gaan met de week mee. De week kan vanzelf klaarstaan: elke week, of
alleen als iemand is ingepland.

![Een weekstaat](docs/beelden/weekstaat.png)

![De weekstaten](docs/beelden/weekstaten.png)

### Magazijn op de bouw

De container op de bouwplaats bedien je met de telefoon: pakken, terugleggen, aanvragen, een levering aannemen,
tellen en verplaatsen, ook zonder bereik. Kantoor ziet wat er ligt, wat besteld moet worden en wat een project
verbruikt.

| De scanner | Het werkscherm |
|---|---|
| <img src="docs/beelden/scanner.png" width="260" alt="De scanner op de telefoon"> | ![Wat er ligt](docs/beelden/magazijn.png) |

![Tellen](docs/beelden/magazijn-tellen.png)

![Een telronde](docs/beelden/telronde.png)

![Verbruik per project](docs/beelden/magazijn-projecten.png)

### Materieel en handel

Elk stuk materieel heeft een nummer en een sticker. Wie hem scant, ziet wie het heeft en of de keuring geldt, en
neemt het mee of brengt het terug. De houthandel heeft een balie: wat er vandaag afgehaald en bezorgd wordt, met
het zaagwerk op maat.

| De sticker gescand | Het stuk in ERPNext |
|---|---|
| <img src="docs/beelden/materieel-telefoon.png" width="260" alt="Materieel op de telefoon"> | ![Een stuk materieel](docs/beelden/materieel.png) |

![De balie](docs/beelden/balie.png)

### Kopersbegeleiding

Een woonwijk met woningtypen, elk met een moedermodel en een optielijst. De kopersbegeleider kiest met de koper de
opties en wijst in het model aan wat er verder anders moet. Dat is eerst een voorstel: er komt een prijs, de koper
geeft akkoord in het portaal, en dan pas is het definitief ([`docs/kopersbegeleiding.md`](docs/kopersbegeleiding.md)).

![Opties, wensen en het model van een bouwnummer](docs/beelden/kopers.png)

![Wat de koper ziet in het portaal](docs/beelden/portaal-koper.png)

### Nog te doen, en de assistent boekt voor

Eén lijst met wat op je wacht, uit alle onderdelen bij elkaar: weekstaten en verlof om te beoordelen, wijzigingen die
op akkoord wachten, actiepunten uit verslagen, werkbonnen, telrondes. De assistent leest een pdf-factuur tot een
concept-inkoopfactuur en stelt bij elke inkoopfactuur het project, de rekening en de btw-code voor; overnemen en
boeken doet de boekhouder.

![Wat er op je wacht](docs/beelden/nog-te-doen.png)

### Incasso en concern

Klanten met een machtiging betalen per SEPA-incasso: een batch met de openstaande facturen, het bestand voor de bank,
de betalingen boeken en een storno verwerken. In een groep staat de tegenfactuur van een onderlinge verkoopfactuur
vanzelf klaar bij het andere bedrijf; het scherm Concern telt de bedrijven op met wat onderling is eruit, en laat zien
wat niet op elkaar aansluit.

![Een incassobatch](docs/beelden/incassobatch.png)

### Meetpunten en koppelingen naar buiten

Een sensor of gebouwbeheersysteem stuurt meetwaarden in bij een ruimte, een installatie of een bouwplaats; komt een
waarde buiten de grenzen, dan volgt een melding of een storing. Daarnaast de koppelingen met partijen van buiten, elk
gebouwd tot waar het zonder die partij kan: de aanlevering voor het loonpakket, de export voor het boekhoudpakket en
Peppol tot aan het toegangspunt. Wat er per koppeling nog ontbreekt, staat in
[`docs/koppelingen.md`](docs/koppelingen.md).

![Een meetpunt dat onder zijn grens zakt](docs/beelden/meetpunt.png)

### Website per bedrijf

Elk bedrijf kan een eigen website tonen op `/w/<naam>`: een voorpagina met de pagina's eronder in de huisstijl van het
bedrijf, met het klantenportaal en het intranet in het menu. Wie een eigen ontwerp wil, zet het sjabloon en de stijl
in een repository; een push publiceert, en een sjabloon met een fout wordt geweigerd. Het sjabloon draait afgesloten:
het ziet alleen de gegevens van de pagina en kan geen scripts draaien.

![De website van een bedrijf](docs/beelden/website.png)

### Werken op de kaart, en het demonstratiebedrijf

Een project heeft een plek: een adres met een ligging. De lopende werken staan als ruit op de kaart van Vastgoed,
naast de eigen panden. Het demonstratiebedrijf (een verzonnen bouwgroep met zeven bedrijven) heeft ruim 170 projecten,
elk met een plek, een team, een planning in fasen en een tekeningenset als SVG, DXF en pdf.

![De lopende werken van de groep op de kaart](docs/beelden/werken-kaart.png)

![Een plattegrond uit de tekeningenset van een project](docs/beelden/tekening.png)

### Service en onderhoud

Onderhoudscontracten met terugkerend onderhoud, storingen met een responstijd, en de werkbon die de monteur op zijn
telefoon afrondt: bevindingen, materiaal, de uitslag van de keuring en de handtekening van de klant.

| De werkbonnen van de monteur | Een werkbon op kantoor |
|---|---|
| <img src="docs/beelden/werkbon-telefoon-lijst.png" width="260" alt="Werkbonnen op de telefoon"> | ![Een werkbon](docs/beelden/werkbon.png) |

### Vastgoed, keuringen en codes

Van de kaart van Nederland naar een gebouw, een ruimte en een installatie, gekoppeld aan het IFC-model. Keuringen
met een vervaldatum, en een QR-sticker op alles wat je wilt terugvinden.

![Vastgoed op de kaart](docs/beelden/vastgoed.png)

![Keuringen](docs/beelden/keuringen.png)

![Etiketten met een QR-code](docs/beelden/etiketten.png)

### Kwaliteit en veiligheid

Werkplekinspecties langs vaste punten, incidenten met maatregelen, en de certificaten van mensen met een melding
voordat ze verlopen.

![Een werkplekinspectie](docs/beelden/werkplekinspectie.png)

![Certificaten](docs/beelden/certificaten.png)

### Verslagen, ook ingesproken

Een verslag hangt aan een project, een lead, een kans of een klant. Je kunt het inspreken: de opname wordt tekst, en
het taalmodel maakt er een verslag van met afspraken en actiepunten.

![Een verslag inspreken](docs/beelden/verslag-inspreken.png)

### Intranet en klantenportaal

Per bedrijf een intranet met nieuws en een handboek, en een portaal waar de klant zijn project volgt.

![Het intranet](docs/beelden/intranet.png)

![Wat de klant ziet](docs/beelden/portaal.png)

### De omgeving eromheen

Origin staat naast ERPNext, Frappe HR, Raven en wat een beheerder er verder bij zet (CRM, Insights, Helpdesk).
Hoe dat samenhangt, staat in [`docs/inrichting-erpnext.md`](docs/inrichting-erpnext.md).

![Het startscherm](docs/beelden/startscherm.png)

![Een project in ERPNext](docs/beelden/project.png)

## Stand per land

De app is voor de bouw in elk land, maar niet elk land is even ver.

| Land | Stand | Wat dat betekent |
|---|---|---|
| Nederland | **compleet** | met de eigen onderdelen: btw-aangifte en opgaaf ICP, rekeningschema met RGS, auditfile, Wkb, vergunningen, onderaanneming volgens de Wet ketenaansprakelijkheid, cao's, verlof in uren en de loonkoppeling |
| Elk ander land | **basis** | alles wat voor elk land geldt werkt: projecten, uren, magazijn, materieel, service, vastgoed, KAM, portaal en intranet. Belasting, rekeningschema en loon komen uit standaard ERPNext en Frappe HR |

Het scherm **Mogelijkheden** laat dit per bedrijf zien: een bedrijf buiten Nederland ziet welke onderdelen er voor zijn
land nog niet zijn. Een land toevoegen is beschreven in [`docs/lokalisaties.md`](docs/lokalisaties.md); hulp daarbij
is welkom.

## Licentie

MIT, zie [`LICENSE`](LICENSE). Kort: vrij te gebruiken, aan te passen en te verspreiden, ook in een eigen product,
zolang de copyrightregel en de licentietekst erbij blijven. Er is geen garantie.

Origin bouwt op [Frappe](https://github.com/frappe/frappe) (MIT), [ERPNext](https://github.com/frappe/erpnext) en
[Frappe HR](https://github.com/frappe/hrms) (beide GPL-3.0); die houden hun eigen licentie.

## Meedoen

- **Een fout of een wens:** open een [issue](https://github.com/OpenAECStudio/openaec-origin/issues).
- **Een wijziging:** een pull request naar `main`, met een test erbij. De [afspraken](#afspraken) en
  [hoe de app in elkaar zit](#hoe-de-app-in-elkaar-zit) staan hieronder.
- **Een land erbij:** zie [`docs/lokalisaties.md`](docs/lokalisaties.md).

## Waar staat wat

| Wat | Repo | Zichtbaar | Opmerking |
|---|---|---|---|
| X: `openaec_bouw` | deze repo, `apps/openaec_bouw` | openbaar | de bron; versies in `apps/openaec_bouw/CHANGELOG.md`, tags `openaec-bouw-v*` |
| Y: bron | `OpenAEC-Foundation/Y-app-ERPNext`, branch `brainstorm` | openbaar | React-scherm, desktop-app en de Frappe-app in `frappe-app/` |
| Y: uitgave | `OpenAEC-Foundation/y_next`, branch `version-16` | openbaar | de Frappe-app met het gebouwde scherm; wordt uit de bron samengesteld |
| Z | `OpenAEC-Foundation/Z-Next`, branch `main` | privé | bevat klantmaatwerk; wat algemeen is, verhuist naar X |
| De omgeving (Beheer, Werkplek, Storage, huisstijl) | `OpenAECStudio/openaec-bench` | privé | zet per versie vast welke tag van X meegaat (`externe-apps.txt`) |
| Uitrol en images | `OpenAECStudio/openaec-supercloud` | privé | zet Y en Z vast (`images/bench/externe-apps.txt`) |
| Y-Next lokaal | deze repo, `installer/y-next` | openbaar | Y-Next met ERPNext op de eigen pc, tags `y-next-installer-v*` |

`apps/y_next` en `apps/z_next` in deze repo zijn een **oude kopie** (24 november 2026) van Y en Z. Ze worden niet
gebouwd en niet bijgewerkt; werk aan Y en Z in hun eigen repo. De kopie van Z is algemeen gemaakt (doctypes heten
`Zapp …`).

## Stand

Versie **0.15.3** (24 december 2026) is de laatste:

- X, Y en Z delen één model. De doctypes van Y staan in X (`scherm_y.py`); de velden van Z zijn omgezet
  (`z_naar_model.py`).
- **De laag van Origin** (`laag.py`): ERPNext en Frappe HR eronder zoals ze zijn. Wat Origin toevoegt, is een eigen doctype
  of een veld met het voorvoegsel `xyz_` op een standaard-doctype. Wat ERPNext al kent, wordt gebruikt zoals het is.
- Instellingen per bedrijf staan in het doctype Bedrijfsinstellingen, nooit als veld op Company.
- Y en Z vragen sinds deze versies `openaec_bouw` op de site (`required_apps`).

Uitgegeven en uitgerold lopen achter op `main`; kijk in de releases van deze repo en in `externe-apps.txt` van de
bench welke versie waar staat.

## Hoe de app in elkaar zit

`apps/openaec_bouw/openaec_bouw/`:

| Bestand of map | Wat |
|---|---|
| `hooks.py` | wat er na installatie en na elke migratie loopt, in volgorde |
| `laag.py` | het register van alle eigen velden en de omzetting van oude namen naar `xyz_…` |
| `data/laag.json` | dezelfde velden als JSON, voor wie zonder Python inricht; gemaakt met `laag.schrijf_json()` |
| `<onderdeel>.py` met `VELDEN` | één onderdeel: `boekhouding`, `personeel`, `portaal`, `vastgoed`, `voorraad`, `scherm_y`, `borging`, `vergaderingen`, `intranet` |
| `z_naar_model.py`, `data/velden_z.json` | de velden van Z: naar standaard, naar X of Y, naar Bedrijfsinstellingen of in de laag |
| `koppeling.py` | wat een koppeling met een ander pakket aanlevert, op de standaardplek van ERPNext zetten |
| `profiel.py`, `modules/*.json` | modules met stamgegevens die per omgeving aan of uit kunnen |
| `mogelijkheden.json` | de boom van alles wat Origin kan; nieuw werk krijgt daar een regel |
| `openaec_bouw/doctype/` | de eigen doctypes (zonder voorvoegsel, in de module OpenAEC Bouw) |
| `patches/` | eenmalige omzettingen |
| `tests/` | de tests, één bestand per onderdeel |

Regels bij een nieuw veld of doctype:

1. Kijk eerst of ERPNext of Frappe HR het al heeft, en gebruik dat.
2. Een eigen veld op een standaard-doctype heet `xyz_…` en staat in de `VELDEN` van een onderdeel. Geen fixtures.
3. Draai daarna `laag.schrijf_json()`; een test bewaakt dat `data/laag.json` klopt.
4. Een instelling per bedrijf is een veld in Bedrijfsinstellingen.
5. Een nieuwe mogelijkheid krijgt een regel in `mogelijkheden.json`.

## Beginnen op een nieuwe plek

Je hebt een Frappe-bench nodig met **Frappe 16**, **ERPNext 16** en **Frappe HR 16** (`hrms`).

```bash
git clone https://github.com/OpenAECStudio/openaec-origin.git
cd <je-bench>
ln -s <pad-naar>/openaec-origin/apps/openaec_bouw apps/openaec_bouw
./env/bin/pip install -e apps/openaec_bouw
echo openaec_bouw >> sites/apps.txt
bench --site <site> install-app openaec_bouw
bench --site <site> migrate
```

De app staat in een submap van de repo, daarom een symlink en geen `bench get-app`.

Voor Y en Z erbij: kloon hun repo's op dezelfde manier. Y vraagt eerst een gebouwd scherm (zie de README van
Y-app-ERPNext); Z-Next is privé.

**Tests:**

```bash
bench --site <site> run-tests --app openaec_bouw
bench --site <site> run-tests --app openaec_bouw --module openaec_bouw.tests.test_laag
```

Draai ze op een schone site met ERPNext en Frappe HR. Op een site waar het demonstratiebedrijf staat, falen drie
tests (`test_intranet` twee, `test_profiel` één): die rekenen met een lege site.

**Wie op de ontwikkelbench van OpenAEC werkt** (`openaec-bench`, in Docker): kloon deze repo onder `extern/` van de
bench; die map is in de container `/workspace/extern`. De bench staat in de container op
`/home/frappe/benches/frappe-bench`. Wil je twee branches naast elkaar, gebruik dan een git-worktree per branch en
laat de symlink `apps/openaec_bouw` naar de worktree wijzen.

## Van een wijziging naar een omgeving

1. Werk op een branch en open een PR naar `main`. Zet de versie in `apps/openaec_bouw/CHANGELOG.md` en in
   `apps/openaec_bouw/openaec_bouw/__init__.py`.
2. Na de merge: zet de tag **`openaec-bouw-v<versie>`** op die commit en maak er een release van.
3. In `OpenAECStudio/openaec-bench` (branch `bouw/beheer-mvp`): zet die tag in `externe-apps.txt` op de regel
   `openaec_bouw`. Een merge daar bouwt een nieuw image en rolt uit.

De versie ligt dus in de bench vast en niet hier: een wijziging komt pas bij klanten als de bench naar de nieuwe tag
wijst. Y en Z gaan op dezelfde manier via `images/bench/externe-apps.txt` in openaec-supercloud.

Let op bij een versie die Y of Z raakt: alle omgevingen draaien op hetzelfde image. Een nieuwe Y die Origin vraagt, kan
pas uit als Origin op elke omgeving met Y staat.

## Afspraken

- **Openbaar.** In deze repo staan geen namen van klanten, geen namen van personen en geen e-mailadressen, ook niet in
  tests, voorbeelden of commitberichten. Gebruik `voorbeeld.test` en verzonnen namen.
- **Nederlands** in documentatie, commitberichten, labels en foutmeldingen.
- **Tabs** in Python, zoals Frappe.
- **Elke stap is een versie**, met een regel in de changelog.
- Geen geheimen in de repo; sleutels van koppelingen staan in een wachtwoordveld op de site.

## Documenten

| Stuk | Waarover |
|---|---|
| `docs/inrichting-erpnext.md` | Wat er in een omgeving staat (ERPNext, Frappe HR, Raven, CRM, Insights) en hoe Origin erop aansluit |
| `docs/koppelingen.md` | Wat een partij van buiten vraagt (loonpakket, boekhoudpakket, Peppol, Digipoort, sensoren): wat werkt en wat ontbreekt |
| `docs/kopersbegeleiding.md` | Woningtypen, kopersopties en wensen in het model; wijzigingen die pas na goedkeuring definitief zijn |
| `docs/voorraad-en-magazijn.md` | Het magazijn op de bouw: artikel en product, de scanner, bestellen en tellen |
| `docs/voorstel-xyz.md` | Origin als één app: assistent, post, bellen, intranet, installatietechniek, de lokale vorm |
| `docs/routekaart.md` | De versies van OpenAEC Bouw en de sectoren |
| `docs/standaard-bouwinrichting.md` | Het ontwerp van de inrichting met modules |
| `docs/openaec-bouw-fundament.md` | Wat in ERPNext goed moet staan vóór de eerste boeking |
| `docs/demonstratiebedrijf.md` | De verzonnen bouwgroep Noorderkade voor de demo-omgeving |
| `docs/houtherkomst-en-werkstromen.md` | De Europese houtregels en de werkstromen in alle bedrijven |
| `docs/velden-harmonisatie.md` | De eigen velden van X, Y en Z naast elkaar |
| `docs/y-boekhouding-bevindingen.md` | Wat er in de boekhouding van Y niet klopt |
| `docs/y-en-z-in-xyz.md` | Y en Z op één model: het ontwerp, de laag van Origin en de versies 0.11 tot 0.14 |
| `docs/klantenportaal.md` | Het klantenportaal: volg je project |
| `docs/personeel-cao-verlof.md` | Personeel, cao's en verlof in uren |
| `docs/werving.md` | Werving: sollicitanten naast het functieprofiel, assessments en vervolgacties uit gesprekken |
| `docs/vastgoed-en-beheer.md`, `docs/vastgoed-normen.md` | Vastgoed en beheer: van kaart tot installatie, en de normen |
| `docs/website-portaal-intranet.md` | Website, portaal en intranet per bedrijf |
