"""Vragen aan de ontwerpende partij: het nummer per project, stellen en beantwoorden, te laat, het overzicht en de
lijst nog te doen."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from openaec_bouw import nogtedoen, projectvragen


class TestProjectvragen(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		self.project = self._project()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _project(self):
		return frappe.get_doc({"doctype": "Project", "project_name": "Proef vragen " + frappe.generate_hash(length=5), "company": self.bedrijf}).insert().name

	def _vraag(self, **velden):
		return frappe.get_doc(
			{"doctype": "Projectvraag", "project": self.project, "onderwerp": "Proefvraag " + frappe.generate_hash(length=5), "vraag": "Welke maat geldt hier?", "discipline": "Constructie",
			 "aan_naam": "Een constructeur", "verwijzing": "Tekening C-101 versie B", **velden}
		).insert()

	def test_nummer_loopt_op_per_project(self):
		eerste, tweede = self._vraag(), self._vraag()
		self.assertEqual((eerste.nummer, tweede.nummer), (1, 2))
		self.assertEqual(tweede.name, f"{self.project}-V002")
		ander = self._project()
		self.assertEqual(self._vraag(project=ander).nummer, 1)
		# Een verwijderde vraag geeft haar nummer niet aan een oudere terug: de volgende telt door vanaf de hoogste.
		eerste.delete()
		self.assertEqual(self._vraag().nummer, 3)
		tweede.project = ander
		self.assertRaises(frappe.ValidationError, tweede.save)

	def test_stellen_zet_wie_en_wanneer(self):
		vraag = self._vraag()
		self.assertEqual((vraag.status, vraag.gesteld_door, vraag.gesteld_op), ("Concept", None, None))
		vraag.status = "Gesteld"
		vraag.save()
		self.assertEqual((vraag.gesteld_door, getdate(vraag.gesteld_op)), ("Administrator", getdate(today())))
		# Een gestelde vraag is aan iemand gesteld.
		self.assertRaises(frappe.ValidationError, self._vraag, status="Gesteld", aan_naam=None)

	def test_partij_geeft_de_naam(self):
		leverancier = frappe.get_doc({"doctype": "Supplier", "supplier_name": "Proefbureau " + frappe.generate_hash(length=5), "supplier_group": frappe.get_all("Supplier Group", pluck="name", limit=1)[0]}).insert()
		vraag = self._vraag(aan_soort="Supplier", aan=leverancier.name, aan_naam=None)
		self.assertEqual(vraag.aan_naam, leverancier.supplier_name)
		self.assertRaises(frappe.ValidationError, self._vraag, aan_soort="Employee", aan="x")

	def test_beantwoorden_en_doorlooptijd(self):
		vraag = self._vraag(status="Gesteld", gesteld_op=add_days(today(), -6))
		vraag.status = "Beantwoord"
		self.assertRaises(frappe.ValidationError, vraag.save)
		vraag.reload()
		vraag.status = "Beantwoord"
		vraag.antwoord = "De maat op de tekening geldt."
		vraag.gevolg_planning = 1
		vraag.save()
		self.assertEqual((getdate(vraag.beantwoord_op), vraag.doorlooptijd), (getdate(today()), 6))
		vraag.beantwoord_op = add_days(today(), -10)
		self.assertRaises(frappe.ValidationError, vraag.save)

	def test_overzicht_open_te_laat_en_gemiddelde(self):
		self._vraag()
		self._vraag(status="Gesteld", gesteld_op=add_days(today(), -3), antwoord_voor=add_days(today(), 4))
		laat = self._vraag(status="Gesteld", gesteld_op=add_days(today(), -20), antwoord_voor=add_days(today(), -5))
		self._vraag(status="Beantwoord", gesteld_op=add_days(today(), -12), beantwoord_op=add_days(today(), -8), antwoord="Ja.", gevolg_kosten=1)
		self._vraag(status="Gesloten", gesteld_op=add_days(today(), -30), beantwoord_op=add_days(today(), -20), antwoord="Nee.")
		self._vraag(status="Vervallen")
		self.assertTrue(projectvragen.te_laat(laat))
		uit = projectvragen.overzicht(self.project)
		self.assertEqual((uit["aantal"], uit["open"], uit["gesteld"], uit["te_laat"]), (6, 3, 2, 1))
		self.assertEqual(uit["doorlooptijd"], 7)
		self.assertEqual(uit["met_gevolgen"], 1)
		self.assertEqual([(r["name"], r["dagen"]) for r in uit["laat"]], [(laat.name, 5)])
		# Zonder antwoorden is er geen gemiddelde.
		self.assertIsNone(projectvragen.overzicht(self._project())["doorlooptijd"])

	def test_te_laat_in_nog_te_doen(self):
		laat = self._vraag(status="Gesteld", antwoord_voor=add_days(today(), -2))
		klaar = self._vraag(status="Beantwoord", antwoord="Akkoord.", gesteld_op=add_days(today(), -4))
		self._vraag()  # een concept wacht op niemand
		groep = next(g for g in nogtedoen.lijst()["groepen"] if g["sleutel"] == "projectvragen")
		eigen = {p["route"]: p for p in groep["punten"] if self.project in p["route"]}
		self.assertEqual(set(eigen), {f"/desk/projectvraag/{laat.name}", f"/desk/projectvraag/{klaar.name}"})
		self.assertEqual(eigen[f"/desk/projectvraag/{laat.name}"]["dringend"], "te-laat")
		# Gesloten is van de lijst af.
		laat.status = "Gesloten"
		laat.save()
		groep = next(g for g in nogtedoen.lijst()["groepen"] if g["sleutel"] == "projectvragen")
		self.assertNotIn(f"/desk/projectvraag/{laat.name}", [p["route"] for p in groep["punten"]])
