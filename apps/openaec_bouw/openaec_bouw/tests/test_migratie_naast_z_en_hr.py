"""Migreren op een omgeving met Z en een half geïnstalleerde Frappe HR (0.14.3)."""

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import personeel
from openaec_bouw.patches import z_velden_van_het_bedrijf


class TestMigratieNaastZEnHr(IntegrationTestCase):
	def test_patch_doet_niets_zonder_velden_van_z(self):
		kolommen = frappe.db.get_table_columns("Company")
		z_velden_van_het_bedrijf.execute()
		self.assertEqual(frappe.db.get_table_columns("Company"), kolommen)

	def test_halve_installatie_van_hr_wordt_afgemaakt(self):
		if "hrms" not in frappe.get_installed_apps():
			self.skipTest("Frappe HR staat niet op deze site")
		self.assertEqual(personeel._hr_mist(), [])
		# Het eigen veld blijft staan, de kolom is weg: zo liet de gestrande installatie het achter.
		frappe.db.sql_ddl("alter table `tabDesignation` drop column `appraisal_template`")
		frappe.clear_cache()
		self.assertEqual(personeel._hr_mist(), ["Designation"])
		personeel.maak_hr_af()
		self.assertTrue(frappe.db.has_column("Designation", "appraisal_template"))
		self.assertEqual(personeel._hr_mist(), [])
