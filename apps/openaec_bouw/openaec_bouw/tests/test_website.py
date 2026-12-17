"""Website per bedrijf: adressen, wat een bezoeker ziet, het afgesloten sjabloon en publiceren met de sleutel."""

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import bedrijfsinstellingen, website


class TestWebsite(IntegrationTestCase):
	def setUp(self):
		frappe.local.lang = "nl"  # de tests lezen de brontaal
		frappe.set_user("Administrator")
		if not frappe.db.count("Company"):
			self.skipTest("ERPNext is op deze site niet ingericht (geen bedrijf)")
		self.bedrijf = frappe.get_all("Company", pluck="name", order_by="name", limit=1)[0]
		inst = bedrijfsinstellingen.voor(self.bedrijf)
		inst.update({"website_aan": 1, "website_code": "Proef Bouw & Zn.", "website_kop": "Bouwen <met> aandacht", "website_contact": "Dorpsstraat 1", "huisstijl_kleur": "#aa3300"})
		inst.save()
		# Rechtstreeks in de database, zoals een oude waarde of een import: het sjabloon moet het als tekst tonen.
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf, "website_kop", "Bouwen <met> aandacht")
		self.code = inst.website_code
		self.start = self._pagina("Welkom", voorpagina=1, inhoud="<p>Tekst van de <b>voorpagina</b>.</p>")
		self.diensten = self._pagina("Onze diensten", samenvatting="Wat we doen & laten", inhoud="<p>Nieuwbouw.</p>")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _pagina(self, titel, **velden):
		return frappe.get_doc({"doctype": "Websitepagina", "bedrijf": self.bedrijf, "titel": titel, "gepubliceerd": 1, "in_menu": 1, **velden}).insert()

	def _toon(self, pad):
		r = website.Renderer(pad)
		return r.pagina if r.can_render() else None

	def test_adressen(self):
		self.assertEqual(self.code, "proef-bouw-zn")
		self.assertEqual((self.start.adres, self.diensten.adres), ("", "onze-diensten"))
		self.assertRaises(frappe.ValidationError, self._pagina, "Tweede voorpagina", voorpagina=1)
		self.assertRaises(frappe.ValidationError, self._pagina, "Onze diensten")
		inst = bedrijfsinstellingen.voor(self.bedrijf)
		inst.website_domein = "https://WWW.Voorbeeld.test/"
		inst.save()
		self.assertEqual(inst.website_domein, "www.voorbeeld.test")
		inst.website_domein = "geen domein"
		self.assertRaises(frappe.ValidationError, inst.save)

	def test_wat_een_bezoeker_ziet(self):
		frappe.set_user("Guest")
		start = self._toon(f"w/{self.code}")
		self.assertIn("Tekst van de <b>voorpagina</b>.", start)
		# De tekst van de pagina is opmaak; al het andere is tekst.
		self.assertIn("Bouwen &lt;met&gt; aandacht", start)
		self.assertIn("Wat we doen &amp; laten", start)
		self.assertIn(f'href="/w/{self.code}/onze-diensten"', start)
		self.assertIn("--kleur: #aa3300", start)
		diensten = self._toon(f"w/{self.code}/onze-diensten")
		self.assertIn("<title>Onze diensten · ", diensten)
		self.assertIn('class="actief"', diensten)
		for pad in (f"w/{self.code}/bestaat-niet", "w/onbekend", f"w/{self.code}/onze-diensten/dieper", f"w/{self.code}/../x", "w"):
			self.assertIsNone(self._toon(pad), pad)

	def test_niet_gepubliceerd_of_uitgezet_bestaat_niet(self):
		self.diensten.db_set("gepubliceerd", 0)
		self.assertIsNone(self._toon(f"w/{self.code}/onze-diensten"))
		self.assertNotIn("onze-diensten", self._toon(f"w/{self.code}"))
		frappe.db.set_value("Bedrijfsinstellingen", self.bedrijf, "website_aan", 0)
		self.assertIsNone(self._toon(f"w/{self.code}"))

	def test_variant_vervangt_het_sjabloon(self):
		variant = frappe.get_doc({"doctype": "Websitevariant", "bedrijf": self.bedrijf, "sjabloon": "<html><style>{{ stijl }}</style><h1>EIGEN {{ pagina.titel }}</h1>{{ pagina.inhoud }}</html>", "stijl": "h1 { color: red } </style><script>alert(1)</script>"}).insert()
		uit = self._toon(f"w/{self.code}")
		self.assertIn("<h1>EIGEN Welkom</h1>", uit)
		self.assertNotIn("<script", uit)
		self.assertEqual(uit.count("</style>"), 1)
		variant.db_set("actief", 0)
		self.assertNotIn("EIGEN", self._toon(f"w/{self.code}"))

	def test_sjabloon_is_afgesloten(self):
		# Geen Frappe, geen database, geen weg naar Python.
		for sjabloon in ("{{ frappe.db.get_value('User', 'Administrator', 'email') }}", "{{ ''.__class__.__mro__[1].__subclasses__() }}", "{{ pagina.inhoud.__class__.__init__.__globals__ }}", "{% for x in range(999999999) %}{% endfor %}"):
			self.assertTrue(website.proef(sjabloon, ""), sjabloon)
		self.assertIsNone(website.proef("<p>{{ bedrijf.naam }}</p>", ""))
		self.assertIsNone(website.proef(*website.standaard()))
		self.assertRaises(frappe.ValidationError, frappe.get_doc({"doctype": "Websitevariant", "bedrijf": self.bedrijf, "sjabloon": "{% if %}"}).insert)

	def test_variant_met_een_fout_valt_terug(self):
		variant = frappe.get_doc({"doctype": "Websitevariant", "bedrijf": self.bedrijf, "sjabloon": "<p>goed</p>"}).insert()
		# Een fout die pas met echte gegevens optreedt.
		variant.db_set("sjabloon", "{{ menu[5].titel.bestaat_niet() }}")
		uit = self._toon(f"w/{self.code}")
		self.assertIn("Tekst van de <b>voorpagina</b>.", uit)
		self.assertTrue(frappe.db.get_value("Websitevariant", variant.name, "melding"))

	def test_publiceren_met_de_sleutel(self):
		variant = frappe.get_doc({"doctype": "Websitevariant", "bedrijf": self.bedrijf, "sjabloon": "<p>versie 1</p>"}).insert()
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, website.publiceer, "x" * 40, "<p>nieuw</p>")
		self.assertRaises(frappe.ValidationError, website.publiceer, variant.sleutel, "{% for %}", versie="kapot")
		frappe.set_user("Administrator")
		variant.reload()
		self.assertEqual(variant.sjabloon, "<p>versie 1</p>")
		self.assertIn("geweigerd", variant.melding)
		frappe.set_user("Guest")
		uit = website.publiceer(variant.sleutel, "<p>versie 2 van {{ bedrijf.naam }}</p>", "p { margin: 0 }", "abc123")
		self.assertEqual(uit["versie"], "abc123")
		self.assertIn("<p>versie 2 van ", self._toon(f"w/{self.code}"))
		frappe.set_user("Administrator")
		variant.reload()
		self.assertEqual((variant.versie, variant.melding), ("abc123", None))
