// Borgingsafwijking: een herstellink voor de onderaannemer, die zonder account het herstel meldt met een foto.
frappe.ui.form.on("Borgingsafwijking", {
	refresh(frm) {
		if (frm.is_new() || ["Hersteld", "Gesloten"].includes(frm.doc.status)) return;
		frm.add_custom_button(__("Herstellink voor de onderaannemer"), () =>
			frappe.call({ method: "openaec_bouw.borging.maak_herstellink", args: { afwijking: frm.doc.name }, freeze: true }).then((r) => {
				frappe.utils.copy_to_clipboard(r.message.link);
				frappe.show_alert({ message: __("Link op het klembord, geldig tot {0}", [r.message.tot]), indicator: "green" });
				frm.reload_doc();
			}));
	},
});
