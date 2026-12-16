// Onderhoudscontract: de werkbonnen van het terugkerende onderhoud klaarzetten, en zien wat er loopt.
frappe.ui.form.on("Onderhoudscontract", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Werkbonnen"), () => frappe.set_route("List", "Werkbon", { contract: frm.doc.name }));
		if (frm.doc.status !== "Lopend") return;
		frm.add_custom_button(__("Onderhoud klaarzetten"), () =>
			frappe.call({ method: "openaec_bouw.service.plan_nu", freeze: true }).then((r) => {
				frappe.show_alert({ message: __("{0} werkbonnen klaargezet.", [r.message]), indicator: "green" });
				frm.reload_doc();
			}),
		);
		const binnenkort = (frm.doc.regels || []).filter((r) => r.volgende && r.volgende <= frappe.datetime.add_days(frappe.datetime.get_today(), 30)).length;
		if (binnenkort) frm.dashboard.set_headline_alert(__("{0} regels zijn binnen dertig dagen aan de beurt.", [binnenkort]), "orange");
	},
});
