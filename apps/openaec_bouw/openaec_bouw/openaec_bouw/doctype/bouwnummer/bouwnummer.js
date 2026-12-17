// Bouwnummer: naar het scherm van de kopersbegeleider, met de optielijst en het model.
frappe.ui.form.on("Bouwnummer", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Opties en wensen"), () => frappe.set_route("kopers", frm.doc.name)).addClass("btn-primary");
		frm.add_custom_button(__("Wijzigingen"), () => frappe.set_route("List", "Wijziging", { bouwnummer: frm.doc.name }));
		if (frm.doc.open_wijzigingen) frm.dashboard.set_headline_alert(__("{0} wijzigingen zijn nog niet definitief.", [frm.doc.open_wijzigingen]), "orange");
	},
});
