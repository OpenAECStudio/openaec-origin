# Lokalisaties: wat gedeeld is en wat bij een land hoort

XYZ is begonnen voor de Nederlandse bouw. Het meeste ervan is niet Nederlands: een weekstaat, een magazijn op de
bouwplaats, materieel met een keuring en een projectbewaking werken in elk land hetzelfde. Dit stuk zegt wat gedeeld
is, wat bij Nederland hoort, hoe de app dat onderscheid maakt en hoe een ander land erbij komt.

## Twee dingen die los van elkaar staan

- **Taal** is van de gebruiker. De app is in het Nederlands geschreven en volgt de taal van ERPNext; Engels is
  compleet (`translations/en.csv`, bewaakt door `test_vertaling`). Een andere taal is een bestand erbij.
- **Land** is van het bedrijf. Het is het land dat bij het bedrijf in ERPNext staat. Een Duitse aannemer met Engelse
  schermen krijgt de gedeelde onderdelen in het Engels, en de Nederlandse onderdelen niet.

## Wat gedeeld is

| Tak | Gedeeld |
|---|---|
| Bedrijf en inrichting | Modules, het rustige menu, Bedrijfsinstellingen, een groep met meerdere bedrijven, mogelijkheden per bedrijf |
| Projecten | Projecttypes en fasen, projectbewaking, onderhanden werk, vergaderverslagen (ook ingesproken), werkplekinspecties, incidenten, certificaten |
| Financiën | Bankafschriften (CAMT.053), SEPA-betaalbestand, UBL in en uit |
| Personeel | De weekstaat met goedkeuren en doorbelasten, kilometers en onkosten, de bedrijfskalender |
| Voorraad en inkoop | Het magazijn met de scanner, bestellen, tellen, materieel, handel |
| Klanten, website | Klantenportaal, intranet, handboek, huisstijl |
| Vastgoed en beheer | Locaties, gebouwen, ruimten en installaties, IFC, keuringen |
| Codes | QR-stickers en streepjescodes |

SEPA, CAMT.053 en UBL zijn Europees en staan daarom bij gedeeld.

## Wat bij Nederland hoort

In `mogelijkheden.json` hebben deze onderdelen `"land": "NL"`:

| Onderdeel | Waarom Nederlands |
|---|---|
| Rekeningschema met RGS | het Referentie GrootboekSchema |
| Btw: codes, aangifte, opgaaf ICP, Digipoort | de aangifte van de Belastingdienst |
| Auditfile (XAF) | het Nederlandse formaat |
| G-rekening en Onderaanneming | de Wet ketenaansprakelijkheid |
| Kwaliteitsborging | de Wet kwaliteitsborging voor het bouwen |
| Vergunningen | de Omgevingswet |
| Cao's en arbeidscontract, verlof in uren, loon, loonkoppeling | Nederlands arbeidsrecht en Nederlandse cao's |

De **stamgegevens** van een module zijn ook nog Nederlands van inhoud: de soorten keuringen noemen NEN-normen, de
soorten certificaten VCA en BHV. De onderdelen zelf zijn gedeeld; een ander land vult ze met eigen stamgegevens.

## Hoe de app het onderscheid maakt

Een onderdeel met `land` geldt, met alles wat eronder hangt, alleen voor een bedrijf in dat land.

- In het scherm **Mogelijkheden** staat het land bij het onderdeel. Bij een bedrijf in een ander land staat er
  *Alleen in NL* en is het niet aan te zetten.
- Het **menu** en het overzicht Bouwbedrijf laten het bij zo'n bedrijf weg.
- `mogelijkheden.staat_aan(pad, bedrijf)` zegt nee; code die iets alleen voor Nederland doet, vraagt het daar.
- Een bedrijf zonder land telt overal mee: er verdwijnt niets tot het land is ingevuld.

In een groep met een Nederlandse en een Duitse dochter ziet elk bedrijf dus zijn eigen deel.

## De stand per land

Niet elk land is even ver. `landen` in `mogelijkheden.json` zegt het per landcode:

- **compleet**: de eigen onderdelen van het land zijn er. Dat is nu alleen Nederland.
- **basis**: elk land dat er niet staat. Alles wat voor elk land geldt werkt (projecten, uren, voorraad, portaal, KAM);
  wat per land verschilt (belasting, rekeningschema, personeel en loon) komt uit standaard ERPNext.

Het scherm **Mogelijkheden** toont dit bovenaan, per land van de bedrijven op de omgeving. Bij een land met de basis
staat erbij welke onderdelen andere landen wel hebben en dit land nog niet.

## Een land erbij

1. **Stamgegevens**: een module per land voor wat verschilt (`modules/<land>_<onderwerp>.json`): het
   rekeningschema, de belastingcodes, de soorten keuringen en certificaten.
2. **De boom**: de onderdelen van dat land krijgen `"land": "<code>"`. Wat twee landen delen, krijgt een lijst.
3. **Taal**: een bestand `translations/<taal>.csv`, als de taal er nog niet is.
4. **Code**: wat alleen voor dat land rekent, staat in een eigen bestand en vraagt `staat_aan`.
5. **De stand**: is het land af, dan krijgt het `"stand": "compleet"` onder `landen`.

## Wat nog niet gescheiden is

- De **code** van de Nederlandse onderdelen staat nog tussen de gedeelde code (`boekhouding.py`, `sepa.py`,
  `onderaanneming.py`, `personeel.py`). Ze doen niets voor een bedrijf buiten Nederland, maar ze zijn nog niet in een
  eigen map gezet.
- De **basis** bij de installatie zet nog het Nederlandse rekeningschema en de Nederlandse btw-codes, ongeacht het
  land van het bedrijf. Voor een ander land moet de installatie eerst naar het land kijken.
- De **eigen doctypes** hebben Nederlandse namen (Weekstaat, Werkplekinspectie). In het Engels heten ze in het scherm
  Engels; in de database en in de API blijft de naam Nederlands.
- Het **demonstratiebedrijf** is Nederlands.
