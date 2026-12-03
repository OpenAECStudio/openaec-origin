"""De boom van mogelijkheden: de boom klopt met de app, en de stand volgt modules, apps en de routekaart."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from openaec_bouw import mogelijkheden, profiel


def _vind(overzicht: dict, pad: str) -> dict:
	tak, *rest = pad.split("/")
	onderdelen = next(t for t in overzicht["takken"] if t["id"] == tak)["onderdelen"]
	for stap in rest:
		onderdeel = next(o for o in onderdelen if o["id"] == stap)
		onderdelen = onderdeel["onderdelen"]
	return onderdeel


class TestMogelijkheden(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		profiel.draai_terug()

	def test_boom_klopt(self):
		takken = mogelijkheden.boom()
		self.assertEqual(len({t["id"] for t in takken}), len(takken))
		paden, gebruikt = set(), set()
		for tak in takken:
			self.assertTrue(tak["titel"] and tak["onderdelen"], tak["id"])
			for pad, onderdeel in mogelijkheden.loop(tak["onderdelen"], (tak["id"],)):
				self.assertNotIn(pad, paden, f"dubbel onderdeel {'/'.join(pad)}")
				paden.add(pad)
				self.assertTrue(onderdeel["titel"] and onderdeel["omschrijving"], "/".join(pad))
				bronnen = [b for b in mogelijkheden.BRONNEN if b in onderdeel]
				self.assertLessEqual(len(bronnen), 1, f"{'/'.join(pad)} heeft meer dan één bron")
				# Wat direct aan een tak hangt, zegt zelf waar het vandaan komt.
				if len(pad) == 2:
					self.assertTrue(bronnen, f"{'/'.join(pad)} heeft geen bron")
				if "module" in onderdeel:
					gebruikt.add(onderdeel["module"])
		# Elke module van de app hangt in de boom, en de boom noemt geen module die er niet is.
		self.assertEqual(gebruikt, set(profiel.modules()))

	def test_per_bedrijf_is_een_veld(self):
		velden = {f.fieldname for f in frappe.get_meta("Bedrijfsinstellingen").fields if f.fieldtype == "Check"}
		for tak in mogelijkheden.boom():
			for pad, onderdeel in mogelijkheden.loop(tak["onderdelen"], (tak["id"],)):
				if onderdeel.get("per_bedrijf"):
					self.assertIn(onderdeel["per_bedrijf"], velden, "/".join(pad))

	def test_stand_volgt_module(self):
		with patch.object(profiel, "ingeschakeld", return_value=["basis"]):
			uit = mogelijkheden.overzicht()
			self.assertEqual(_vind(uit, "bedrijf/basis")["stand"], "aan")
			magazijn = _vind(uit, "voorraad/magazijn")
			self.assertEqual(magazijn["stand"], "uit")
			self.assertTrue(magazijn["schakelbaar"])
			self.assertNotIn("open", magazijn)
			# Onderdelen zonder eigen bron volgen de ouder; wat nog komt, blijft "komt".
			self.assertEqual(_vind(uit, "voorraad/magazijn/scanner")["stand"], "uit")
			self.assertEqual(_vind(uit, "voorraad/magazijn/telronde")["stand"], "komt")
			self.assertFalse(mogelijkheden.staat_aan("voorraad/magazijn/scanner"))
		with patch.object(profiel, "ingeschakeld", return_value=["basis", "voorraad"]):
			uit = mogelijkheden.overzicht()
			magazijn = _vind(uit, "voorraad/magazijn")
			self.assertEqual(magazijn["stand"], "aan")
			self.assertEqual(magazijn["open"], "/desk/magazijn")
			self.assertEqual({b["naam"] for b in magazijn["bedrijven"]}, set(frappe.get_all("Company", pluck="name")))
			self.assertEqual(_vind(uit, "voorraad/magazijn/scanner")["stand"], "aan")
			self.assertEqual(_vind(uit, "codes/streepjescodes")["stand"], "aan")
			self.assertTrue(mogelijkheden.staat_aan("voorraad/magazijn/scanner"))
			self.assertFalse(mogelijkheden.staat_aan("voorraad/magazijn/telronde"))
			self.assertFalse(mogelijkheden.staat_aan("voorraad/bestaat-niet"))

	def test_stand_volgt_app(self):
		with patch.object(frappe, "get_installed_apps", return_value=["frappe", "erpnext", "hrms", "openaec_bouw"]):
			uit = mogelijkheden.overzicht()
			self.assertEqual(_vind(uit, "projecten/werkschermen")["stand"], "ontbreekt")
			self.assertEqual(_vind(uit, "projecten/aannemerij/calculatie")["stand"], "ontbreekt")
			self.assertEqual(_vind(uit, "communicatie/e-mail")["stand"], "altijd")
			self.assertEqual(_vind(uit, "communicatie/e-mail/post")["stand"], "ontbreekt")
			self.assertEqual(_vind(uit, "financien/btw/btw-aangifte")["stand"], "altijd")
			self.assertEqual(_vind(uit, "financien/btw/digipoort")["stand"], "komt")
		with patch.object(frappe, "get_installed_apps", return_value=["frappe", "erpnext", "hrms", "openaec_bouw", "y_next"]):
			self.assertEqual(_vind(mogelijkheden.overzicht(), "projecten/werkschermen")["stand"], "altijd")
		# Een module die op een app wacht, is niet te schakelen.
		with patch.object(frappe, "get_installed_apps", return_value=["frappe", "erpnext", "openaec_bouw"]):
			loon = _vind(mogelijkheden.overzicht(), "personeel/loon")
			self.assertEqual(loon["vereist"], ["hrms"])
			self.assertFalse(loon["schakelbaar"])

	def test_telling_telt_alles(self):
		uit = mogelijkheden.overzicht()
		aantal = sum(1 for tak in mogelijkheden.boom() for _ in mogelijkheden.loop(tak["onderdelen"]))
		self.assertEqual(sum(uit["telling"].values()), aantal)
		self.assertEqual(sum(sum(t["telling"].values()) for t in uit["takken"]), aantal)

	def test_alleen_beheerder_schakelt(self):
		gebruiker = "mogelijkheden-test@example.com"
		if not frappe.db.exists("User", gebruiker):
			frappe.get_doc({"doctype": "User", "email": gebruiker, "first_name": "Test", "send_welcome_email": 0, "roles": [{"role": "Projects User"}]}).insert(ignore_permissions=True)
		frappe.set_user(gebruiker)
		uit = mogelijkheden.overzicht()
		self.assertFalse(uit["beheerder"])
		self.assertFalse(_vind(uit, "voorraad/magazijn")["schakelbaar"])
		self.assertRaises(frappe.PermissionError, profiel.zet_module, "voorraad", 1)

	def test_portaalgebruiker_ziet_niets(self):
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, mogelijkheden.overzicht)
