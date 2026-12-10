// Werkplekinspectie: wat niet in orde is, wordt een taak in het project.
frappe.ui.form.on("Werkplekinspectie", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.project) return;
		if ((frm.doc.punten || []).some((r) => r.oordeel === "Niet in orde" && !r.taak)) {
			frm.add_custom_button(__("Taken maken"), () =>
				frappe.call({ method: "openaec_bouw.veiligheid.maak_taken", args: { doctype: frm.doctype, naam: frm.doc.name }, freeze: true }).then((r) => {
					frappe.show_alert({ message: __("{0} taken gemaakt", [r.message.gemaakt]), indicator: "green" });
					frm.reload_doc();
				}),
			);
		}
	},
	project(frm) {
		if (!frm.doc.project) return;
		frappe.db.get_value("Project", frm.doc.project, "company").then(({ message: p }) => p.company && frm.set_value("bedrijf", p.company));
	},
});
