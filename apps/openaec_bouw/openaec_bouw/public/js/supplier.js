// Onderaanneming: bij een onderaannemer bovenaan wat er in het dossier ontbreekt (ketenaansprakelijkheid).
frappe.ui.form.on("Supplier", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.xyz_onderaannemer) return;
		frappe.call({ method: "openaec_bouw.onderaanneming.dossier_van", args: { leverancier: frm.doc.name } }).then((r) => {
			const d = r.message;
			if (!d) return;
			frm.dashboard.set_headline_alert(
				d.compleet ? __("Dossier onderaanneming compleet; verklaring geldig tot {0}", [frappe.datetime.str_to_user(d.verklaring_tot)]) : d.ontbreekt.join(" · "),
				d.compleet ? "green" : "orange",
			);
		});
	},
});
