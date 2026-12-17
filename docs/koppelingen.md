# Koppelingen met partijen van buiten

Stand 17 december 2026 (OpenAEC Bouw 0.14.20). Dit zijn de onderdelen die een partij van buiten vragen: een bank,
een toegangspunt, een pakket, de Belastingdienst, een sensor. Elk is gebouwd tot waar het zonder die partij kan; hier
staat per onderdeel wat er werkt, wat er nog ontbreekt en wie dat moet leveren.

| Onderdeel | Werkt nu | Ontbreekt | Wie levert dat |
|---|---|---|---|
| Meetpunten | Waarden insturen met een sleutel, grenzen bewaken, melding of storing, grafiek | Niets; een sensor of gebouwbeheersysteem moet de waarden sturen | De installateur of de leverancier van de sensoren |
| Loonkoppeling | Aanlevering per periode als CSV, loonjournaalpost terug als concept | Een rechtstreekse stekker naar één pakket | Een account bij het loonpakket (Nmbrs, Loket, AFAS) |
| Boekhoudpakket | Relaties, rekeningschema met RGS en boekingen als bestanden; verder waar de vorige export ophield | Rechtstreeks boeken via de API, betalingen terug | Per pakket een ontwikkelaarsaccount en een geregistreerde app; bij Exact een toets door Exact |
| Peppol | Peppol-ID's, klaarzetten, versturen naar en ontvangen van een toegangspunt in één vaste vorm | Een toegangspunt, en de vertaler van zijn API naar die vorm | Een gecertificeerd Peppol-toegangspunt (contract per bedrijf of één voor de SuperCloud) |
| Digipoort | De btw-aangifte zelf, met de rubrieken | Het indienen: de aangifte in XBRL, getoetst tegen de taxonomie van het jaar, en de verbinding | Een PKIoverheid-certificaat per bedrijf, en toegang tot de proefomgeving van Digipoort |
| Website | Pagina's per bedrijf op `/w/<naam>`, eigen sjabloon publiceren met een sleutel | Het eigen domein; de haak die na een push publiceert | De SuperCloud: de ingang en de Git-server van de omgeving |
| Eigen app | Niets | Eigen Python van een klant draaien | De SuperCloud: een eigen bench per klant |
| Incasso | Batch en bestand (pain.008) | Aanbieden gebeurt met de hand in het bankportaal | De bank: een incassocontract en de incassant-ID |

## Meetpunten

Een meetpunt heeft een sleutel. Wie de sleutel heeft, kan alleen dat meetpunt vullen en niets lezen.

    POST /api/method/openaec_bouw.meetpunten.meet
    Content-Type: application/json

    {"sleutel": "<sleutel>", "waarde": 21.4}

Met `"tijd": "2026-12-17 08:00:00"` erbij is het een waarde van eerder. Een reeks in één keer gaat naar
`openaec_bouw.meetpunten.meet_reeks` met `"waarden": [["2026-12-17 08:00:00", 21.4], …]`, hoogstens 2000 per keer.
Er geldt een grens van 600 losse waarden en 60 reeksen per minuut per afzender.

## Loonkoppeling

De aanlevering is één CSV met puntkomma's en deze kolommen:

    personeelsnummer;naam;soort;code;omschrijving;van;tot;aantal;eenheid;bedrag

`soort` is `week` (codes `UREN`, `VERLOF`, `FEESTDAG`, `KM`, `ONKOSTEN`), `verlof` (de verlofsoort) of `mutatie`
(`IN`, `UIT`, `CONTRACT`). Alleen goedgekeurde weekstaten gaan mee. De loonjournaalpost komt terug als
`rekening;omschrijving;debet;credit`, met het rekeningnummer uit het rekeningschema.

## Boekhoudpakket

De export is een zip met `relaties.csv`, `rekeningen.csv` en `boekingen.csv`. Een boekingsregel heeft het dagboek
(`VRK`, `INK`, `BANK`, `MEM`), de datum, het boekstuk, het rekeningnummer, de RGS-code, debet, credit, de relatie, de
kostenplaats, het project en de omschrijving. Twee administraties met een ander rekeningschema vinden elkaar via de
RGS-code.

## Peppol

Het gesprek met het toegangspunt heeft één vorm. Een toegangspunt met een eigen API krijgt een vertaler ertussen; die
vertaler hoort bij de SuperCloud, niet bij deze app.

Versturen, van de omgeving naar het toegangspunt:

    POST <adres van het toegangspunt>/verzenden
    Authorization: Bearer <sleutel van het bedrijf>

    {"afzender": "0106:12345678", "ontvanger": "0106:87654321", "kenmerk": "<factuurnummer>", "document": "<UBL, base64>"}

    → {"id": "<kenmerk van het toegangspunt>"}

Ontvangen, van het toegangspunt naar de omgeving:

    POST /api/method/openaec_bouw.peppol.ontvang
    Authorization: Bearer <sleutel van het bedrijf>

    {"ontvanger": "0106:12345678", "afzender": "0106:87654321", "document": "<UBL, base64>"}

Het adres moet met `https://` beginnen. De sleutel staat versleuteld in de Bedrijfsinstellingen.

## Eigen variant van de website

De Git-server publiceert na een push het sjabloon en de stijl, met de sleutel van de variant van het bedrijf:

    POST /api/method/openaec_bouw.website.publiceer
    Content-Type: application/json

    {"sleutel": "<sleutel>", "sjabloon": "<inhoud van pagina.html>", "stijl": "<inhoud van stijl.css>", "versie": "<commit>"}

Een sjabloon dat op proef een fout geeft, wordt geweigerd (417 met de fout); de vorige versie blijft staan. Het
sjabloon krijgt `bedrijf`, `menu`, `pagina`, `paginas`, `start`, `adres`, `portaal_url`, `intranet_url`, `tekst`,
`taal` en `stijl`; het standaardsjabloon in `templates/website/` is het voorbeeld. De haak in de Git-server die dit
verzoek stuurt, hoort bij de SuperCloud en is er nog niet.

## Digipoort

Niet gebouwd. Een aangifte indienen is een wettelijke handeling: een fout raakt de aangifte van het bedrijf. De
aangifte moet als XBRL volgens de taxonomie van het aangiftejaar, en die is alleen te toetsen tegen de proefomgeving
van Digipoort, waarvoor een PKIoverheid-certificaat nodig is. Tot dan neemt het bedrijf de cijfers van de btw-aangifte
over in het portaal van de Belastingdienst.
