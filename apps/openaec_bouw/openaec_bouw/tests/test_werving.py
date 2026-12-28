"""Werving: de match met het functieprofiel telt beoordelingen en assessments, noemt wat nog niet beoordeeld is en
vergeet wat geannuleerd is; een vervolgactie is een ToDo die meeloopt; het rapport geeft rijen; de demo maakt bij een
tweede keer niets dubbel."""

import random
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from openaec_bouw import werving

DOMEIN = "noorderkade.example"


class TestWerving(IntegrationTestCase):
	def setUp(self):
		if "hrms" not in frappe.get_installed_apps():
			self.skipTest("Frappe HR staat niet op deze site")
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		if not frappe.db.has_column("Job Applicant", "xyz_match") or not frappe.db.exists("DocType", "Assessment"):
			self.skipTest("De velden en doctypes van werving staan nog niet op deze site (migreren)")
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]
		self.code = frappe.generate_hash(length=5)
		self.skills = []
		for naam in ("Plannen", "Vakkennis", "Leidinggeven"):
			skill = f"{naam} {self.code}"
			frappe.get_doc({"doctype": "Skill", "skill_name": skill}).insert()
			self.skills.append(skill)
		self.functie = frappe.get_doc({"doctype": "Designation", "designation_name": f"Uitvoerder {self.code}", "skills": [{"skill": s} for s in self.skills]}).insert().name
		self.soort = frappe.get_doc({"doctype": "Interview Type", "interview_type_name": f"Eerste gesprek {self.code}", "expected_skill_set": [{"skill": s} for s in self.skills]}).insert().name
		self.vacature = frappe.get_doc({"doctype": "Job Opening", "job_title": f"Uitvoerder {self.code}", "designation": self.functie, "company": self.bedrijf, "status": "Open", "description": "Proef"}).insert().name
		self.sollicitant = frappe.get_doc({"doctype": "Job Applicant", "applicant_name": f"Proef Sollicitant {self.code}", "email_id": f"sollicitant-{self.code}@{DOMEIN}", "job_title": self.vacature, "designation": self.functie}).insert().name
		self.interviewer = self._gebruiker("interviewer")
		self.collega = self._gebruiker("collega")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _gebruiker(self, wie: str) -> str:
		adres = f"{wie}-{self.code}@{DOMEIN}"
		frappe.get_doc({"doctype": "User", "email": adres, "first_name": wie.capitalize(), "last_name": self.code, "send_welcome_email": 0, "roles": [{"role": "Interviewer"}, {"role": "Employee"}]}).insert()
		return adres

	def _gesprek(self, dag=None, acties=()) -> frappe.model.document.Document:
		return frappe.get_doc(
			{
				"doctype": "Interview", "interview_type": self.soort, "job_applicant": self.sollicitant, "job_opening": self.vacature, "scheduled_on": dag or add_days(today(), -2), "from_time": "10:00:00", "to_time": "11:00:00",
				"status": "Under Review", "interview_details": [{"interviewer": self.interviewer}], "xyz_vervolgacties": list(acties),
			}
		).insert()

	def _beoordeling(self, gesprek: str, scores: dict) -> frappe.model.document.Document:
		fb = frappe.get_doc({"doctype": "Interview Feedback", "interview": gesprek, "interviewer": self.interviewer, "job_applicant": self.sollicitant, "interview_type": self.soort, "result": "Cleared",
			"skill_assessment": [{"skill": s, "rating": r} for s, r in scores.items()]}).insert()
		fb.submit()
		return fb

	def _velden(self) -> frappe._dict:
		return frappe.db.get_value("Job Applicant", self.sollicitant, ["xyz_match", "xyz_beoordeelde_competenties", "xyz_laatste_gesprek", "xyz_volgende_actie"], as_dict=True)

	# --- de match ---------------------------------------------------------------------------------------------

	def test_match_zonder_beoordeling(self):
		m = werving.match(self.sollicitant)
		self.assertIsNone(m["match"])
		self.assertEqual((m["functie"], m["beoordeeld"], m["totaal"]), (self.functie, 0, 3))
		self.assertEqual(m["niet_beoordeeld"], self.skills)

	def test_match_telt_beoordeling_en_assessment_en_vergeet_annuleren(self):
		plannen, vakkennis, leiding = self.skills
		gesprek = self._gesprek()
		# Een score van nul is een lege ster: die telt niet, en Leidinggeven blijft nog niet beoordeeld.
		self._beoordeling(gesprek.name, {plannen: 0.8, vakkennis: 0.6, leiding: 0})
		m = werving.match(self.sollicitant)
		self.assertEqual(m["match"], 70.0)
		self.assertEqual(m["niet_beoordeeld"], [leiding])
		self.assertEqual((self._velden().xyz_match, self._velden().xyz_beoordeelde_competenties), (70.0, 2))

		assessment = frappe.get_doc({"doctype": "Assessment", "sollicitant": self.sollicitant, "soort": "Capaciteiten", "datum": today(), "uitslag": "Twijfel",
			"scores": [{"skill": plannen, "rating": 0.4}, {"skill": f"Buiten {self.code}", "rating": 1}]})
		frappe.get_doc({"doctype": "Skill", "skill_name": f"Buiten {self.code}"}).insert()
		assessment.insert()
		self.assertEqual((assessment.vacature, assessment.functie), (self.vacature, self.functie))
		self.assertEqual(werving.match(self.sollicitant)["match"], 70.0)  # een concept telt nog niet
		assessment.submit()
		m = werving.match(self.sollicitant)
		self.assertEqual([(c["competentie"], c["score"], c["aantal"]) for c in m["competenties"]], [(plannen, 60.0, 2), (vakkennis, 60.0, 1)])
		self.assertEqual(m["match"], 60.0)
		self.assertEqual([c["competentie"] for c in m["buiten_profiel"]], [f"Buiten {self.code}"])
		self.assertEqual(self._velden().xyz_match, 60.0)

		assessment.cancel()
		self.assertEqual(self._velden().xyz_match, 70.0)

	def test_assessment_vraagt_een_uitslag(self):
		doc = frappe.get_doc({"doctype": "Assessment", "sollicitant": self.sollicitant, "soort": "Praktijkproef", "datum": today(), "scores": [{"skill": self.skills[0], "rating": 0.6}]}).insert()
		self.assertRaises(frappe.ValidationError, doc.submit)
		self.assertEqual(doc.gemiddelde, 60.0)

	def test_andere_functie_andere_match(self):
		gesprek = self._gesprek()
		self._beoordeling(gesprek.name, {self.skills[0]: 1})
		self.assertEqual(self._velden().xyz_match, 100.0)
		ander = frappe.get_doc({"doctype": "Designation", "designation_name": f"Calculator {self.code}"}).insert().name
		doc = frappe.get_doc("Job Applicant", self.sollicitant)
		doc.designation = ander
		doc.save()
		self.assertEqual((doc.xyz_match, doc.xyz_beoordeelde_competenties), (0, 0))

	# --- vervolgacties ----------------------------------------------------------------------------------------

	def _todo(self, gesprek, rij=0) -> frappe._dict:
		naam = frappe.db.get_value("Vervolgactie", {"parent": gesprek.name, "idx": rij + 1}, "todo")
		return frappe.db.get_value("ToDo", naam, ["name", "status", "allocated_to", "reference_type", "reference_name", "date"], as_dict=True) if naam else None

	def test_vervolgactie_wordt_todo_en_loopt_mee(self):
		gesprek = self._gesprek(acties=[{"actie": "Referenties nagaan", "wie": self.collega, "uiterlijk": add_days(today(), 3)}, {"actie": "Proefdag regelen", "wie": self.interviewer}])
		todo = self._todo(gesprek)
		self.assertEqual((todo.status, todo.allocated_to, todo.reference_type, todo.reference_name), ("Open", self.collega, "Interview", gesprek.name))
		self.assertEqual(str(todo.date), add_days(today(), 3))
		velden = self._velden()
		self.assertIn("Referenties nagaan", velden.xyz_volgende_actie)  # de vroegste datum eerst, zonder datum achteraan
		self.assertEqual(str(velden.xyz_laatste_gesprek), add_days(today(), -2))
		self.assertEqual([a.actie for a in werving.open_acties(self.sollicitant)], ["Referenties nagaan", "Proefdag regelen"])
		# De collega moet het gesprek kunnen openen.
		self.assertTrue(frappe.has_permission("Interview", "read", gesprek.name, user=self.collega))

		# Gedaan sluit de ToDo; de volgende actie schuift door.
		gesprek.reload()
		gesprek.xyz_vervolgacties[0].status = "Gedaan"
		gesprek.save()
		self.assertEqual(self._todo(gesprek).status, "Closed")
		self.assertIn("Proefdag regelen", self._velden().xyz_volgende_actie)

		# Een andere persoon: de oude ToDo vervalt, de nieuwe staat bij de ander.
		gesprek.reload()
		oud = self._todo(gesprek, 1).name
		gesprek.xyz_vervolgacties[1].wie = self.collega
		gesprek.save()
		self.assertEqual(frappe.db.get_value("ToDo", oud, "status"), "Cancelled")
		self.assertEqual(self._todo(gesprek, 1).allocated_to, self.collega)

		# Een verwijderde regel annuleert haar ToDo.
		gesprek.reload()
		weg = self._todo(gesprek, 1).name
		gesprek.xyz_vervolgacties = gesprek.xyz_vervolgacties[:1]
		gesprek.save()
		self.assertEqual(frappe.db.get_value("ToDo", weg, "status"), "Cancelled")
		self.assertIsNone(self._velden().xyz_volgende_actie)

	def test_todo_sluiten_zet_de_actie_op_gedaan(self):
		gesprek = self._gesprek(acties=[{"actie": "Voorstel arbeidsvoorwaarden", "wie": self.collega}])
		todo = frappe.get_doc("ToDo", self._todo(gesprek).name)
		todo.status = "Closed"
		todo.save(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value("Vervolgactie", {"parent": gesprek.name}, "status"), "Gedaan")
		self.assertIsNone(self._velden().xyz_volgende_actie)
		todo.reload()
		todo.status = "Open"
		todo.save(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value("Vervolgactie", {"parent": gesprek.name}, "status"), "Open")

	def test_vervolgactie_na_indienen_en_annuleren(self):
		gesprek = self._gesprek()
		gesprek.status = "Cleared"
		gesprek.submit()
		gesprek.append("xyz_vervolgacties", {"actie": "Contract opstellen", "wie": self.collega})
		gesprek.save()  # na indienen: alleen de vervolgacties mogen nog wijzigen
		todo = self._todo(gesprek)
		self.assertEqual(todo.status, "Open")
		gesprek.reload()
		gesprek.cancel()
		self.assertEqual(frappe.db.get_value("ToDo", todo.name, "status"), "Cancelled")
		self.assertIsNone(self._velden().xyz_laatste_gesprek)

	# --- het rapport ------------------------------------------------------------------------------------------

	def test_rapport_geeft_rijen(self):
		from openaec_bouw.openaec_bouw.report.werving import werving as rapport

		gesprek = self._gesprek(dag=add_days(today(), -5), acties=[{"actie": "Referenties nagaan", "wie": self.collega}])
		self._beoordeling(gesprek.name, {self.skills[0]: 0.8})
		self._gesprek(dag=add_days(today(), 4))
		tweede = frappe.get_doc({"doctype": "Job Applicant", "applicant_name": f"Tweede Sollicitant {self.code}", "email_id": f"tweede-{self.code}@{DOMEIN}", "job_title": self.vacature, "designation": self.functie}).insert().name
		kolommen, rijen, _boodschap, _grafiek, samenvatting = rapport.execute({"company": self.bedrijf, "vacature": self.vacature})
		self.assertEqual([r["sollicitant"] for r in rijen], [self.sollicitant, tweede])  # de beste match bovenaan
		eerste = rijen[0]
		self.assertEqual((eerste["match"], eerste["beoordeeld"], eerste["gesprekken"], eerste["open_acties"]), (80.0, "1 / 3", 2, 1))
		self.assertEqual((str(eerste["laatste_gesprek"]), str(eerste["volgend_gesprek"])), (add_days(today(), -5), add_days(today(), 4)))
		self.assertIn(self.code, eerste["bij_wie"])
		self.assertIn("sollicitant", [k["fieldname"] for k in kolommen])
		self.assertEqual(samenvatting[0]["value"], 2)
		self.assertEqual(rapport.execute({"functie": f"Bestaat niet {self.code}"})[1], [])

	def test_profiel_voor_het_formulier(self):
		gesprek = self._gesprek(acties=[{"actie": "Referenties nagaan", "wie": self.collega}])
		self._beoordeling(gesprek.name, {self.skills[1]: 0.5})
		uit = werving.profiel(self.sollicitant)
		self.assertEqual(uit["match"], 50.0)
		self.assertEqual(len(uit["acties"]), 1)
		self.assertEqual(uit["assessments"], [])

	# --- de demo ----------------------------------------------------------------------------------------------

	def test_demo_twee_keer_niets_dubbel(self):
		from openaec_bouw import demo, demo_dagelijks

		medewerker = frappe.get_doc({"doctype": "Employee", "first_name": "Proef", "last_name": f"Interviewer {self.code}", "gender": "Female", "date_of_birth": "1985-01-01", "date_of_joining": "2020-01-01",
			"company": self.bedrijf, "user_id": self.interviewer}).insert()
		self.assertTrue(medewerker.user_id)

		def tel():
			vacatures = frappe.get_all("Job Opening", filters={"description": ("like", f"%{demo.MERK}%")}, pluck="name")
			sollicitanten = frappe.get_all("Job Applicant", filters={"job_title": ("in", vacatures or [""])}, pluck="name")
			gesprekken = frappe.get_all("Interview", filters={"job_applicant": ("in", sollicitanten or [""])}, pluck="name")
			return {
				"vacatures": len(vacatures), "sollicitanten": len(sollicitanten), "gesprekken": len(gesprekken),
				"beoordelingen": frappe.db.count("Interview Feedback", {"interview": ("in", gesprekken or [""])}),
				"assessments": frappe.db.count("Assessment", {"sollicitant": ("in", sollicitanten or [""])}),
				"todo": frappe.db.count("ToDo", {"reference_type": "Interview", "reference_name": ("in", gesprekken or [""])}),
				"competenties": frappe.db.count("Designation Skill", {"parent": ("in", list(demo_dagelijks.COMPETENTIES)), "parenttype": "Designation"}),
				"soorten": frappe.db.count("Interview Type", {"interview_type_name": ("like", "% gesprek %")}),
			}

		with patch.object(demo_dagelijks, "_bedrijven", return_value=[self.bedrijf]):
			uit = demo_dagelijks._werving(random.Random(1))
			eerst = tel()
			self.assertGreater(eerst["vacatures"], 0, uit)
			self.assertGreater(eerst["gesprekken"], 0)
			self.assertGreater(eerst["beoordelingen"], 0)
			self.assertGreater(eerst["todo"], 0)
			self.assertGreaterEqual(eerst["competenties"], len(demo_dagelijks.VACATURES) * 5)
			self.assertTrue(any(frappe.db.get_value("Job Applicant", s, "xyz_match") for s in frappe.get_all("Job Applicant", filters={"email_id": ("like", f"%@{demo_dagelijks.DOMEIN}")}, pluck="name")))
			weer = demo_dagelijks._werving(random.Random(2))
			self.assertTrue(weer["bestond_al"])
			self.assertEqual((weer["gesprekken"], weer["beoordelingen"], weer["competenties"]), (0, 0, 0))
			self.assertEqual(tel(), eerst)
