// Borgingsmoment: bewijs vastleggen met de plek waar het is gemaakt.
frappe.ui.form.on("Borgingsmoment", {
	refresh(frm) {
		if (frm.doc.stoppunt && !frm.doc.akkoord_borger) frm.dashboard.add_comment(__("Stoppunt: het werk wacht op het akkoord van de kwaliteitsborger"), "orange", true);
		if (navigator.geolocation)
			frm.add_custom_button(__("Plek bij nieuw bewijs"), () =>
				navigator.geolocation.getCurrentPosition((p) => {
					(frm.doc.waarnemingen || []).filter((w) => !w.breedte).forEach((w) => {
						frappe.model.set_value(w.doctype, w.name, "breedte", p.coords.latitude);
						frappe.model.set_value(w.doctype, w.name, "lengte", p.coords.longitude);
					});
				}, () => frappe.msgprint(__("De plek is niet beschikbaar"))));
	},
});
