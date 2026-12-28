# Werving en sollicitatiegesprekken

Een functie met sollicitanten, hun score ten opzichte van het functieprofiel, een assessment erbij, de datum van het
gesprek en de vervolgacties met bij wie ze liggen. Sinds 0.15.5; de code staat in `werving.py`.

## Wat Frappe HR al heeft

| Begrip | Doctype | Wat Origin erbij zet |
|---|---|---|
| Functie en functieprofiel | `Designation`, met de competenties in **Vaardigheden** (Designation Skill) | taken, verantwoordelijkheden en kwalificaties (`functiehuis.py`) |
| Vacature | `Job Opening` | niets |
| Sollicitant | `Job Applicant` | de match en de volgende actie (`xyz_…`) |
| Gesprek | `Interview`, met datum, tijd, soort gesprek en interviewers | de vervolgacties (`xyz_vervolgacties`) |
| Beoordeling per interviewer | `Interview Feedback`, met een score per competentie (Skill Assessment) | niets |
| Assessment | — | eigen doctype **Assessment** |

Een soort gesprek (`Interview Type`) heeft een verwachte set competenties; die toont het beoordelingsvenster van een
gesprek. Zet daar de competenties van de functie in, dan scoren de interviewers op het functieprofiel. In de demo heeft
elke functie een eerste en een tweede gesprek als soort.

## De match met het functieprofiel

Per competentie van de functie het gemiddelde van alle scores uit **ingediende** beoordelingen en assessments; daarna
het gemiddelde over de competenties die een score hebben. Een score is nul tot één (de sterren van Frappe HR); in de
match staat het als percentage.

- Een competentie zonder score telt **niet** mee en staat apart als *nog niet beoordeeld*. Zo trekt een gesprek dat
  maar een deel van het profiel raakte de match niet omlaag; wie wil zien hoe volledig het beeld is, kijkt naar het
  aantal beoordeelde competenties (bijvoorbeeld 3 van 5).
- Een lege ster (nul) telt als niet beoordeeld.
- Een score op een competentie die niet bij de functie hoort, staat op het formulier als *buiten het functieprofiel* en
  telt niet mee.
- Een concept telt niet; annuleren haalt de scores weer weg.

Op de sollicitant staan de match, het aantal beoordeelde competenties, de datum van het laatst geplande gesprek en de
eerstvolgende open actie. Ze worden bijgewerkt bij het indienen en annuleren van een beoordeling of assessment, bij
elk opslaan van een gesprek en als de functie van de sollicitant verandert. Het formulier toont per competentie een
balk met de score, zodat je ziet waar iemand sterk en zwak is.

## Assessment

Een toets van buiten of een praktijkproef: soort (persoonlijkheid, capaciteiten, vakkennis, praktijkproef,
referentiecheck, anders), aanbieder, datum, uitslag (geschikt, twijfel, niet geschikt), scores per competentie, advies
en het rapport als bijlage. Vacature, functie en bedrijf komen van de sollicitant. De scores beginnen met de
competenties van de functie. Indienen vraagt een uitslag; pas dan tellen de scores mee. Maken via de knop *Maken →
Assessment* op de sollicitant.

## Vervolgacties

Onder elk gesprek een tabel: actie, wie (een gebruiker), uiterlijk, status (open of gedaan) en een opmerking. De tabel
blijft te wijzigen nadat het gesprek is ingediend.

- Elke open actie is een **ToDo** van Frappe voor die gebruiker, met het gesprek als referentie. Ze staat daarmee in de
  toewijzingen van het gesprek, in de takenlijst van de gebruiker en in Nog te doen, met een melding. Kan de gebruiker
  het gesprek niet lezen, dan wordt het met hem gedeeld.
- **Gedaan** sluit de ToDo. Een **verwijderde** regel annuleert haar, net als een **geannuleerd** gesprek. Een
  **andere persoon** krijgt een nieuwe ToDo en de oude vervalt.
- Wie de ToDo zelf **sluit** of heropent, zet de actie op Gedaan of Open.
- Het gesprek is de bron: een open actie waarvan de toewijzing van buitenaf is weggehaald, gaat bij het volgende
  opslaan van het gesprek weer open. Verwijder de regel of zet haar op Gedaan om haar te laten vallen.

## Het overzicht Werving

Rapport **Werving** (HR Manager, HR User, System Manager): per vacature de sollicitanten met status, match, het aantal
beoordeelde competenties en welke nog niet, het aantal gesprekken, het laatste en het volgende gesprek, de uitslag van
het laatste assessment en de open vervolgacties met bij wie. Filters: bedrijf, vacature, functie en status. Per
vacature staat de beste match bovenaan; een klik op de sollicitant opent hem.
