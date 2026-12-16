// Werkbon: plannen op kantoor, uitvoeren op de telefoon (/werkbon), en factureren als hij is uitgevoerd.
frappe.ui.form.on("Werkbon", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Op de telefoon"), () => window.open(`/werkbon/${encodeURIComponent(frm.doc.name)}`, "_blank"));
		if (frm.doc.status === "Uitgevoerd" && frm.doc.totaal > 0) {
			frm.add_custom_button(__("Factureren"), () =>
				frappe.call({ method: "openaec_bouw.service.factuur", args: { naam: frm.doc.name }, freeze: true }).then((r) => frappe.set_route("Form", "Sales Invoice", r.message)),
			).addClass("btn-primary");
		}
		if (frm.doc.spoed && ["Open", "Gepland", "Onderweg"].includes(frm.doc.status)) {
			const tot = frm.doc.uiterlijk ? " " + __("Uiterlijk ter plaatse: {0}", [frappe.datetime.str_to_user(frm.doc.uiterlijk)]) : "";
			frm.dashboard.set_headline_alert(__("Spoed.") + tot, "red");
		} else if (frm.doc.onder_contract) {
			frm.dashboard.set_headline_alert(__("Valt onder het contract: arbeid en voorrijkosten zijn inbegrepen."), "blue");
		}
	},
});
