// Een goedkeuringsstroom: alleen de soorten documenten waar de goedkeuring voor is ingericht (goedkeuring.SOORTEN).
frappe.ui.form.on("Goedkeuringsstroom", {
	setup(frm) {
		frm.set_query("soort", () => ({ filters: { name: ["in", frappe.boot.xyz_goedkeuring_soorten || []] } }));
		frm.set_query("afdeling", () => ({ filters: { company: frm.doc.bedrijf } }));
		frm.set_query("project", () => ({ filters: { company: frm.doc.bedrijf } }));
	},
	refresh(frm) {
		frm.set_intro(__("Zolang deze stroom actief is, gaat hij voor de grenzen in de Bedrijfsinstellingen. Een document van deze soort kan pas ingediend worden als elke stap akkoord is."), "blue");
	},
});
