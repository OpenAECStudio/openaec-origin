// Loonaanlevering: het bestand voor het loonpakket maken, en de loonjournaalpost die terugkomt inlezen.
frappe.ui.form.on("Loonaanlevering", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status !== "Verwerkt") {
			frm.add_custom_button(frm.doc.bestand ? __("Bestand opnieuw maken") : __("Bestand voor het loonpakket maken"), () =>
				frappe.call({ method: "openaec_bouw.loonkoppeling.maak", args: { naam: frm.doc.name }, freeze: true }).then((r) => {
					frappe.show_alert({ message: __("{0} regels voor {1} medewerkers.", [r.message.regels, r.message.medewerkers]), indicator: r.message.let_op.length ? "orange" : "green" });
					frm.reload_doc();
				}),
			).addClass(frm.doc.bestand ? "" : "btn-primary");
		}
		if (frm.doc.status === "Aangeleverd") {
			frm.add_custom_button(__("Loonjournaalpost inlezen"), () => {
				new frappe.ui.FileUploader({
					restrictions: { allowed_file_types: [".csv"] },
					allow_multiple: false,
					make_attachments_public: false,
					on_success(bestand) {
						frappe.call({ method: "openaec_bouw.loonkoppeling.lees_journaalpost", args: { naam: frm.doc.name, file_url: bestand.file_url }, freeze: true }).then((r) => frappe.set_route("Form", "Journal Entry", r.message.journaalpost));
					},
				});
			});
		}
		if (frm.doc.let_op) frm.dashboard.set_headline_alert(frappe.utils.escape_html(frm.doc.let_op).replace(/\n/g, "<br>"), "orange");
	},
});
