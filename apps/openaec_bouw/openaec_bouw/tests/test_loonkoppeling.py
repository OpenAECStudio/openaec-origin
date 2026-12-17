"""Loonkoppeling: de aanlevering uit goedgekeurde weekstaten en mutaties, en de loonjournaalpost terug."""

import csv
import io

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from openaec_bouw import boekhouding, loonkoppeling, profiel
from openaec_bouw.tests import test_bank


class TestLoonkoppeling(IntegrationTestCase):
	_bedrijf = test_bank.TestBank._bedrijf

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company") or not frappe.db.exists("DocType", "Employee"):
			self.skipTest("ERPNext of Frappe HR is op deze site niet ingericht")
		frappe.set_user("Administrator")
		boekhouding.zorg_voor_velden()
		self.bedrijf = self._bedrijf()
		self.van = getdate(today()).replace(day=1)
		self.tot = add_days(self.van, 27)
		self.maandag = add_days(self.van, (7 - self.van.weekday()) % 7)
		self.jan = self._medewerker("Jan Proef", employee_number="P-001")
		self.piet = self._medewerker("Piet Proef", date_of_joining=add_days(self.van, 3))

	def tearDown(self):
		profiel.draai_terug()

	def _medewerker(self, naam, **extra):
		return frappe.get_doc({"doctype": "Employee", "first_name": naam, "company": self.bedrijf.name, "gender": frappe.db.get_value("Gender", {}, "name"), "date_of_birth": "1990-01-01", "date_of_joining": "2020-01-01", **extra}).insert().name

	def _week(self, medewerker, begin, status, **cijfers):
		naam = frappe.generate_hash(length=10)
		frappe.db.sql(
			"insert into `tabWeekstaat` (name, creation, modified, medewerker, bedrijf, week_van, week, status, uren, verlof, feestdagen, kilometers, kilometervergoeding, onkosten) values (%s, now(), now(), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
			(naam, medewerker, self.bedrijf.name, begin, f"{begin.isocalendar()[0]}-{begin.isocalendar()[1]:02d}", status, cijfers.get("uren", 0), cijfers.get("verlof", 0), 0, cijfers.get("kilometers", 0), cijfers.get("kilometervergoeding", 0), cijfers.get("onkosten", 0)),
		)

	def test_aanlevering(self):
		self._week(self.jan, self.maandag, "Goedgekeurd", uren=32, verlof=8, kilometers=120, kilometervergoeding=27.6, onkosten=14.5)
		self._week(self.jan, add_days(self.maandag, 7), "Ingediend", uren=40)
		g = loonkoppeling.gegevens(self.bedrijf.name, self.van, self.tot)
		jan = {r["code"]: r for r in g.regels if r["personeelsnummer"] == "P-001"}
		self.assertEqual((jan["UREN"]["aantal"], jan["VERLOF"]["aantal"], jan["KM"]["aantal"], jan["KM"]["bedrag"], jan["ONKOSTEN"]["bedrag"]), (32, 8, 120, 27.6, 14.5))
		# De week die nog niet is goedgekeurd, gaat niet mee en staat bij let op.
		self.assertEqual(len([r for r in g.regels if r["code"] == "UREN"]), 1)
		self.assertTrue(any("nog niet goedgekeurd" in regel for regel in g.let_op))
		# Wie in de periode in dienst kwam, staat er als mutatie in; zonder personeelsnummer het nummer van ERPNext.
		piet = [r for r in g.regels if r["personeelsnummer"] == self.piet]
		self.assertEqual([r["code"] for r in piet], ["IN"])
		self.assertTrue(any("Zonder personeelsnummer" in regel for regel in g.let_op))

	def test_bestand_en_status(self):
		self._week(self.jan, self.maandag, "Goedgekeurd", uren=40)
		uit = loonkoppeling.maak(bedrijf=self.bedrijf.name, van=str(self.van), tot=str(self.tot))
		doc = frappe.get_doc("Loonaanlevering", uit["naam"])
		self.assertEqual((doc.status, doc.medewerkers), ("Aangeleverd", 2))
		inhoud = frappe.get_doc("File", {"file_url": doc.bestand, "attached_to_name": doc.name}).get_content()
		tekst = inhoud.decode("utf-8-sig") if isinstance(inhoud, bytes) else inhoud.lstrip("﻿")
		rijen = list(csv.DictReader(io.StringIO(tekst), delimiter=";"))
		self.assertEqual(tuple(rijen[0].keys()), loonkoppeling.KOLOMMEN)
		self.assertIn(("P-001", "UREN", "40.0"), [(r["personeelsnummer"], r["code"], r["aantal"]) for r in rijen])
		# Opnieuw maken vervangt het bestand.
		loonkoppeling.maak(naam=doc.name)
		self.assertEqual(frappe.db.count("File", {"attached_to_doctype": "Loonaanlevering", "attached_to_name": doc.name}), 1)

	def test_journaalpost_lezen(self):
		regels = loonkoppeling.lees_csv("rekening;omschrijving;debet;credit\r\n4000;Brutolonen;1.234,50;\r\n1700;Te betalen lonen;;1.234,50\r\n;lege regel;;\r\n".encode())
		self.assertEqual(regels, [{"rekening": "4000", "omschrijving": "Brutolonen", "debet": 1234.5, "credit": 0}, {"rekening": "1700", "omschrijving": "Te betalen lonen", "debet": 0, "credit": 1234.5}])

	def test_journaalpost_terug(self):
		doc = frappe.get_doc({"doctype": "Loonaanlevering", "bedrijf": self.bedrijf.name, "van": self.van, "tot": self.tot}).insert()
		nummers = frappe.get_all("Account", filters={"company": self.bedrijf.name, "is_group": 0, "account_type": ("in", ("", "Expense Account")), "account_number": ("is", "set")}, pluck="account_number", limit=2)
		self.assertEqual(len(nummers), 2)

		def bestand(inhoud):
			return frappe.get_doc({"doctype": "File", "file_name": f"loon-{frappe.generate_hash(length=5)}.csv", "content": inhoud.encode(), "is_private": 1}).insert().file_url

		self.assertRaises(frappe.ValidationError, loonkoppeling.lees_journaalpost, doc.name, bestand(f"{nummers[0]};Lonen;100;\n{nummers[1]};Te betalen;;90\n"))
		self.assertRaises(frappe.ValidationError, loonkoppeling.lees_journaalpost, doc.name, bestand(f"{nummers[0]};Lonen;100;\n99999999;Bestaat niet;;100\n"))
		uit = loonkoppeling.lees_journaalpost(doc.name, bestand(f"{nummers[0]};Lonen;100;\n{nummers[1]};Te betalen;;100\n"))
		post = frappe.get_doc("Journal Entry", uit["journaalpost"])
		self.assertEqual((post.docstatus, post.total_debit, str(post.posting_date)), (0, 100, str(self.tot)))
		doc.reload()
		self.assertEqual(doc.status, "Verwerkt")
		self.assertRaises(frappe.ValidationError, loonkoppeling.maak, doc.name)
