// Vanuit een element naar het werkscherm Vastgoed: het ding in zijn ruimte, in het model van het gebouw.
frappe.ui.form.on("Gebouwelement", {
	refresh(frm) {
		if (frm.is_new()) return;
		// Een QR-sticker voor op de installatie: scannen opent dit formulier.
		frm.add_custom_button(__("QR-sticker"), () => window.open(`/etiketten?soort=e&namen=${encodeURIComponent(frm.doc.name)}`, "_blank"));
		// Keuringen: een nieuwe vastleggen, en bovenaan wat verlopen is of binnenkort verloopt.
		frm.add_custom_button(__("Keuring vastleggen"), () => frappe.new_doc("Keuring", { element: frm.doc.name }));
		frappe.call({ method: "openaec_bouw.keuringen.bij_element", args: { element: frm.doc.name } }).then((r) => {
			const let_op = (r.message || []).filter((k) => k.status !== "Geldig");
			if (!let_op.length) return;
			const regel = (k) =>
				k.status === "Afgekeurd"
					? __("{0}: afgekeurd", [__(k.soort)])
					: k.status === "Verlopen"
						? __("{0}: verlopen op {1}", [__(k.soort), frappe.datetime.str_to_user(k.geldig_tot)])
						: __("{0}: verloopt op {1}", [__(k.soort), frappe.datetime.str_to_user(k.geldig_tot)]);
			frm.dashboard.set_headline_alert(let_op.map(regel).join(" · "), let_op.some((k) => k.status !== "Verloopt binnenkort") ? "red" : "orange");
		});
		// Service: een werkbon voor deze installatie, of een storing melden als zij van een klant is.
		if (frm.doc.klant && frappe.model.can_create("Werkbon")) {
			frm.add_custom_button(__("Werkbon maken"), () => frappe.new_doc("Werkbon", { klant: frm.doc.klant, element: frm.doc.name, locatie: frm.doc.locatie, bedrijf: frm.doc.bedrijf }));
		}
		if (!frm.doc.gebouw) return;
		frm.add_custom_button(__("Toon in het model"), () => {
			frappe.call({ method: "openaec_bouw.vastgoed_scherm.waar", args: { doctype: "Gebouwelement", naam: frm.doc.name } }).then((r) => {
				const w = r.message;
				frappe.set_route(...["vastgoed", w.locatie, w.gebouw, w.element].filter(Boolean));
			});
		});
	},
});
