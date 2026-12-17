# Kopersbegeleiding en wijzigingen met goedkeuring

Stand 16 december 2026: de eerste versie is gebouwd (OpenAEC Bouw 0.14.17). Code: `kopers.py`, het werkscherm
`/desk/kopers` en het klantenportaal.

## Het verhaal

Een woonwijk heeft een **moedermodel** per woningtype. Bouwnummer 102 is een woning van type C. Type C heeft een
optielijst: een uitbouw, een dakkapel, drie keukens, een badkamer. De kopersbegeleider zit met de koper aan tafel en
kiest wat die wil. Daarna zegt de koper: die wandcontactdoos wil ik zestig centimeter naar links. De begeleider wijst
de doos aan in het model, zegt hoeveel hij verschuift, en legt dat vast als wens.

Zo'n wens is nog niet definitief. Er moet een prijs voor komen, de koper moet akkoord geven, en misschien de
projectleider ook. Pas als aan alle voorwaarden is voldaan, hoort de wijziging bij het model van dat bouwnummer.

Dat is hetzelfde idee als bij een wijziging in Git: iemand stelt iets voor, anderen keuren het goed, en dan pas staat
het in de hoofdlijn. Het geldt niet alleen voor kopers. Het model van een betonleverancier komt binnen als voorstel
en wordt pas het model van het gebouw als de constructeur en de architect akkoord zijn.

## De onderdelen

| Onderdeel | Wat |
|---|---|
| **Woningtype** | Per project: de naam, de basisprijs en het moedermodel (een IFC-bestand) |
| **Kopersoptie** | Een regel van de optielijst van een type: prijs, categorie, sluitingsdatum en keuzegroep |
| **Bouwnummer** | Een woning van één type, met een koper; draagt de koopsom en wat er definitief bij is gekomen |
| **Wijziging** | Alles wat van het moedermodel afwijkt: een gekozen optie, een eigen wens of een model van een andere partij |
| **Goedkeuringsregel** | Per soort wijziging: moet er eerst een prijs komen, en welke partijen geven akkoord |

Opties met dezelfde **keuzegroep** sluiten elkaar uit: van de drie keukens kiest de koper er één. Na de
**sluitingsdatum** kan alleen wie de verkoop beheert een optie nog kiezen.

## Van voorstel naar definitief

    Concept → (Wacht op prijs →) In goedkeuring → Goedgekeurd      of: Afgewezen, Vervallen

- De **regel** van het moment van aanmaken bepaalt de voorwaarden. Een regel van het project gaat voor de algemene.
  Zonder regel is een ingediende wijziging meteen definitief.
- Een optie uit de lijst heeft haar **prijs** al. Een eigen wens krijgt er een van wie de verkoop beheert of van de
  calculator die in de regel staat. Verandert de prijs tijdens de goedkeuring, dan begint het akkoord opnieuw.
- Elke **partij** tekent haar eigen regel. Staat er een naam bij, dan tekent alleen die persoon. Zonder naam tekent
  wie de verkoop of het project beheert namens de partij; dat staat erbij. De koper tekent in het portaal, of de
  begeleider tekent namens hem wat hij op papier tekende.
- Een partij die niet **verplicht** is, mag akkoord geven maar houdt niets tegen.
- Eén **afwijzing** sluit de wijziging; er moet een reden bij.
- Onderweg verandert de **inhoud** niet meer: de prijs en het akkoord gaan over wat er stond. Wie iets anders wil,
  trekt de wijziging in en maakt een nieuwe.

## Het model

Het model van een bouwnummer is het moedermodel van zijn type met de goedgekeurde wijzigingen erop. In het scherm
staat een onderdeel dat definitief is verschoven op zijn nieuwe plek; een voorstel is oranje.

Een goedgekeurde **modelwijziging** met een doel wordt het model van dat gebouw in Vastgoed.

## Het portaal

De koper met toegang tot het project ziet zijn bouwnummer: de koopsom, wat hij koos, wat het kost, wat definitief is
en wat nog niet. Bij een wijziging die op hem wacht, staan de knoppen Akkoord en Niet akkoord. Via een verborgen link
zonder inloggen staan er geen prijzen.

## Wat er nog niet is

- **Het IFC-bestand zelf verandert niet.** De wijzigingen liggen als lagen over het moedermodel. Een bestand per
  bouwnummer met de wijzigingen erin geschreven is de volgende stap.
- **Een optie verandert het model niet.** Een uitbouw of dakkapel staat in de lijst met een prijs; de vorm ervan
  verschijnt nog niet in het model.
- **Alleen verschuiven.** Een onderdeel weghalen, toevoegen of vervangen kan als wens in tekst, niet in het model.
- **De koper kiest niet zelf.** In het portaal ziet hij en geeft hij akkoord; kiezen doet de begeleider.
- **Geen meerwerkfactuur.** Het bedrag staat op het bouwnummer; een opdracht of factuur wordt er nog niet van gemaakt.
- **Het model van de hele wijk** (alle bouwnummers op hun kavel in één beeld) is er nog niet.
