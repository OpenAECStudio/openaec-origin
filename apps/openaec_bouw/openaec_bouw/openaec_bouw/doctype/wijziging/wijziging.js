// Wijziging: indienen, een prijs geven, akkoord geven of afwijzen, en intrekken. Bovenaan op wie zij nog wacht.
frappe.ui.form.on("Wijziging", {
	refresh(frm) {
		if (frm.is_new()) return;
		const roep = (methode, args = {}) => frappe.call({ method: `openaec_bouw.kopers.${methode}`, args: { naam: frm.doc.name, ...args }, freeze: true }).then(() => frm.reload_doc());
		const status = frm.doc.status;
		const open = (frm.doc.goedkeuringen || []).filter((g) => g.status === "Open");
		if (frm.doc.bouwnummer) frm.add_custom_button(__("Naar het bouwnummer"), () => frappe.set_route("kopers", frm.doc.bouwnummer));
		if (status === "Concept") frm.add_custom_button(__("Indienen"), () => (frm.is_dirty() ? frm.save().then(() => roep("dien_in")) : roep("dien_in"))).addClass("btn-primary");
		if (["Concept", "Wacht op prijs", "In goedkeuring"].includes(status) && frm.doc.soort !== "Kopersoptie") {
			frm.add_custom_button(__("Prijs geven"), () => frappe.prompt([{ fieldname: "prijs", label: __("Prijs"), fieldtype: "Currency", reqd: 1, default: frm.doc.prijs }], (v) => roep("zet_prijs", v), __("Prijs geven"), __("Vastleggen")));
		}
		if (status === "In goedkeuring") {
			for (const g of open) {
				if (g.wie && g.wie !== frappe.session.user) continue;
				frm.add_custom_button(__(g.partij), () => roep("keur", { akkoord: 1, partij: g.partij }), __("Akkoord namens"));
				frm.add_custom_button(__(g.partij), () => frappe.prompt([{ fieldname: "opmerking", label: __("Waarom"), fieldtype: "Small Text", reqd: 1 }], (v) => roep("keur", { akkoord: 0, partij: g.partij, ...v }), __("Afwijzen"), __("Afwijzen")), __("Afwijzen namens"));
			}
			frm.dashboard.set_headline_alert(__("Wacht op: {0}", [open.map((g) => __(g.partij)).join(", ")]), "orange");
		}
		if (["Concept", "Wacht op prijs", "In goedkeuring", "Goedgekeurd"].includes(status)) frm.add_custom_button(__("Intrekken"), () => frappe.confirm(__("Deze wijziging vervalt. Weet je het zeker?"), () => roep("trek_in")));
		if (status === "Wacht op prijs") frm.dashboard.set_headline_alert(__("Wacht op een prijs."), "orange");
		if (status === "Goedgekeurd") frm.dashboard.set_headline_alert(__("Definitief sinds {0}.", [frappe.datetime.str_to_user(frm.doc.definitief_op)]), "green");
		if (status !== "Concept") frm.disable_save();
	},
});
