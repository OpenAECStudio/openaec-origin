// Telronde: de voortgang bovenaan; goedkeuren boekt de verschillen, vervallen sluit de ronde zonder te boeken.
frappe.ui.form.on("Telronde", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status !== "Open") return frm.disable_save();
		const stap = (methode, vraag) =>
			frappe.confirm(vraag, () => frappe.call({ method: `openaec_bouw.magazijn.${methode}`, args: { telronde: frm.doc.name }, freeze: true }).then(() => frm.reload_doc()));
		frm.dashboard.set_headline_alert(__("{0} van {1} geteld, {2} met een verschil", [frm.doc.aantal_geteld, frm.doc.te_tellen, frm.doc.verschillen]), frm.doc.aantal_geteld < frm.doc.te_tellen ? "orange" : "green");
		frm.add_custom_button(__("Goedkeuren en boeken"), () => stap("tel_keur_goed", __("De verschillen van wat geteld is, worden in de voorraad geboekt. Wat niet geteld is, blijft zoals het was."))).addClass("btn-primary");
		frm.add_custom_button(__("Laten vervallen"), () => stap("tel_vervalt", __("De telronde sluit zonder dat er iets geboekt wordt.")));
	},
});
