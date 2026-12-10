// Vanuit een element naar het werkscherm Vastgoed: het ding in zijn ruimte, in het model van het gebouw.
frappe.ui.form.on("Gebouwelement", {
	refresh(frm) {
		if (frm.is_new()) return;
		// Een QR-sticker voor op de installatie: scannen opent dit formulier.
		frm.add_custom_button(__("QR-sticker"), () => window.open(`/etiketten?soort=e&namen=${encodeURIComponent(frm.doc.name)}`, "_blank"));
		if (!frm.doc.gebouw) return;
		frm.add_custom_button(__("Toon in het model"), () => {
			frappe.call({ method: "openaec_bouw.vastgoed_scherm.waar", args: { doctype: "Gebouwelement", naam: frm.doc.name } }).then((r) => {
				const w = r.message;
				frappe.set_route(...["vastgoed", w.locatie, w.gebouw, w.element].filter(Boolean));
			});
		});
	},
});
