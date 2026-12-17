// Bouwnummer: naar het scherm van de kopersbegeleider, met de optielijst en het model.
frappe.ui.form.on("Bouwnummer", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Opties en wensen"), () => frappe.set_route("kopers", frm.doc.name)).addClass("btn-primary");
		frm.add_custom_button(__("Wijzigingen"), () => frappe.set_route("List", "Wijziging", { bouwnummer: frm.doc.name }));
		if (frm.doc.koper && !frm.doc.contract)
			frm.add_custom_button(__("Contract maken"), () =>
				frappe.call({ method: "openaec_bouw.woning.maak_contract", args: { bouwnummer: frm.doc.name }, freeze: true }).then((r) => frappe.set_route("Form", "Contract", r.message)),
			);
		if (frm.doc.koper)
			frappe.db.count("Wijziging", { filters: { bouwnummer: frm.doc.name, status: "Goedgekeurd", prijs: ["!=", 0], factuur: ["is", "not set"] } }).then((aantal) => {
				if (!aantal) return;
				frm.add_custom_button(__("Meerwerk factureren"), () =>
					frappe.confirm(__("{0} goedgekeurde wijzigingen op een conceptfactuur aan de koper zetten?", [aantal]), () =>
						frappe.call({ method: "openaec_bouw.kopers.factureer_meerwerk", args: { bouwnummer: frm.doc.name }, freeze: true }).then((r) => frappe.set_route("Form", "Sales Invoice", r.message)),
					),
				);
			});
		frm.add_custom_button(__("Wat de koper ziet"), () => window.open(`/portaal/w/${encodeURIComponent(frm.doc.name)}`, "_blank"));
		frm.add_custom_button(__("Model naar de Git-server"), () =>
			frappe.call({ method: "openaec_bouw.woning.werk_model_bij", args: { bouwnummer: frm.doc.name }, freeze: true }).then((r) => {
				const uit = r.message || {};
				frappe.show_alert(uit.versie ? __("Het model staat op de Git-server.") : __("Niet geschreven: {0}", [__(uit.overgeslagen || uit.fout || "")]));
				frm.reload_doc();
			}),
		);
		if (frm.doc.open_wijzigingen) frm.dashboard.set_headline_alert(__("{0} wijzigingen zijn nog niet definitief.", [frm.doc.open_wijzigingen]), "orange");
	},
});
