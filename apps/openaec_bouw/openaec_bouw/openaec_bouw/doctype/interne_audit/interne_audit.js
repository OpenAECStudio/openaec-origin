// Interne audit: een bevinding wordt een afwijking met de audit als bron.
frappe.ui.form.on("Interne Audit", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.status === "Vervallen") return;
		frm.add_custom_button(__("Afwijking"), () =>
			frappe.prompt(
				[
					{ fieldname: "onderwerp", fieldtype: "Data", label: __("Onderwerp"), reqd: 1 },
					{ fieldname: "details", fieldtype: "Small Text", label: __("Wat is er gezien") },
				],
				(w) =>
					frappe.call({ method: "openaec_bouw.kam_systeem.afwijking_uit_audit", args: { audit: frm.doc.name, ...w }, freeze: true }).then((r) => {
						frappe.show_alert({ message: __("Afwijking {0} gemaakt", [r.message]), indicator: "green" });
						frm.reload_doc();
					}),
				__("Afwijking uit deze audit"),
				__("Maken"),
			),
		);
		if (frm.doc.afwijkingen) {
			frm.add_custom_button(__("Afwijkingen bekijken"), () => frappe.set_route("List", "Non Conformance", { xyz_bron: frm.doc.name }));
		}
	},
});
