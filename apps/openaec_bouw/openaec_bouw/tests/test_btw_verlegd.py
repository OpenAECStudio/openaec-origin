"""Btw verlegd volgens de Nederlandse regels: het vinkje van de partij, de vermelding en het btw-nummer op de factuur,
het tarief van verlegde inkoop in de aangifte, en goederen en diensten in de opgaaf ICP."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import boekhouding, btw_verlegd, profiel
from openaec_bouw.openaec_bouw.report.btw_aangifte.btw_aangifte import bereken
from openaec_bouw.openaec_bouw.report.opgaaf_icp.opgaaf_icp import bereken as icp


class TestBtwVerlegd(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", fields=["name", "abbr", "default_currency"], order_by="creation asc")[0]
		boekhouding.zorg_voor_velden()
		btw_verlegd.na_migratie()
		profiel.zet_module("basis", 1)
		profiel.pas_toe("basis")
		boekhouding.zet_btw_codes()

	def tearDown(self):
		profiel.draai_terug()
		frappe.db.rollback()

	def _rekening(self, root_type: str) -> str:
		return frappe.get_all(
			"Account", filters={"company": self.bedrijf.name, "root_type": root_type, "is_group": 0, "account_type": ("in", ["", None, "Income Account", "Expense Account"])}, pluck="name", limit=1
		)[0]

	def _artikel(self, voorraad: bool = False) -> str:
		code = "Verlegd voorraadartikel" if voorraad else "Verlegd dienst"
		if not frappe.db.exists("Item", code):
			groep = frappe.get_all("Item Group", filters={"is_group": 0}, pluck="name", limit=1)[0]
			frappe.get_doc({"doctype": "Item", "item_code": code, "item_group": groep, "stock_uom": "Nos", "is_stock_item": int(voorraad)}).insert()
		return code

	def _partij(self, doctype: str, verlegd: bool = True, btw_nummer: str | None = "NL001234567B01") -> str:
		veld = "customer_name" if doctype == "Customer" else "supplier_name"
		doc = frappe.get_doc({"doctype": doctype, veld: "Verlegd " + frappe.generate_hash(length=6), "xyz_btw_verlegd": int(verlegd), "tax_id": btw_nummer}).insert()
		return doc.name

	def _factuur(self, doctype: str, partij: str, bedrag: float = 1000, sjabloon: str | None = None, regels=None, **velden):
		verkoop = doctype == "Sales Invoice"
		rekening = self._rekening("Income" if verkoop else "Expense")
		regels = regels or [(self._artikel(), bedrag)]
		doc = frappe.get_doc(
			{
				"doctype": doctype,
				"company": self.bedrijf.name,
				"customer" if verkoop else "supplier": partij,
				"posting_date": today(),
				"due_date": add_days(today(), 30),
				"bill_no": "VL-" + frappe.generate_hash(length=4),
				"currency": self.bedrijf.default_currency,
				"conversion_rate": 1,
				"items": [{"item_code": code, "qty": 1, "rate": prijs, "income_account" if verkoop else "expense_account": rekening} for code, prijs in regels],
				**velden,
			}
		)
		if sjabloon:
			doc.taxes_and_charges = f"{sjabloon} - {self.bedrijf.abbr}"
			doc.set("taxes", [dict(r.as_dict(), name=None) for r in frappe.get_doc(f"{doctype.split()[0]} Taxes and Charges Template", doc.taxes_and_charges).taxes])
		doc.insert()
		return doc

	def test_klant_met_verlegd_krijgt_het_sjabloon_en_de_vermelding(self):
		klant = self._partij("Customer")
		f = self._factuur("Sales Invoice", klant)
		self.assertEqual(btw_verlegd.code_van(f), "VVERL")
		self.assertEqual(f.xyz_btw_verlegd, 1)
		self.assertEqual(f.total_taxes_and_charges, 0)
		self.assertIn("Btw verlegd", f.terms)
		self.assertIn("NL001234567B01", f.terms)
		f.submit()
		# Opnieuw opslaan zet de vermelding niet dubbel.
		self.assertEqual(f.terms.count("Btw verlegd"), 1)
		# Een gewone klant blijft gewoon.
		gewoon = self._factuur("Sales Invoice", self._partij("Customer", verlegd=False), sjabloon="BTW 21%")
		self.assertEqual((btw_verlegd.code_van(gewoon), gewoon.xyz_btw_verlegd), ("V21", 0))
		self.assertNotIn("verlegd", (gewoon.terms or "").lower())

	def test_zonder_btw_nummer_boekt_de_factuur_niet(self):
		klant = self._partij("Customer", btw_nummer=None)
		f = self._factuur("Sales Invoice", klant)
		self.assertIn("Btw verlegd.", f.terms)
		self.assertRaises(frappe.ValidationError, f.submit)
		# Met het nummer erbij wel, en de vermelding krijgt het nummer.
		frappe.db.set_value("Customer", klant, "tax_id", "NL009876543B01")
		f.reload()
		f.tax_id = "NL009876543B01"
		f.save()
		f.submit()
		self.assertIn("NL009876543B01", f.terms)
		self.assertNotIn("<p>Btw verlegd.</p>", f.terms)
		# Binnen de EU geldt hetzelfde.
		eu = self._factuur("Sales Invoice", self._partij("Customer", verlegd=False, btw_nummer=None), sjabloon="BTW binnen de EU")
		self.assertIn("Intracommunautaire levering", eu.terms)
		self.assertRaises(frappe.ValidationError, eu.submit)

	def _verlegd_rekeningen(self) -> dict:
		uit = {}
		for nummer, naam in (("1580", "Te vorderen Btw-verlegd"), ("1540", "Af te dragen Btw-verlegd")):
			uit[nummer] = frappe.db.get_value("Account", {"company": self.bedrijf.name, "account_number": nummer, "is_group": 0}, "name")
			if not uit[nummer]:
				ouder = frappe.get_all("Account", filters={"company": self.bedrijf.name, "root_type": "Liability", "is_group": 1}, pluck="name", order_by="lft desc", limit=1)[0]
				uit[nummer] = frappe.get_doc({"doctype": "Account", "account_name": naam, "account_number": nummer, "company": self.bedrijf.name, "parent_account": ouder, "account_type": "Tax"}).insert().name
		return uit

	def test_verlegde_inkoop_tegen_negen_procent(self):
		rekeningen = self._verlegd_rekeningen()
		voor = bereken(self.bedrijf.name, today(), today())
		leverancier = self._partij("Supplier")
		hoog = self._factuur("Purchase Invoice", leverancier, 1000)
		self.assertEqual((btw_verlegd.code_van(hoog), hoog.xyz_btw_verlegd, hoog.xyz_verlegd_tarief), ("IVERL", 1, "21"))
		hoog.submit()
		laag = self._factuur("Purchase Invoice", leverancier, 2000, xyz_verlegd_tarief="9")
		laag.submit()
		na = bereken(self.bedrijf.name, today(), today())
		self.assertEqual(round(na["2a"]["omzet"] - voor["2a"]["omzet"], 2), 3000)
		self.assertEqual(round(na["2a"]["btw"] - voor["2a"]["btw"], 2), 210 + 180)
		self.assertEqual(round(na["5b"]["btw"] - voor["5b"]["btw"], 2), 210 + 180)
		self.assertEqual(round(na["5c"]["btw"] - voor["5c"]["btw"], 2), 0)
		# Geboekt op 1580 (te vorderen) en 1540 (af te dragen) tegen het tarief; de factuur blijft 2000.
		self.assertEqual(laag.grand_total, 2000)
		boeking = {r.account: (r.debit, r.credit) for r in frappe.get_all("GL Entry", filters={"voucher_no": laag.name, "is_cancelled": 0}, fields=["account", "debit", "credit"])}
		self.assertEqual(boeking[rekeningen["1580"]], (180, 0))
		self.assertEqual(boeking[rekeningen["1540"]], (0, 180))

	def test_icp_goederen_en_diensten(self):
		klant = self._partij("Customer", verlegd=False, btw_nummer="DE987654321")
		f = self._factuur("Sales Invoice", klant, sjabloon="BTW binnen de EU", regels=[(self._artikel(voorraad=True), 600), (self._artikel(), 400)])
		f.submit()
		rij = next(r for r in icp(self.bedrijf.name, today(), today()) if r["klant"] == klant)
		self.assertEqual((rij["btw_nummer"], rij["goederen"], rij["diensten"], rij["bedrag"]), ("DE987654321", 600, 400, 1000))
