# CLAUDE.md

Lees eerst `README.md`: daar staat waar alles staat, hoe de app in elkaar zit en hoe je begint.

Wat je daarnaast moet weten als je hier met een assistent aan werkt:

- **Eén model in X.** Y en Z zijn schermen; een nieuw gegeven hoort in `apps/openaec_bouw`, niet in Y of Z.
- **Eerst native.** Zoek of ERPNext of Frappe HR het veld of het record al heeft voordat je iets toevoegt.
- **`xyz_`.** Elk eigen veld op een standaard-doctype krijgt dat voorvoegsel en staat in de `VELDEN` van een onderdeel;
  daarna `laag.schrijf_json()`.
- **Nederlands is de brontaal, Engels de vertaling.** Elke tekst die een gebruiker leest, gaat door `_()` of `__()` en
  krijgt een regel in `translations/en.csv`; `test_vertaling` bewaakt dat (`vertaling.ontbreekt` zegt wat mist).
- **Deze repo is openbaar.** Geen namen van klanten of personen, geen e-mailadressen. Controleer dat ook in tests en
  commitberichten.
- **`apps/y_next` en `apps/z_next` hier zijn een oude kopie.** Wijzig Y in `OpenAEC-Foundation/Y-app-ERPNext` en Z in
  `OpenAEC-Foundation/Z-Next`.
- **Uitrollen gebeurt niet vanuit deze repo.** Een tag hier doet niets tot de bench ernaar wijst. Vraag altijd voor je
  iets uitrolt of een PR merget.

Valkuilen die al tijd hebben gekost:

- Een standaard-doctype hernoemen mag in Frappe alleen in een patch of in de ontwikkelmodus; na `install-app` loopt
  code niet als patch (`patches/y_naar_het_model.py` zet de vlag zelf).
- `frappe.db.rename_column` faalt als de kolom er niet is, en de kolommencache kan verouderd zijn: `laag.kolom()` kijkt
  in `information_schema`.
- `create_custom_fields` weigert een wissel van Select naar Link; zet dan het Custom Field-record rechtstreeks.
- Fixtures worden gesynchroniseerd vóór de `after_migrate`-hooks, en die hooks lopen in de volgorde waarin de apps
  zijn geïnstalleerd.
- `Timesheet Detail` heeft in ERPNext 16 geen `is_billed`; daarom bestaat `xyz_gefactureerd`.
- Een site met veel eigen velden op Company loopt tegen "Row size too large" aan; instellingen horen in
  Bedrijfsinstellingen.
