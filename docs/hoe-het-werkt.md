# Hoe XYZ werkt

Dit stuk is voor wie op een andere plek verder wil bouwen, met of zonder assistent. Het beschrijft hoe de delen in
elkaar grijpen, wat er bij installeren en uitrollen gebeurt, en hoe je nagaat wat waar staat. Waar de code staat en
hoe je een bench opzet, staat in `README.md`.

## Het idee in één alinea

ERPNext en Frappe HR liggen eronder, zoals ze zijn. Daarbovenop legt **X** (`openaec_bouw`) één laag: eigen doctypes,
eigen velden met het voorvoegsel `xyz_` op standaard-doctypes, en instellingen per bedrijf in Bedrijfsinstellingen.
**Y** (het scherm voor medewerkers) en **Z** (het scherm en maatwerk voor aannemers) lezen en schrijven dat ene
model. Ze hebben zelf geen doctypes of velden meer. Een nieuw gegeven hoort dus altijd in X.

```
        Y-Next (scherm)          Z-Next (scherm, koppelingen)
              \                        /
               \                      /
        X: openaec_bouw  — eigen doctypes, xyz_-velden, Bedrijfsinstellingen
                          |
        ERPNext + Frappe HR (standaard, niet aangepast)
                          |
        Frappe 16
```

## Wat hoort waar

| Je wilt | Waar |
|---|---|
| een gegeven vastleggen (veld, doctype, instelling) | X, deze repo |
| een scherm of knop voor medewerkers | Y, `OpenAEC-Foundation/Y-app-ERPNext` |
| een scherm of koppeling voor aannemers | Z, `OpenAEC-Foundation/Z-Next` |
| iets van de omgeving zelf (Beheer, Werkplek, Storage, huisstijl, videobellen) | `OpenAECStudio/openaec-bench` |
| servers, images, uitrol | `OpenAECStudio/openaec-supercloud` |

Y en Z vragen X op de site (`required_apps`). X vraagt ERPNext en Frappe HR (`hrms`). De volgorde van installeren op
een site is daarom altijd: `erpnext`, `hrms`, `openaec_bouw`, en dan pas Y of Z.

## De laag: hoe een veld ontstaat

1. Elk onderdeel (`boekhouding.py`, `personeel.py`, `portaal.py`, `vastgoed.py`, `voorraad.py`, `scherm_y.py`,
   `borging.py`, `vergaderingen.py`, `intranet.py`) heeft een lijst `VELDEN`: de eigen velden per standaard-doctype.
2. `laag.velden()` verzamelt ze; `laag.na_migratie` zet ze bij elke migratie op de site. Er zijn geen fixtures.
3. `laag.schrijf_json()` schrijft dezelfde lijst naar `data/laag.json`; een test bewaakt dat die klopt.
4. `laag.HERNOEMD` is de lijst (doctype, oude naam, nieuwe naam). Een veld van vóór de laag wordt hernoemd, met
   behoud van de kolom en de gegevens. Verwijzingen in andere records (Property Setters, Dynamic Links, filters) gaan
   mee.
5. Wat ERPNext al kent, krijgt geen eigen veld: een e-mailadres wordt een Contact, een IBAN een Bank Account, een
   werkadres een Address, een categorie een Project Type, een vestiging een Branch.

## Wat er bij installeren en migreren loopt

`hooks.py` bepaalt de volgorde. Na **installatie** (`after_install`) en na **elke migratie** (`after_migrate`):

1. `patches.y_naar_het_model` (alleen bij installatie, en als patch vóór de modelsync): de doctypes van Y worden van
   X. Ze worden hernoemd, niet gekopieerd.
2. `bedrijfsinstellingen.neem_z_over`: de velden die Z op het bedrijf (Company) had, gaan naar Bedrijfsinstellingen
   en verdwijnen van Company. Dit loopt als eerste, omdat een site met Z geen ruimte heeft voor nog een kolom op
   Company ("Row size too large").
3. `laag.na_migratie`: oude namen naar `xyz_…`, daarna alle velden van de laag zetten.
4. `z_naar_model.na_migratie`: de overige velden van Z omzetten volgens `data/velden_z.json` (naar standaard, naar X,
   naar Bedrijfsinstellingen of in de laag).
5. De onderdelen, elk met een eigen `na_migratie`: boekhouding, bedrijfsinstellingen, profiel (modules met
   stamgegevens), personeel, portaal, vastgoed, voorraad, intranet, scherm van Y.

Alles is zo geschreven dat het een tweede keer niets meer doet. Migreren mag dus altijd opnieuw.

Een site waar Z al stond en Frappe HR nog niet, loopt bij het installeren van `hrms` al tegen de rijgrootte van
Company aan, nog vóór X draait. Daarom maakt Z-Next zelf ruimte (`z_next.install.before_app_install`) zodra `hrms` of
`openaec_bouw` wordt geïnstalleerd.

## Hoe Y en Z het model gebruiken

- **Y** praat via de gewone Frappe-API met de doctypes en velden van X. De namen van die velden staan in de bron van
  Y als `xyz_…`. De Frappe-app `y_next` is de uitgave: het gebouwde scherm plus een dunne app. Hij wordt uit de bron
  samengesteld en weigert te migreren op een site zonder X.
- **Z** heeft Server Scripts en koppelingen met andere pakketten. Een koppeling roept `openaec_bouw.koppeling` aan
  (`relatie`, `project`, `projecttype`, `vestiging`) en hoeft het model niet te kennen. Die functies werken alleen bij
  wat de koppeling zelf heeft gemaakt of wat nog leeg is; wat iemand in ERPNext heeft aangepast, blijft.
- **Modules** (`profiel.py`, `modules/*.json`) zetten per omgeving stamgegevens aan of uit. `mogelijkheden.json` is de
  boom van alles wat XYZ kan; het scherm `/desk/mogelijkheden` toont hem.

## Van code naar een omgeving

Alle omgevingen op de gedeelde bench draaien op **één image**. Daarin zit van elke app precies één versie:

| App | Waar de versie vastligt |
|---|---|
| X (`openaec_bouw`) | `externe-apps.txt` in openaec-bench, branch `bouw/beheer-mvp`: een tag `openaec-bouw-v…` |
| Y (`y_next`) en Z (`z_next`) | `images/bench/externe-apps.txt` in openaec-supercloud, branch `main`: een commit |

De gang van zaken:

1. PR naar `main` in deze repo, versie in `CHANGELOG.md` en `__init__.py`, na de merge de tag en een release.
2. Voor Y: een uitgave maken uit de bron (zie `ONTWIKKELEN.md` in Y-app-ERPNext); dat geeft een commit in `y_next`.
3. De pins bijwerken: eerst openaec-supercloud (Y en Z), dan openaec-bench (X).
4. De merge in `bouw/beheer-mvp` start de workflow **Uitrol staging**, maar die **bouwt alleen het image**. Uitrollen
   gebeurt pas bij een tag `v<jaar>.<maand>.<dag>.<nummer>` op die commit (of handmatig via Run workflow):

   ```bash
   git tag v2026.12.09.1 <commit> && git push origin v2026.12.09.1
   ```

   De uitrol zet het image neer en migreert elke site. Een site waar het migreren faalt, houdt de andere niet tegen;
   kijk daarom altijd in het log. Alles wat sinds de vorige tag op de branch is gekomen, gaat mee: bekijk dat eerst.

Het image zet een app alleen **klaar**. Op een site staat hij pas na `bench --site <site> install-app <app>`. Dat gaat
op de server via de workflow **Bench-opdracht** in openaec-bench:

```bash
gh workflow run bench-opdracht.yml -R OpenAECStudio/openaec-bench -f opdracht='--site <site> install-app hrms'
gh workflow run bench-opdracht.yml -R OpenAECStudio/openaec-bench -f opdracht='--site <site> install-app openaec_bouw'
gh workflow run bench-opdracht.yml -R OpenAECStudio/openaec-bench -f opdracht='--site <site> migrate'
```

De opdracht wordt op spaties gesplitst; gebruik dus geen argumenten met een spatie erin.

### Eén image, niet elke site klaar

Een nieuwe Y die X vraagt, kan niet migreren op een site waar X nog niet staat. Twee uitwegen:

- X eerst op de site installeren (met `hrms`), en daarna de nieuwe Y uitrollen;
- de omgeving **vastzetten**: de bouwsteen "Handmatig bijwerken" in het abonnement. Bij de volgende uitrol blijft die
  omgeving op het vorige image, tot iemand in Beheer op "Nu bijwerken" klikt of tot er vier weken voorbij zijn. Zet X
  er dus binnen die vier weken op.

### Nagaan wat waar staat

```bash
# welke versies in het image gaan
gh api repos/OpenAECStudio/openaec-bench/contents/externe-apps.txt?ref=bouw/beheer-mvp -q .content | base64 -d
gh api repos/OpenAECStudio/openaec-supercloud/contents/images/bench/externe-apps.txt -q .content | base64 -d
# de laatste uitrol
gh run list -R OpenAECStudio/openaec-bench -w "Uitrol staging" -L 3
# wat er op één site staat
gh workflow run bench-opdracht.yml -R OpenAECStudio/openaec-bench -f opdracht='--site <site> list-apps'
```

Kijk vóór elke uitrol naar de laatste runs en naar de tip van de branch: rol nooit iets ouds over iets nieuws heen.

## Proefdraaien voor je uitrolt

Een omzetting van een bestaande site probeer je eerst op een kopie:

1. Maak op de ontwikkelbench een site met wat er nu in productie staat (ERPNext, de oude Y en Z) en maak een backup.
2. Zet de backup terug, installeer `hrms` en `openaec_bouw`, en draai `migrate`. Beide moeten zonder fout eindigen.
3. Controleer: het aantal `xyz_`-velden, dat er geen velden van de oude klantmodule op Company staan, en dat de
   gegevens er nog zijn (een project met adres, een relatie met contact en bankrekening).
4. Draai de tests op een schone site (`README.md`, Tests).

## Verder werken met een assistent

`CLAUDE.md` in de hoofdmap van elke repo (deze, Y-app-ERPNext, Z-Next) bevat de regels en de valkuilen; een assistent
leest die vanzelf. Een goede eerste opdracht op een nieuwe plek:

> Lees `README.md`, `CLAUDE.md` en `docs/hoe-het-werkt.md`. Kijk welke versie van `openaec_bouw` op `main` staat en
> welke in de bench is vastgezet, en vertel me wat er nog niet is uitgerold.

Wat je erbij nodig hebt: toegang tot de repo's (`gh auth login`), en voor lokaal testen een bench met Frappe 16,
ERPNext 16 en Frappe HR 16. Voor uitrollen is geen toegang tot de server nodig: dat loopt via de workflows hierboven.

Open wensen en de volgorde waarin ze aan de beurt komen, staan in `docs/routekaart.md`; het ontwerp van één model in
`docs/y-en-z-in-xyz.md`.
