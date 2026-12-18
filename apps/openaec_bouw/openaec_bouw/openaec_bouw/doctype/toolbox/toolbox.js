// Toolbox: de deelnemers komen uit de weekstaten van het project.
frappe.ui.form.on("Toolbox", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.project) return;
		frm.add_custom_button(__("Deelnemers van het project"), () =>
			frappe.call({ method: "openaec_bouw.kam.deelnemers_van_project", args: { toolbox: frm.doc.name }, freeze: true }).then((r) => {
				frappe.show_alert({ message: __("{0} deelnemers toegevoegd", [r.message.toegevoegd]), indicator: "green" });
				frm.reload_doc();
			}),
		);
	},
	project(frm) {
		if (!frm.doc.project) return;
		frappe.db.get_value("Project", frm.doc.project, "company").then(({ message: p }) => p.company && frm.set_value("bedrijf", p.company));
	},
});
