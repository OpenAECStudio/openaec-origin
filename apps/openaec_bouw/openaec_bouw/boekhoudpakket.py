"""Koppeling met een boekhoudpakket: de administratie van ERPNext als bestanden voor Exact, AFAS of Twinfield.

Niet elk bedrijf voert zijn boekhouding in ERPNext; de accountant werkt vaak in zijn eigen pakket. Een
`Boekhoudkoppeling` zegt voor een bedrijf welk pakket dat is en tot welke datum er is geëxporteerd.

- **Wat er overgaat** (`dataset`): de relaties (klanten en leveranciers met btw- en KvK-nummer), het rekeningschema
  met de RGS-code per rekening, en de boekingen van de periode per boekstuk: dagboek, datum, rekeningnummer, RGS-code,
  debet, credit, relatie en omschrijving. Twee administraties met een ander rekeningschema vinden elkaar via RGS.
- **Hoe** (`exporteer`): als zip met drie CSV-bestanden (`relaties.csv`, `rekeningen.csv`, `boekingen.csv`), bij de
  koppeling bewaard. De volgende export begint waar de vorige ophield. Elk van de drie pakketten leest CSV in.
- **Rechtstreeks**, via de API van het pakket, kan nog niet: per pakket is een ontwikkelaarsaccount en een
  geregistreerde app nodig (bij Exact met een toets door Exact) en een proefadministratie om tegen te testen.
  Betalingen terug uit het pakket horen bij die stekker en zijn er dus ook nog niet; het bankafschrift inlezen kan wel.

De auditfile (`auditfile.py`) blijft de weg voor de jaarcontrole; deze export is voor de lopende boekhouding.
"""

import csv
import io
import zipfile

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate, today

BOEKEN = ["Accounts Manager", "Accounts User", "System Manager"]
DAGBOEK = {"Sales Invoice": "VRK", "Purchase Invoice": "INK", "Payment Entry": "BANK", "Journal Entry": "MEM"}


def reken(doc) -> None:
	if frappe.db.exists("Boekhoudkoppeling", {"bedrijf": doc.bedrijf, "name": ("!=", doc.name or "")}):
		frappe.throw(_("{0} heeft al een koppeling met een boekhoudpakket.").format(doc.bedrijf))
	doc.status = "Bestand"
	if doc.richting == "Het pakket is leidend":
		frappe.msgprint(_("Het pakket als leidende administratie kan nog niet: daarvoor is de rechtstreekse stekker nodig. De export werkt wel."), indicator="orange", alert=True)


def dataset(bedrijf: str, van, tot) -> frappe._dict:
	"""De relaties, de rekeningen en de boekingen van de periode."""
	van, tot = getdate(van), getdate(tot)
	rgs = frappe.db.has_column("Account", "xyz_rgs_code")
	rekeningen = {
		r.name: r
		for r in frappe.get_all("Account", filters={"company": bedrijf, "is_group": 0}, fields=["name", "account_number", "account_name", "root_type", "account_type", *(["xyz_rgs_code"] if rgs else [])], order_by="account_number")
	}
	boekingen = frappe.get_all(
		"GL Entry",
		filters={"company": bedrijf, "is_cancelled": 0, "posting_date": ("between", (van, tot))},
		fields=["posting_date", "voucher_type", "voucher_no", "account", "debit", "credit", "party_type", "party", "remarks", "cost_center", "project"],
		order_by="posting_date, voucher_no, creation",
		limit=500_000,
	)
	partijen = {(b.party_type, b.party) for b in boekingen if b.party_type in ("Customer", "Supplier") and b.party}
	relaties = []
	for soort, naam in sorted(partijen):
		naamveld = "customer_name" if soort == "Customer" else "supplier_name"
		kvk = "xyz_kvk_nummer" if frappe.db.has_column(soort, "xyz_kvk_nummer") else None
		r = frappe.db.get_value(soort, naam, ["name", naamveld, "tax_id", *([kvk] if kvk else [])], as_dict=True)
		if r:
			relaties.append({"soort": "klant" if soort == "Customer" else "leverancier", "code": r.name, "naam": r[naamveld], "btw_nummer": r.tax_id or "", "kvk_nummer": (r.get(kvk) if kvk else "") or ""})
	regels = []
	for b in boekingen:
		rek = rekeningen.get(b.account) or frappe._dict()
		regels.append(
			{
				"dagboek": DAGBOEK.get(b.voucher_type, "MEM"),
				"datum": b.posting_date,
				"boekstuk": b.voucher_no,
				"rekening": rek.get("account_number") or b.account,
				"rgs": rek.get("xyz_rgs_code") or "",
				"debet": flt(b.debit, 2),
				"credit": flt(b.credit, 2),
				"relatie": b.party or "",
				"kostenplaats": b.cost_center or "",
				"project": b.project or "",
				"omschrijving": " ".join((b.remarks or "").split())[:140],
			}
		)
	return frappe._dict(
		relaties=relaties,
		rekeningen=[{"nummer": r.account_number or "", "naam": r.account_name, "soort": r.root_type, "type": r.account_type or "", "rgs": r.get("xyz_rgs_code") or ""} for r in rekeningen.values()],
		boekingen=regels,
		debet=flt(sum(r["debet"] for r in regels), 2),
		credit=flt(sum(r["credit"] for r in regels), 2),
	)


def _csv(rijen: list[dict], kolommen: tuple) -> str:
	uit = io.StringIO()
	schrijver = csv.DictWriter(uit, fieldnames=kolommen, delimiter=";", lineterminator="\r\n")
	schrijver.writeheader()
	schrijver.writerows(rijen)
	return "﻿" + uit.getvalue()


def als_zip(d) -> bytes:
	uit = io.BytesIO()
	with zipfile.ZipFile(uit, "w", zipfile.ZIP_DEFLATED) as z:
		z.writestr("relaties.csv", _csv(d.relaties, ("soort", "code", "naam", "btw_nummer", "kvk_nummer")))
		z.writestr("rekeningen.csv", _csv(d.rekeningen, ("nummer", "naam", "soort", "type", "rgs")))
		z.writestr("boekingen.csv", _csv(d.boekingen, ("dagboek", "datum", "boekstuk", "rekening", "rgs", "debet", "credit", "relatie", "kostenplaats", "project", "omschrijving")))
	return uit.getvalue()


@frappe.whitelist(methods=["POST"])
def exporteer(naam: str, tot: str | None = None, van: str | None = None) -> dict:
	"""Maak de export tot en met `tot` (standaard gisteren), vanaf waar de vorige ophield."""
	frappe.only_for(BOEKEN)
	doc = frappe.get_doc("Boekhoudkoppeling", naam)
	doc.check_permission("write")
	tot = getdate(tot or add_days(today(), -1))
	van = getdate(van) if van else (add_days(doc.geexporteerd_tot, 1) if doc.geexporteerd_tot else getdate(f"{tot.year}-01-01"))
	if van > tot:
		frappe.throw(_("Er is al geëxporteerd tot en met {0}.").format(frappe.utils.formatdate(doc.geexporteerd_tot)))
	d = dataset(doc.bedrijf, van, tot)
	if not d.boekingen:
		frappe.throw(_("Er zijn geen boekingen van {0} tot en met {1}.").format(frappe.utils.formatdate(van), frappe.utils.formatdate(tot)))
	bestand = frappe.get_doc(
		{"doctype": "File", "file_name": f"boekhouding-{frappe.scrub(doc.bedrijf)}-{van}-{tot}.zip", "attached_to_doctype": "Boekhoudkoppeling", "attached_to_name": doc.name, "content": als_zip(d), "is_private": 1}
	).insert(ignore_permissions=True)
	doc.db_set({"geexporteerd_tot": tot, "laatste_export": bestand.file_url})
	return {"bestand": bestand.file_url, "van": van, "tot": tot, "boekingen": len(d.boekingen), "relaties": len(d.relaties), "debet": d.debet, "credit": d.credit}
