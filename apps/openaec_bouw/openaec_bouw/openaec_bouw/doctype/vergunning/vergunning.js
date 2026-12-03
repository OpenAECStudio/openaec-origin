// Vergunning: voorwaarden als taken in het project, en de termijn die het eerst verloopt bovenaan.
frappe.ui.form.on("Vergunning", {
	refresh(frm) {
		if (!frm.is_new() && frm.doc.project && (frm.doc.voorwaarden || []).some((r) => !r.taak)) {
			frm.add_custom_button(__("Taken maken"), () =>
				frappe
					.call({ method: "openaec_bouw.vergunningen.maak_taken", args: { naam: frm.doc.name }, freeze: true })
					.then((r) => {
						frappe.show_alert({ message: __("{0} taken gemaakt", [r.message.gemaakt]), indicator: "green" });
						frm.reload_doc();
					})
			);
		}
		const datum = frm.doc.uiterste_beslisdatum;
		if (datum && !["Verleend", "Verleend onder voorwaarden", "Geweigerd", "Ingetrokken", "Bezwaar of beroep"].includes(frm.doc.status)) {
			const over = frappe.datetime.get_day_diff(datum, frappe.datetime.get_today());
			frm.dashboard.set_headline_alert(
				over < 0
					? __("Beslistermijn verstreken op {0}", [frappe.datetime.str_to_user(datum)])
					: __("Uiterste beslisdatum {0} (nog {1} dagen)", [frappe.datetime.str_to_user(datum), over]),
				over < 0 ? "red" : over <= 14 ? "orange" : "blue"
			);
		}
	},
	soort(frm) {
		// De procedure en het gezag van de soort gelden ook bij het wisselen van soort.
		if (!frm.doc.soort) return;
		frappe.db.get_value("Vergunningsoort", frm.doc.soort, ["procedure", "bevoegd_gezag", "wkb"]).then(({ message: s }) => {
			frm.set_value("procedure", s.procedure);
			if (s.bevoegd_gezag) frm.set_value("bevoegd_gezag_soort", s.bevoegd_gezag);
			frm.set_value("wkb", s.wkb);
		});
	},
});
