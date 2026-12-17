// Peppolbericht: versturen via het toegangspunt, of een ontvangen factuur opnieuw inlezen.
frappe.ui.form.on("Peppolbericht", {
	refresh(frm) {
		frm.disable_save();
		const roep = (functie) => frappe.call({ method: `openaec_bouw.peppol.${functie}`, args: { bericht: frm.doc.name }, freeze: true }).then(() => frm.reload_doc());
		if (frm.doc.richting === "Uitgaand" && ["Klaar", "Mislukt"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Versturen"), () => roep("verstuur")).addClass("btn-primary");
			frappe.call({ method: "openaec_bouw.peppol.stand_van", args: { bedrijf: frm.doc.bedrijf } }).then((r) => {
				if (!r.message.klaar) frm.dashboard.set_headline_alert(__("Versturen via Peppol kan nog niet. Er ontbreekt: {0}.", [r.message.ontbreekt.join("; ")]) + " " + __("De UBL hieronder is wel te downloaden en te mailen."), "orange");
			});
		}
		if (frm.doc.richting === "Inkomend" && frm.doc.status === "Ontvangen") frm.add_custom_button(__("Opnieuw inlezen"), () => roep("lees_opnieuw")).addClass("btn-primary");
	},
});
