# Website, klantenportaal en intranet per bedrijf, en er zelf op bouwen

Stand 3 december 2026. Stap 1 (intranet en huisstijl) is gebouwd in 0.10.0; de rest is ontwerp. Het klantenportaal bestaat (0.7.0, `docs/klantenportaal.md`); de
website per bedrijf en het intranet stonden als wens bij het demonstratiebedrijf (`docs/demonstratiebedrijf.md`, regel
16, en het intranet per bedrijf). Dit stuk maakt er één geheel van en voegt toe wat nieuw is: een bedrijf bouwt zijn
eigen variant, in de SuperCloud zelf.

## Het idee

Elk bedrijf heeft **één website** met vaste subpagina's. XYZ levert van elke pagina een standaard; die werkt zonder
iets in te stellen.

| Adres | Voor wie | Wat | Stand |
|---|---|---|---|
| `/` | iedereen | De website van het bedrijf: wie we zijn, projecten, contact | nieuw |
| `/portaal` | klanten | Volg je project of woning: voortgang, foto's, berichten | bestaat (0.7.0) |
| `/intranet` | medewerkers | Nieuws, collega's, kalender, snelkoppelingen naar uren, verlof en het magazijn | nieuw |
| `/magazijn` | magazijn en bouwplaats | De scanner | bestaat (0.9.0) |

Alles draait op de omgeving van het bedrijf, dus er is één inlog (de SuperCloud-inlog) en de pagina's lezen
rechtstreeks uit ERPNext. Een klant die is ingelogd op de website, is dat ook in het portaal; een medewerker ook op
het intranet.

In een groep met meer bedrijven heeft elk bedrijf zijn eigen website, met zijn eigen portaal en intranet eronder. De
omgeving weet aan het adres welk bedrijf het is.

## Het intranet

| Onderdeel | Wat | Waar het vandaan komt |
|---|---|---|
| **Nieuws** | Berichten met een foto, vastgepind of met een einddatum; van het bedrijf of van de groep | Nieuw doctype `Intranetbericht` |
| **Collega's** | Wie is wie, functie, telefoon, foto; nieuw in dienst, jarig | Medewerkers (Frappe HR) |
| **Kalender** | Feestdagen, collectieve dagen, bedrijfsuitjes | Bedrijfskalender (0.6) |
| **Handboek** | Werkinstructies en regelingen | Wiki of een map in Storage |
| **Voor jou** | Je verlofsaldo, verlof aanvragen, uren schrijven, je taken | Frappe HR en projecten |
| **Snelkoppelingen** | De scanner, het werkscherm, de assistent, wat het bedrijf er zelf bij zet | Bedrijfsinstellingen |

**Toegang.** Een medewerker ziet het intranet van het bedrijf waar hij in dienst is. Wie bij de holding werkt, ziet
het intranet van de holding; een bericht "voor de groep" staat op elk intranet. Een rol (Intranet: alle bedrijven)
geeft iemand toegang tot alle intranetten van de groep. Wie geen medewerker is, komt er niet in.

## Zelf aanpassen: drie treden

Het portaal van XYZ is de standaard. Een bedrijf dat iets anders wil, klimt zo ver als nodig is.

### Trede 1: instellen

Zonder code, in de Bedrijfsinstellingen (tabblad Website): logo, kleuren, de tekst op de voorpagina, welke onderdelen
van portaal en intranet aan staan. De huisstijl van het bedrijf geldt dan op alle subpagina's.

### Trede 2: een eigen variant, als repository op de Git-server

Op de Git-server van de omgeving staat een sjabloon-repository `xyz/website-standaard`: de sjablonen (HTML, CSS) van
de website, het portaal en het intranet zoals XYZ ze levert. Een bedrijf maakt er met "Gebruik dit sjabloon" zijn
eigen repository van, past aan wat hij wil, en koppelt die aan het bedrijf.

- **Een push publiceert.** De Git-server meldt de push aan de omgeving; die haalt de sjablonen op en zet ze live. Een
  tak `voorbeeld` verschijnt op een eigen voorbeeldadres, zodat je kijkt voor je publiceert.
- **Werken in de code-omgeving.** De repository opent in het tabblad Code van de assistent (OpenCode), met de
  sjablonen en een beschrijving van de gegevens erbij; de assistent past aan en pusht.
- **De variant bepaalt de vorm, niet de toegang.** Sjablonen krijgen hun gegevens van `openaec_bouw.portaal` en
  `openaec_bouw.intranet`, die al hebben gefilterd wat deze klant of medewerker mag zien. Een sjabloon kan dus niets
  tonen wat de standaard niet zou tonen. Sjablonen draaien in een eigen, kale sjabloonomgeving
  met alleen de aangereikte gegevens: geen bestanden, geen database, geen netwerk. De sjabloonomgeving van Frappe
  zelf is daarvoor te ruim (die geeft sjablonen toegang tot de database).
- **Terug kan altijd.** De omgeving bewaart welke versie live staat; een vorige versie terugzetten is één knop, en
  een kapot sjabloon valt terug op de standaard in plaats van een foutpagina.
- **Bijblijven.** Komt er een nieuwe versie van de standaard, dan ziet de eigenaar van een variant dat in zijn
  repository als een voorstel om samen te voegen.

### Trede 3: een eigen app op ERPNext

Wie meer wil dan een andere vorm (eigen gegevens, eigen logica, een portaal dat iets heel anders doet) bouwt een
**eigen Frappe-app**, in de SuperCloud zelf:

1. **Maken.** In Beheer → Apps: "Nieuwe app". Dat maakt een repository op de Git-server met een lege Frappe-app,
   klaar om te draaien, met het portaal van XYZ als voorbeeld erin.
2. **Bouwen.** In het tabblad Code werkt de eigenaar, of de assistent, aan de app. De code-omgeving heeft een eigen
   proefsite waar de app draait, zodat je ziet wat je bouwt zonder de echte administratie te raken.
3. **Pushen.** Een push naar de hoofdtak start de controle (installeert de app, draait haar tests, migreert een kopie)
   en, als die slaagt, een nieuwe versie.
4. **Publiceren.** De nieuwe versie komt op de omgeving: installeren of bijwerken, migreren, en terug naar de vorige
   versie als de migratie faalt. In Beheer staat welke versie draait en wat de vorige was.

**Wat hier eerst voor moet gebeuren.** Vandaag delen alle omgevingen één bench: dezelfde code en dezelfde processen,
met per omgeving een eigen database. Python van een klant in die bench kan bij de gegevens van elke andere omgeving.
Een eigen app met eigen Python kan daarom pas op een omgeving die haar **eigen bench** heeft: een eigen image met de
app erin en eigen processen. Dat is de eindopzet in cellen waar de SuperCloud al naartoe gaat; trede 3 hangt daaraan
vast. Tot die tijd is er een tussenvorm die wel op de gedeelde bench past:

- **Een app zonder eigen Python.** De repository bevat doctypes, webpagina's, sjablonen, afdrukvoorbeelden,
  werkstromen en scripts die in de afgeschermde omgeving van Frappe draaien (server- en clientscripts). De omgeving
  leest dat bij een push in, alleen op de eigen site. Daarmee is een eigen portaal met eigen gegevens te bouwen; wat
  niet kan, is vrije Python (eigen bibliotheken, bestanden, netwerk).
  Let op: Frappe noemt de afscherming van serverscripts zelf geen harde grens. Voor deze tussenvorm op de gedeelde
  bench aan gaat, hoort er een toets op wat zo'n script wel en niet kan bereiken.

## De boom van mogelijkheden

Er komt een tak **Website en portalen**: website per bedrijf, klantenportaal (verhuist hierheen uit Klanten),
intranet, eigen variant uit de Git-server, eigen app. Elk met zijn stand, zoals de rest.

## Stappen

| Stap | Wat | Waar |
|---|---|---|
| 1 (klaar, 0.10.0) | **Intranet** op `/intranet` met nieuws, collega's, kalender, voor jou en snelkoppelingen; toegang per bedrijf; huisstijl per bedrijf (logo, kleur) op portaal en intranet; verzonnen nieuws voor het demonstratiebedrijf | XYZ |
| 2 | **Website per bedrijf**: een voorpagina uit de Bedrijfsinstellingen met de subpagina's eronder; de omgeving kent het bedrijf aan het adres; per bedrijf een subdomein van de omgeving | XYZ; de subdomeinen vragen een wijziging aan de ingang van de SuperCloud (eigen plan) |
| 3 | **Eigen variant uit de Git-server**: de sjabloon-repository, koppelen aan een bedrijf, publiceren bij een push, voorbeeldadres, terugzetten | XYZ en Beheer (Git-dienst) |
| 4 | **App zonder eigen Python**: een repository met doctypes, pagina's en afgeschermde scripts die de omgeving inleest; "Nieuwe app" in Beheer; proefsite in de code-omgeving | Beheer en de code-omgeving |
| 5 | **Eigen Frappe-app met eigen Python**: bouwen, controleren en publiceren per omgeving met een eigen bench | de SuperCloud (cellen) |
| 6 | **Eigen domein en e-mailadressen per bedrijf** | de SuperCloud; een echte domeinnaam alleen na akkoord per domein |

Stap 1 en 2 zijn werk in deze app en kunnen nu. Stap 3 en 4 raken Beheer en de Git-server. Stap 5 wacht op de
omgeving met een eigen bench.

## Open vragen

1. **Wie mag een variant of app publiceren?** Voorstel: alleen de Eigenaar en Beheerder van de omgeving koppelen een
   repository; wie in die repository mag pushen, bepaalt de Git-server.
2. **De website: hoe ver?** Voorstel voor stap 2: één voorpagina met vaste blokken (over ons, projecten, contact).
   Meer pagina's komen vanzelf met een eigen variant (stap 3).
3. **Controle van een eigen app** (stap 5): alleen automatisch, of kijkt er de eerste keer iemand van OpenAEC mee?
4. **Kosten**: een eigen bench per omgeving kost meer dan een plek op de gedeelde. Hoort een eigen app bij Premium?
