// Codes en etiketten: een QR-sticker voor dit magazijn of vak; de scanner weet dan waar je staat.
frappe.ui.form.on("Warehouse", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.is_group) return;
		frm.add_custom_button(__("QR-sticker"), () => window.open(`/etiketten?soort=m&namen=${encodeURIComponent(frm.doc.name)}`, "_blank"));
	},
});
