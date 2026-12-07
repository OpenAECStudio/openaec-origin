import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import koppeling


def _naam(soort: str) -> str:
	return f"Proef {soort} {frappe.generate_hash(length=5)}"


class TestKoppeling(IntegrationTestCase):
	def test_relatie_krijgt_een_contact_en_een_bankrekening(self):
		klant = frappe.get_doc({"doctype": "Customer", "customer_name": _naam("klant")}).insert()
		mail = f"{frappe.generate_hash(length=8)}@voorbeeld.test"
		koppeling.relatie("Customer", klant.name, email=mail, telefoon="010 1234567", iban="NL91 ABNA 0417 1643 00")
		contact = frappe.db.get_value("Customer", klant.name, "customer_primary_contact")
		self.assertEqual(frappe.db.get_value("Contact Email", {"parent": contact}, "email_id"), mail)
		self.assertEqual(frappe.db.get_value("Contact Phone", {"parent": contact}, "phone"), "010 1234567")
		self.assertTrue(frappe.db.exists("Bank Account", {"iban": "NL91ABNA0417164300", "party_type": "Customer", "party": klant.name}))

	def test_tweede_keer_maakt_niets_dubbel_en_vult_alleen_aan(self):
		klant = frappe.get_doc({"doctype": "Customer", "customer_name": _naam("klant")}).insert()
		mail = f"{frappe.generate_hash(length=8)}@voorbeeld.test"
		for _keer in range(2):
			koppeling.relatie("Customer", klant.name, email=mail, iban="NL91ABNA0417164300")
		koppeling.relatie("Customer", klant.name, email=mail, mobiel="06 12345678")
		contact = frappe.db.get_value("Customer", klant.name, "customer_primary_contact")
		self.assertEqual(frappe.db.count("Contact Email", {"parent": contact}), 1)
		self.assertEqual(frappe.db.get_value("Contact Phone", {"parent": contact}, "phone"), "06 12345678")
		self.assertEqual(frappe.db.count("Bank Account", {"party_type": "Customer", "party": klant.name}), 1)

	def test_werkadres_van_het_project_wordt_een_adres(self):
		project = frappe.get_doc({"doctype": "Project", "project_name": _naam("project")}).insert()
		koppeling.project(project.name, straat="Kade 1", postcode="3011 AA", plaats="Rotterdam")
		adres = frappe.db.get_value("Project", project.name, "xyz_adres")
		self.assertEqual(frappe.db.get_value("Address", adres, ["address_line1", "city"]), ("Kade 1", "Rotterdam"))
		koppeling.project(project.name, straat="Kade 2", postcode="3011 AA", plaats="Rotterdam")
		self.assertEqual(frappe.db.get_value("Project", project.name, "xyz_adres"), adres)
		self.assertEqual(frappe.db.get_value("Address", adres, "address_line1"), "Kade 2")

	def test_een_zelf_gekozen_adres_blijft(self):
		project = frappe.get_doc({"doctype": "Project", "project_name": _naam("project")}).insert()
		eigen = frappe.get_doc({"doctype": "Address", "address_title": _naam("adres"), "address_type": "Other", "address_line1": "Eigen weg 5",
			"city": "Delft", "country": "Netherlands"}).insert()
		frappe.db.set_value("Project", project.name, "xyz_adres", eigen.name)
		koppeling.project(project.name, straat="Kade 1", plaats="Rotterdam")
		self.assertEqual(frappe.db.get_value("Address", eigen.name, "address_line1"), "Eigen weg 5")

	def test_projecttype_en_vestiging_ontstaan(self):
		soort, plek = _naam("soort"), _naam("vestiging")
		self.assertEqual(koppeling.projecttype(soort), soort)
		self.assertEqual(koppeling.vestiging(plek), plek)
		self.assertTrue(frappe.db.exists("Project Type", soort) and frappe.db.exists("Branch", plek))
		self.assertIsNone(koppeling.projecttype(" "))
