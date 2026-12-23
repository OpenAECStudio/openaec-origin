// De partij van een garantie is een klant (afgegeven) of een leverancier (ontvangen).
const BG_PARTIJ = { "Afgegeven aan opdrachtgever": "Customer", "Ontvangen van onderaannemer of leverancier": "Supplier" };

frappe.ui.form.on("Bankgarantie", {
	setup(frm) {
		frm.set_query("partij_soort", () => ({ filters: { name: ["in", ["Customer", "Supplier"]] } }));
	},
	richting(frm) {
		const soort = BG_PARTIJ[frm.doc.richting];
		if (soort && frm.doc.partij_soort !== soort) {
			frm.set_value({ partij_soort: soort, partij: null, partij_naam: null });
		}
	},
	partij(frm) {
		frm.set_value("partij_naam", null);
	},
});
