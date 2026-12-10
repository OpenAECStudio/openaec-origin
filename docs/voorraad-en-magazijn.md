# Voorraad en magazijn: scannen op de bouw, bestellen op kantoor

Stand 10 december 2026. Alle vijf de stappen zijn gebouwd (stap 1 in 0.9.0, de rest in 0.14.12); wat er nog niet is, staat onder Stappen. Een module van XYZ, **Voorraad en magazijn**, die een bedrijf aan
of uit zet. Aan: het magazijn op de werf en de container op de bouwplaats zijn met de telefoon te bedienen, en
kantoor ziet op elk moment wat er ligt, wat het waard is, wat er per project is verbruikt en wat er besteld moet
worden. Uit: er verandert niets; het rustige menu houdt voorraad uit beeld zoals nu.

Naast de module is er een schakelaar per **bedrijf**: in de Bedrijfsinstellingen staat of een bedrijf voorraad
bijhoudt. In een groep houdt de aannemer een werf en containers aan, en de holding of het ingenieursbureau niets;
die kopen in op het project. Alleen de magazijnen van bedrijven die voorraad bijhouden doen mee.

## Het verhaal in het kort

Een project van 120 woningen krijgt bij de start een zeecontainer als magazijn, met een standaardvoorraad schroeven,
lijm, kit en plaatmateriaal. De timmerman pakt een doos, scant de streepjescode met zijn telefoon en legt de telefoon
weer weg: de voorraad van die container is drie lager en het verbruik staat op het project. Raakt iets op, dan vraagt
de voorman het aan, of het besteladvies doet dat voor hem. Inkoop spaart de regels op een bestellijst en stuurt eens
per week per leverancier een bestelling. Komt de pallet binnen, dan scant wie hem aanneemt één doos en weet het
systeem bij welke bestelling de levering hoort.

## Artikel en product

Dit onderscheid is de kern, en het is waar een gewoon voorraadpakket op de bouw vastloopt.

| | Wat | Voorbeeld | In ERPNext |
|---|---|---|---|
| **Artikel** | Wat je nodig hebt. Hierop staat de voorraad, de waarde en het verbruik | Spaanplaatschroef 4x40 RVS | `Item` (voorraadartikel) |
| **Product** | Wat je koopt en scant: een verpakking van een merk bij een leverancier | Spax 4x40 A2, doos 200, bij leverancier X | Nieuw: `Voorraadproduct` |

Een artikel heeft meerdere producten, ook die van vroeger. Een product heeft een EAN-code, een merk, een
leverancier met diens artikelnummer, een verpakking (doos van 200) en de laatste inkoopprijs. Scannen vindt het
product en daarmee het artikel; de voorraad telt in de eenheid van het artikel (200 stuks, of 1 doos: dat kiest het
bedrijf per artikel). Zo kan inkoop van merk of leverancier wisselen zonder dat de voorraad in tweeën valt, en ziet
iedereen bij het bestellen wat er eerder is gekocht en tegen welke prijs.

De EAN-code komt ook als `Item Barcode` op het artikel te staan, zodat de schermen van ERPNext zelf hem herkennen.

## Wat er al is en wat erbij komt

ERPNext heeft het boekhoudkundige deel van voorraad compleet. De module bouwt daar geen tweede voorraad naast; zij
voegt toe wat een bouwplaats nodig heeft en ERPNext niet heeft.

| Uit het verhaal | In ERPNext | Wat de module toevoegt |
|---|---|---|
| Magazijn, container op het project | `Warehouse`, als groep per vestiging | Een magazijn hoort bij een project; een **standaardvoorraad** (sjabloon) vult een nieuwe container in één keer |
| Pakken en afboeken | `Stock Entry` (uitgifte) met project | De scanner: één scan, aantal, klaar |
| Voorraad en waarde nu | Voorraadsaldo, grootboek voorraad | Een overzicht per magazijn en per project dat op een telefoon past |
| Verbruik per project | Uitgifte met project telt mee in de projectkosten | Overzicht verbruik tegen **budget** per project |
| Aanvraag van de bouw of van kantoor | `Material Request` | Aanvragen vanuit de scanner; status zichtbaar voor de aanvrager |
| Besteladvies | Bestelniveau per artikel en magazijn | Advies uit het werkelijke verbruik, niet alleen uit een vast minimum |
| Bestellijst, eens per week versturen | `Purchase Order` | De **bestellijst**: regels opsparen, per leverancier bundelen, in één keer versturen |
| Levering aannemen | `Purchase Receipt` | Scan één product: de openstaande bestelling komt vanzelf; aantallen afvinken |
| Tellen | `Stock Reconciliation` | De **telronde**: meerdere mensen tegelijk, live zien wat geteld is, teladvies |
| Partij zonder prijs | Waardering nul | Melding **ongewaardeerde partij** bij de beheerder, die een prijs geeft |
| Wie mag op welk project | `User Permission` | Per medewerker de projecten en magazijnen waarop hij mag boeken |
| Historie | Voorraadmutaties | Per artikel en per product: wie, wanneer, waar, voor welk project |

## De scanner

Een webapp die zich als app laat installeren (Android: knop "installeren"; iPhone: delen, zet op beginscherm). Geen
winkel nodig. Zij staat op de omgeving zelf, onder `/magazijn`, en logt in met het account van de omgeving.

| Scherm | Wat je doet |
|---|---|
| **Pakken** | Kies je project (onthouden), scan, aantal, klaar. Meerdere scans achter elkaar zonder terug te gaan |
| **Terugleggen** | Hetzelfde, andersom |
| **Aanvragen** | Scan of zoek, aantal, voor welk magazijn; je ziet wat er nog ligt en wat al onderweg is |
| **Levering** | Scan een product; kies de bestelling als er meer dan één openstaat; vink regels af; verschil melden |
| **Tellen** | Doe mee aan een telronde; scan, tel, volgende; je ziet wat collega's al geteld hebben |
| **Verplaatsen** | Van werf naar container of van container naar container |

Regels voor het ontwerp:

- **Onbekende code**: verder scannen, of het product meteen aanmaken (kies het artikel of maak een nieuw). Dit is de
  nooduitgang; normaal ligt er niets in een magazijn dat niet is ingeboekt. Een zo aangemaakt product zonder prijs
  wordt een ongewaardeerde partij en komt bij de beheerder.
- **Geen bereik**: de scanner bewaart wat je scant en stuurt het zodra er weer verbinding is. Je ziet wat nog wacht.
  Een telling of uitgifte gaat zo niet verloren in een kelder of een stalen container.
- **Eén hand, vuile handen**: grote knoppen, het aantal met plus en min, de camera blijft open tussen twee scans.
- **Niets te leren**: wie alleen pakt, ziet alleen Pakken en Aanvragen.

## Kantoor

In ERPNext een werkruimte **Voorraad en magazijn** en een werkscherm met vier tabbladen.

- **Overzicht**: per magazijn wat er ligt en wat het waard is; wat onder het minimum zit; ongewaardeerde partijen;
  openstaande aanvragen en leveringen.
- **Bestellen**: het besteladvies (artikel, magazijn, wat er ligt, verbruik per week, voorstel) en de bestellijst.
  Op een adviesregel kies je het product (de eerdere staan erbij met prijs en leverancier) en het aantal, en zet je
  hem op de lijst. De lijst verstuur je per leverancier: een inkooporder als pdf per mail, met een kopie in het
  project. Een leverancier met een webwinkel of een koppeling krijgt later een directe bestelling.
- **Tellen**: een telronde starten (welke magazijnen, welke artikelen, wie doet mee), de voortgang live, de
  verschillen bekijken en goedkeuren. Goedkeuren boekt het verschil. **Teladvies**: wat het langst niet geteld is,
  wat veel beweegt, en waar de vorige telling een groot verschil gaf.
- **Projecten**: per project wat er is verbruikt, in geld en per artikelgroep, tegen het budget.

## Afspraken die vooraf goed moeten staan

Voorraad is in ERPNext streng: na de eerste mutatie zijn eenheid en waarderingsmethode niet meer te veranderen. De
module zet ze daarom bij het aanzetten, en vraagt alleen wat een bedrijf echt moet kiezen.

- **Waardering**: gemiddelde inkoopprijs. Zo ook in het demonstratiebedrijf.
- **Verbruik op het project**: een uitgifte boekt de waarde van voorraad naar de projectkosten. Het bedrijf kiest
  per magazijn of dat zo is, of dat het magazijn een **grijpvoorraad** is: bij aankoop al kosten, pakken zonder
  boeking, verbruik uit de telling. Voor schroeven en kit in een container is dat vaak genoeg; scannen kan dan nog
  steeds, als hulp bij het bestellen.
- **Negatieve voorraad** staat uit. Scant iemand meer dan er ligt, dan gaat de boeking door als melding en niet als
  fout: de timmerman wordt niet tegengehouden, kantoor ziet dat de voorraad niet klopt.
- **Wie boekt**: de scanner boekt als de ingelogde medewerker, binnen diens projecten en magazijnen.

## Koppelingen

- **Mail**: bestellingen gaan via de mail van de omgeving (zie de koppeling met een externe mailserver in Beheer).
- **Boekhoudpakket**: projecten komen uit het pakket van het bedrijf en het verbruik gaat erheen als journaalpost.
  Dat loopt via de koppelingen van 0.10 (Exact Online, AFAS, Twinfield) en is geen onderdeel van deze module.
- **Leveranciers**: prijslijsten en artikelbestanden van de groothandel inlezen (artikel, EAN, verpakking, prijs).
  Eerst als bestand; daarna per groothandel een koppeling.
- **Materieel**: gereedschap met een code volgt hetzelfde spoor (wie heeft het, waar is het) en komt in de module
  Materieel.

## Stappen

| Stap | Wat | Versie |
|---|---|---|
| 1 | Module aan en uit; `Voorraadproduct`; magazijn bij een project met standaardvoorraad; de scanner met Pakken, Terugleggen en onbekende code; overzicht per magazijn | 0.9.0, gebouwd |
| 2 | Aanvragen, besteladvies, bestellijst en een inkooporder per leverancier; Levering in de scanner | 0.14.12, gebouwd |
| 3 | Telronde met meerdere mensen, teladvies, ongewaardeerde partij | 0.14.12, gebouwd |
| 4 | Verbruik per project tegen budget; werken zonder bereik; verplaatsen | 0.14.12, gebouwd |
| 5 | Prijslijsten van leveranciers inlezen (csv en Excel) | 0.14.12, gebouwd |

Nog niet gebouwd uit dit ontwerp: de **grijpvoorraad** per magazijn (pakken zonder boeking), **rechten per project**
voor de scanner (nu geldt de rol), het **mailen** van de inkooporder vanuit de bestellijst (de order staat klaar in
ERPNext en gaat daar de deur uit), en een **koppeling per groothandel** (nu een bestand).

Elke stap is bruikbaar zonder de volgende. Stap 1 komt eerst op de modelomgeving en in het demonstratiebedrijf: de
houthandel heeft al magazijnen en een grijpvoorraad, de aannemer krijgt een container op een project.

## Wat nog niet beslist is

- **Eenheid van schroeven**: per stuk of per doos. Voorstel: per doos, met het aantal per doos op het product.
- **De scanner in de Y-app**: de scanner staat eerst op zichzelf onder `/magazijn`. Als XYZ en de Y-app samengaan
  (0.12), wordt het een onderdeel daarvan.
- **Etiketten**: een eigen code voor wat geen EAN heeft (hout op lengte, eigen zaagwerk). Voorstel: de module drukt
  een etiket met een QR-code per artikel en magazijnlocatie.
