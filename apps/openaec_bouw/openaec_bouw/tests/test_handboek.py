"""Het handboek: pagina's van het bedrijf en van de groep, alleen gepubliceerd, en het bevestigen van verplichte pagina's."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import handboek, intranet


class TestHandboek(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name")[0]

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _pagina(self, titel, **velden):
		return frappe.get_doc({"doctype": "Handboekpagina", "titel": titel, "hoofdstuk": "Proef", "bedrijf": self.bedrijf, "gepubliceerd": 1, "tekst": "<p>Tekst</p>", **velden}).insert()

	def test_bedrijf_of_groep_is_verplicht(self):
		doc = frappe.get_doc({"doctype": "Handboekpagina", "titel": "Zonder bedrijf", "hoofdstuk": "Proef"})
		self.assertRaises(frappe.ValidationError, doc.insert)

	def test_alleen_gepubliceerd_van_het_bedrijf_of_de_groep(self):
		eigen = self._pagina("Eigen pagina", volgorde=2)
		concept = self._pagina("Concept", gepubliceerd=0)
		groep = frappe.get_doc({"doctype": "Handboekpagina", "titel": "Van de groep", "hoofdstuk": "Proef", "voor_groep": 1, "gepubliceerd": 1, "volgorde": 1}).insert()
		namen = [p.name for p in handboek.paginas(self.bedrijf)]
		self.assertIn(eigen.name, namen)
		self.assertIn(groep.name, namen)
		self.assertNotIn(concept.name, namen)
		# Binnen het hoofdstuk: de volgorde.
		proef = next(h for h in handboek.hoofdstukken(self.bedrijf) if h.titel == "Proef")
		self.assertLess([p.name for p in proef.paginas].index(groep.name), [p.name for p in proef.paginas].index(eigen.name))
		# Een ander bedrijf ziet de groep wel en het eigen niet.
		self.assertEqual([p.name for p in handboek.paginas("Bestaat niet BV") if p.name in (eigen.name, groep.name)], [groep.name])
		self.assertRaises(frappe.PermissionError, handboek.pagina, concept.name, self.bedrijf)
		self.assertRaises(frappe.PermissionError, handboek.pagina, eigen.name, "Bestaat niet BV")
		self.assertEqual(handboek.pagina(eigen.name, self.bedrijf).titel, "Eigen pagina")

	def test_tekst_wordt_schoongemaakt(self):
		p = self._pagina("Met script", tekst='<p>Goed</p><script>alert(1)</script>')
		self.assertNotIn("<script", handboek.pagina(p.name, self.bedrijf).tekst)

	def test_bevestigen_en_een_nieuwe_versie(self):
		p = self._pagina("Verplicht lezen", verplicht=1)
		eerst = next(x for x in handboek.paginas(self.bedrijf) if x.name == p.name)
		self.assertTrue(eerst.te_lezen)
		toegang = frappe._dict(bedrijf=self.bedrijf, bedrijven=[self.bedrijf], medewerker=None)
		with patch.object(intranet, "toegang", return_value=toegang):
			handboek.bevestig(p.name)
			handboek.bevestig(p.name)  # een tweede keer telt niet dubbel
		self.assertEqual(frappe.db.count("Handboek Gelezen", {"pagina": p.name}), 1)
		self.assertFalse(next(x for x in handboek.paginas(self.bedrijf) if x.name == p.name).te_lezen)
		self.assertTrue(handboek.pagina(p.name, self.bedrijf).gelezen)
		# Een nieuwe versie: opnieuw lezen.
		self.assertEqual(handboek.nieuwe_versie(p.name)["versie"], 2)
		self.assertTrue(next(x for x in handboek.paginas(self.bedrijf) if x.name == p.name).te_lezen)

	def test_bevestigen_kan_alleen_in_het_eigen_handboek(self):
		p = self._pagina("Van een ander")
		toegang = frappe._dict(bedrijf="Ander BV", bedrijven=["Ander BV"], medewerker=None)
		with patch.object(intranet, "toegang", return_value=toegang):
			self.assertRaises(frappe.PermissionError, handboek.bevestig, p.name)

	def test_wie_las_nog_niet(self):
		p = self._pagina("Voor iedereen", verplicht=1)
		gebruiker = "handboek-proef@voorbeeld.test"
		if not frappe.db.exists("User", gebruiker):
			frappe.get_doc({"doctype": "User", "email": gebruiker, "first_name": "Proef", "send_welcome_email": 0}).insert()
		mw = frappe.get_doc(
			{"doctype": "Employee", "first_name": "Proef", "last_name": "Lezer", "company": self.bedrijf, "gender": "Male", "date_of_birth": "1990-01-01", "date_of_joining": "2020-01-01", "user_id": gebruiker}
		).insert()
		self.assertIn(mw.name, [m["name"] for m in handboek.nog_niet_gelezen(p.name)])
		frappe.get_doc({"doctype": "Handboek Gelezen", "pagina": p.name, "gebruiker": gebruiker, "versie": 1}).insert()
		self.assertNotIn(mw.name, [m["name"] for m in handboek.nog_niet_gelezen(p.name)])
