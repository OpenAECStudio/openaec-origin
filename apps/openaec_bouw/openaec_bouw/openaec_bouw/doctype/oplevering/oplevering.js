// Oplevering: ondertekenen legt de opname vast; daarna de volgende stap en het proces-verbaal.
frappe.ui.form.on("Oplevering", {
	setup(frm) {
		frm.set_query("bouwnummer", () => (frm.doc.project ? { filters: { project: frm.doc.project } } : {}));
	},
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Proces-verbaal (pdf)"), () => window.open(`/api/method/openaec_bouw.oplevering.proces_verbaal_pdf?naam=${encodeURIComponent(frm.doc.name)}`, "_blank"));
		if (frm.doc.status === "Getekend") {
			frm.dashboard.set_headline_alert(
				frm.doc.open_punten ? __("Getekend op {0}; nog {1} punten open.", [frappe.datetime.str_to_user(frm.doc.getekend_op), frm.doc.open_punten]) : __("Getekend op {0}.", [frappe.datetime.str_to_user(frm.doc.getekend_op)]),
				frm.doc.open_punten ? "orange" : "green",
			);
			if (frm.doc.stap !== "Oplevering" || frm.doc.uitkomst === "Niet aanvaard")
				frm.add_custom_button(__("Volgende stap"), () =>
					frappe.call({ method: "openaec_bouw.oplevering.volgende_stap", args: { naam: frm.doc.name }, freeze: true }).then((r) => frappe.set_route("Form", "Oplevering", r.message)),
				);
			return;
		}
		if (frm.doc.status === "Vervallen") return;
		frm.add_custom_button(__("Ondertekenen en vastleggen"), () =>
			frappe.confirm(__("Na het ondertekenen verandert alleen nog het herstel van de punten. Doorgaan?"), () => {
				frm.set_value("status", "Getekend");
				frm.save();
			}),
		).addClass("btn-primary");
	},
});
