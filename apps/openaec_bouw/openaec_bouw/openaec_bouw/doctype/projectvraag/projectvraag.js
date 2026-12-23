// Een vraag gaat naar een klant of een leverancier; een andere partij staat alleen met haar naam.
frappe.ui.form.on("Projectvraag", {
	setup(frm) {
		frm.set_query("aan_soort", () => ({ filters: { name: ["in", ["Customer", "Supplier"]] } }));
	},
	refresh(frm) {
		const laat = frm.doc.status === "Gesteld" && frm.doc.antwoord_voor && frm.doc.antwoord_voor < frappe.datetime.get_today();
		if (laat) {
			frm.dashboard.set_headline_alert(__("Te laat: het antwoord was nodig vóór {0}", [frappe.datetime.str_to_user(frm.doc.antwoord_voor)]), "red");
		}
	},
	aan(frm) {
		frm.set_value("aan_naam", null);
	},
});
