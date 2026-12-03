// Vergaderverslag: open punten uit het vorige verslag overnemen en de actiepunten taken maken.
frappe.ui.form.on("Vergaderverslag", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Open punten overnemen"), () =>
			frappe.call({ method: "openaec_bouw.vergaderingen.neem_open_punten_over", args: { naam: frm.doc.name }, freeze: true }).then((r) => {
				frappe.show_alert({ message: __("{0} punten overgenomen", [r.message.overgenomen]), indicator: "green" });
				frm.reload_doc();
			}), __("Actiepunten"));
		frm.add_custom_button(__("Taken maken"), () =>
			frappe.call({ method: "openaec_bouw.vergaderingen.maak_taken", args: { naam: frm.doc.name }, freeze: true }).then((r) => {
				frappe.show_alert({ message: __("{0} taken gemaakt", [r.message.gemaakt]), indicator: "green" });
				frm.reload_doc();
			}), __("Actiepunten"));
		if (frm.doc.vergaderlink) frm.add_custom_button(__("Deelnemen"), () => window.open(frm.doc.vergaderlink, "_blank", "noopener"));
		const open = (frm.doc.actiepunten || []).filter((a) => a.status === "Open").length;
		if (open) frm.dashboard.add_comment(__("{0} actiepunten staan open", [open]), "blue", true);
	},
});
