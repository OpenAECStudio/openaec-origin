// Materieeluitgifte: een verhuur die terug is, op een conceptfactuur zetten.
frappe.ui.form.on("Materieeluitgifte", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.klant || frm.doc.status !== "Terug" || frm.doc.verkoopfactuur) return;
		frm.add_custom_button(__("Verhuur factureren"), () =>
			frappe.call({ method: "openaec_bouw.materieel.verhuurfactuur", args: { uitgifte: frm.doc.name }, freeze: true }).then((r) => frappe.set_route("Form", "Sales Invoice", r.message)),
		);
	},
});
