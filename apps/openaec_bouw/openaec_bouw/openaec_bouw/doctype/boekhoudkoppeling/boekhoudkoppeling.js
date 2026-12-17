// Boekhoudkoppeling: de boekingen sinds de vorige keer als bestanden voor het boekhoudpakket.
frappe.ui.form.on("Boekhoudkoppeling", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.dashboard.set_headline_alert(__("De rechtstreekse stekker naar {0} is er nog niet: daarvoor is een ontwikkelaarsaccount bij het pakket nodig. De export als bestanden werkt.", [frm.doc.pakket]), "blue");
		frm.add_custom_button(__("Exporteren"), () =>
			frappe.prompt(
				[{ fieldname: "tot", label: __("Tot en met"), fieldtype: "Date", reqd: 1, default: frappe.datetime.add_days(frappe.datetime.get_today(), -1) }],
				(w) =>
					frappe.call({ method: "openaec_bouw.boekhoudpakket.exporteer", args: { naam: frm.doc.name, ...w }, freeze: true }).then((r) => {
						frappe.show_alert({ message: __("{0} boekingsregels en {1} relaties.", [r.message.boekingen, r.message.relaties]), indicator: "green" });
						window.open(r.message.bestand);
						frm.reload_doc();
					}),
				__("Exporteren voor het boekhoudpakket"),
				__("Exporteren"),
			),
		).addClass("btn-primary");
	},
});
