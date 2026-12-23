# OpenAEC Origin

**ERPNext set up for construction.** One layer on top of ERPNext for the whole sector: from a sole trader and an
installation company to a large contractor, a timber merchant and an engineering firm. Accounting, projects and
staff remain those of ERPNext and Frappe HR; Origin adds what a construction company needs on top, in modules that can
be switched on or off per environment and per company.

**Open source under the MIT licence:** you may use, change and redistribute it, commercially too, as long as the
copyright notice and the licence stay with it ([`LICENSE`](LICENSE)). Origin was called XYZ while it was being built, after its three parts X, Y and Z; that name is still in the code
(`xyz_`) and in older documents. The screenshots show a
fictional construction group used for demonstration.

| | |
|---|---|
| **For** | contractors, installers, engineering and architecture firms, trade and rental, and groups of companies |
| **Runs on** | Frappe 16, ERPNext 16 and Frappe HR 16 |
| **Language** | Dutch (source) and English (complete) |
| **Country** | the Netherlands is complete; every other country has the basics (see below) |

![The Construction company workspace](docs/beelden/en/bouwbedrijf.png)

## Language and country

- **Language** belongs to the user. The app is written in Dutch and follows the language of ERPNext. English is
  complete (`apps/openaec_bouw/openaec_bouw/translations/en.csv`); a test fails when a text has no translation.
  Another language is one more file.
- **Country** belongs to the company. Most of the app is not Dutch at all: a weekly timesheet, a warehouse on the
  construction site, equipment with an inspection date and project control work the same everywhere. What is specific
  to the Netherlands (the VAT return, the RGS chart of accounts, chain liability, statutory quality assurance,
  collective labour agreements) is marked as such and only applies to a company in the Netherlands. A German
  subsidiary in the same group does not see it.

**Status per country.** The Netherlands is *complete*: its own parts are there (VAT return, RGS chart of accounts,
audit file, chain liability, collective labour agreements, payroll export). Every other country is *basic*:
everything that applies to every country works, and tax, chart of accounts and payroll come from standard ERPNext
and Frappe HR. The **Capabilities** screen shows, per country of your companies, where that country stands and
which parts are not there yet. Help with adding a country is welcome.

The details are in [`docs/lokalisaties.md`](docs/lokalisaties.md) (Dutch).

## What it does

Everything the app can do is one tree, **Capabilities**: what is on, what is off, what is still to come. In a group,
each company chooses for itself, and the menu follows.

![Capabilities](docs/beelden/en/mogelijkheden.png)

### Projects

Project control per reference date: per cost type the budget next to what has been spent and ordered, the forecast
at completion and the expected result. Also permits, meeting reports (dictated if you like: speech becomes text and a
language model turns it into a report), quality assurance, subcontracting and the man-day register.

![Project control](docs/beelden/en/projectbewaking.png)

### Hours, mileage and expenses

One weekly timesheet per employee, next to the schedule from the employment contract. The manager approves, which
creates an ERPNext timesheet. Mileage and expenses travel with the week. The week can be prepared automatically:
every week, or only when someone is scheduled.

![A weekly timesheet](docs/beelden/en/weekstaat.png)

### Warehouse on site

The container on the construction site is operated with a phone: take, put back, request, receive a delivery, count
and move stock, also without signal. The office sees what is in stock, what needs ordering and what a project
consumes.

| The scanner | Counting |
|---|---|
| <img src="docs/beelden/en/scanner.png" width="260" alt="The scanner on a phone"> | ![Counting](docs/beelden/en/magazijn-tellen.png) |

![A stock count](docs/beelden/en/telronde.png)

### Equipment and trade

Every piece of equipment has a number and a QR sticker. Scan it to see who has it and whether the inspection is
valid, and to take it or bring it back. The timber merchant has a counter: what is picked up and delivered today,
with cutting to size.

| The sticker scanned | The piece in ERPNext |
|---|---|
| <img src="docs/beelden/en/materieel-telefoon.png" width="260" alt="Equipment on a phone"> | ![A piece of equipment](docs/beelden/en/materieel.png) |

![The counter](docs/beelden/en/balie.png)

### And further

Real estate and maintenance (from a map to a building, a room and an installation, linked to the IFC model),
inspections with an expiry date, quality and safety (workplace inspections, incidents, certificates), an intranet
with a handbook per company, and a customer portal.

## How it is built

Origin has three parts:

- **X** is the model and the setup: the app `openaec_bouw` in `apps/openaec_bouw`. All data lives here.
- **Y** is the work screen for employees (projects, hours, calendar, mail): Y-Next.
- **Z** is the screen for contractors (planning, quotations, instalment schedules): Z-Next.

ERPNext and Frappe HR stay as they are. What Origin adds is either its own doctype or a field with the prefix `xyz_` on
a standard doctype; what ERPNext already has is used as it is. Settings per company live in the doctype
*Bedrijfsinstellingen* (Company Settings), never as fields on Company.

The doctypes have Dutch names in the database and the API (for example `Weekstaat`); in an English session the
screens show the English name.

## Getting started

You need a Frappe bench with **Frappe 16**, **ERPNext 16** and **Frappe HR 16** (`hrms`).

```bash
git clone https://github.com/OpenAECStudio/openaec-origin.git
cd <your-bench>
ln -s <path-to>/openaec-origin/apps/openaec_bouw apps/openaec_bouw
./env/bin/pip install -e apps/openaec_bouw
echo openaec_bouw >> sites/apps.txt
bench --site <site> install-app openaec_bouw
bench --site <site> migrate
```

The app lives in a subfolder of the repository, hence the symlink instead of `bench get-app`.

Note: the installation currently sets up the Dutch chart of accounts and Dutch VAT codes regardless of the country
of the company. For another country that part of the setup still has to look at the country first.

```bash
bench --site <site> run-tests --app openaec_bouw
```

## Licence and contributing

MIT, see [`LICENSE`](LICENSE). Origin builds on Frappe (MIT), ERPNext and Frappe HR (both GPL-3.0), which keep their
own licences. Found a bug or have a wish? Open an [issue](https://github.com/OpenAECStudio/openaec-origin/issues), or
send a pull request to `main` with a test.

## More

- What changed, per week: [`CHANGELOG.md`](CHANGELOG.md) (Dutch)
- The Dutch README with more screenshots and the technical details: [`README.md`](README.md)
- How an environment is set up (ERPNext, Frappe HR, Raven, CRM, Insights): [`docs/inrichting-erpnext.md`](docs/inrichting-erpnext.md) (Dutch)
