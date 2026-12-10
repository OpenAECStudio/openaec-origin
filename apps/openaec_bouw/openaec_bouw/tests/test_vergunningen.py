"""Vergunningen: de beslistermijn, de Wkb, de agenda, voorwaarden als taken en de meldingen."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from openaec_bouw import profiel, vergunningen

TITEL = "Testvergunning"


class TestBeslisdatum(IntegrationTestCase):
	def test_regulier_acht_weken(self):
		self.assertEqual(vergunningen.beslisdatum("Regulier", "2026-01-05"), getdate("2026-03-02"))

	def test_regulier_verlengd_veertien_weken(self):
		self.assertEqual(vergunningen.beslisdatum("Regulier", "2026-01-05", verlengd=1), getdate("2026-04-13"))

	def test_uitgebreid_zesentwintig_weken_en_verlengen_telt_niet(self):
		self.assertEqual(vergunningen.beslisdatum("Uitgebreid", "2026-01-05", verlengd=1), getdate("2026-07-06"))

	def test_opschorting_schuift_mee(self):
		self.assertEqual(vergunningen.beslisdatum("Regulier", "2026-01-05", opgeschort_dagen=10), getdate("2026-03-12"))

	def test_zonder_termijn_of_ontvangst_geen_datum(self):
		self.assertIsNone(vergunningen.beslisdatum("Melding", "2026-01-05"))
		self.assertIsNone(vergunningen.beslisdatum("Regulier", None))


class TestVergunning(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		profiel.zet_module(vergunningen.MODULE, 1)
		# Een eigen project zonder einddatum: een taak mag dan elke termijn hebben.
		cls.project = frappe.db.get_value("Project", {"project_name": "Vergunningtest"}, "name") or frappe.get_doc(
			{"doctype": "Project", "project_name": "Vergunningtest", "company": frappe.db.get_value("Company", {}, "name")}
		).insert().name

	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		for naam in frappe.get_all("Vergunning", filters={"titel": ("like", f"{TITEL}%")}, pluck="name"):
			frappe.delete_doc("Vergunning", naam, force=True)

	def _vergunning(self, **velden) -> "frappe.model.document.Document":
		return frappe.get_doc({"doctype": "Vergunning", "titel": TITEL, "soort": "Kapvergunning", "project": self.project, **velden}).insert()

	def test_de_module_zet_de_soorten(self):
		self.assertEqual(frappe.db.get_value("Vergunningsoort", "Omgevingsplanactiviteit buitenplans", "procedure"), "Uitgebreid")
		self.assertTrue(frappe.db.get_value("Vergunningsoort", "Bouwmelding Wkb", "wkb"))

	def test_procedure_en_beslisdatum_uit_de_soort(self):
		doc = self._vergunning(ontvangen="2026-01-05")
		self.assertEqual(doc.procedure, "Regulier")
		self.assertEqual(getdate(doc.uiterste_beslisdatum), getdate("2026-03-02"))
		self.assertEqual(doc.bedrijf, frappe.db.get_value("Project", self.project, "company"))

	def test_zonder_ontvangst_telt_de_dag_van_indienen(self):
		doc = self._vergunning(ingediend="2026-01-05")
		self.assertEqual(getdate(doc.uiterste_beslisdatum), getdate("2026-03-02"))

	def test_zelf_ingevulde_beslisdatum_blijft(self):
		doc = self._vergunning(ontvangen="2026-01-05", beslisdatum_handmatig=1, uiterste_beslisdatum="2026-05-01")
		self.assertEqual(getdate(doc.uiterste_beslisdatum), getdate("2026-05-01"))

	def test_wkb_meldingen(self):
		doc = self._vergunning(soort="Bouwmelding Wkb", start_bouw="2026-06-29", ingebruikname="2027-03-15")
		self.assertTrue(doc.wkb)
		self.assertEqual(getdate(doc.bouwmelding_uiterlijk), getdate("2026-06-01"))
		self.assertEqual(getdate(doc.gereedmelding_uiterlijk), getdate("2027-03-01"))
		self.assertIsNone(doc.uiterste_beslisdatum)  # een melding heeft geen beslistermijn

	def test_buiten_de_wkb_geen_meldingsdatums(self):
		doc = self._vergunning(start_bouw="2026-06-29")
		self.assertFalse(doc.bouwmelding_uiterlijk)

	def test_termijnen_in_de_agenda_en_ze_schuiven_mee(self):
		doc = self._vergunning(ontvangen="2026-01-05", voorwaarden=[{"omschrijving": "Bomen herplanten", "uiterlijk": "2026-04-01"}])
		agenda = frappe.get_all("Event", filters={"reference_doctype": "Vergunning", "reference_docname": doc.name}, fields=["starts_on", "owner"], order_by="starts_on")
		self.assertEqual([str(getdate(e.starts_on)) for e in agenda], ["2026-03-02", "2026-04-01"])
		self.assertEqual(agenda[0].owner, "Administrator")
		doc.verlengd = 1
		doc.save()
		datums = frappe.get_all("Event", filters={"reference_doctype": "Vergunning", "reference_docname": doc.name}, pluck="starts_on", order_by="starts_on")
		self.assertEqual([str(getdate(d)) for d in datums], ["2026-04-01", "2026-04-13"])

	def test_na_het_besluit_gaat_de_beslistermijn_uit_de_agenda(self):
		doc = self._vergunning(ontvangen="2026-01-05")
		doc.update({"status": "Verleend", "besluit": "2026-02-20"})
		doc.save()
		self.assertFalse(frappe.db.exists("Event", {"reference_doctype": "Vergunning", "reference_docname": doc.name}))

	def test_weggooien_haalt_de_agenda_weg(self):
		doc = self._vergunning(ontvangen="2026-01-05")
		naam = doc.name
		doc.delete()
		self.assertFalse(frappe.db.exists("Event", {"reference_doctype": "Vergunning", "reference_docname": naam}))

	def test_voorwaarden_worden_taken_en_gereed_volgt_de_taak(self):
		doc = self._vergunning(voorwaarden=[{"omschrijving": "Constructieve berekening indienen", "uiterlijk": "2026-04-01", "verantwoordelijke": "Administrator"}])
		self.assertEqual(vergunningen.maak_taken(doc.name), {"gemaakt": 1})
		self.assertEqual(vergunningen.maak_taken(doc.name), {"gemaakt": 0})  # niet dubbel
		doc.reload()
		taak = frappe.get_doc("Task", doc.voorwaarden[0].taak)
		self.assertEqual(taak.project, self.project)
		self.assertEqual(getdate(taak.exp_end_date), getdate("2026-04-01"))
		self.assertIn("Administrator", taak.get_assigned_users())
		taak.status = "Completed"
		taak.save()
		doc.reload()
		self.assertTrue(doc.voorwaarden[0].gereed)
		self.assertFalse(frappe.db.exists("Event", {"reference_doctype": "Vergunning", "reference_docname": doc.name}))

	def test_taken_vragen_een_project(self):
		doc = self._vergunning(project=None, voorwaarden=[{"omschrijving": "Iets"}])
		self.assertRaises(frappe.ValidationError, vergunningen.maak_taken, doc.name)

	def test_meldingen_voor_een_termijn_en_na_het_verstrijken(self):
		ontvangen = add_days(today(), -56 + 7)  # beslisdatum over 7 dagen
		doc = self._vergunning(ontvangen=ontvangen, status="In behandeling")
		frappe.db.delete("Notification Log", {"document_type": "Vergunning", "document_name": doc.name})
		self.assertGreaterEqual(vergunningen.meldingen(), 1)
		self.assertTrue(frappe.db.exists("Notification Log", {"document_name": doc.name, "subject": ("like", "%over 7 dagen%")}))
		vergunningen.meldingen(op=add_days(doc.uiterste_beslisdatum, 1))
		self.assertTrue(frappe.db.exists("Notification Log", {"document_name": doc.name, "subject": ("like", "Beslistermijn verstreken%")}))

	def test_binnenkort(self):
		doc = self._vergunning(ontvangen=add_days(today(), -50), status="In behandeling")
		regels = [r for r in vergunningen.binnenkort(30) if r["vergunning"] == doc.name]
		self.assertEqual(len(regels), 1)
		self.assertEqual(regels[0]["over"], 6)

	def test_bij_het_project(self):
		data = vergunningen.project_dashboard({"fieldname": "project", "transactions": []})
		self.assertIn("Vergunning", data["transactions"][-1]["items"])
