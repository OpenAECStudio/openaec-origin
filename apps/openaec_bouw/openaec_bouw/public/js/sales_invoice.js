// Op een geboekte verkoopfactuur: de factuur als UBL (NLCIUS) downloaden, klaarzetten voor Peppol, en binnen een
// groep de tegenfactuur bij het andere bedrijf klaarzetten.
frappe.ui.form.on("Sales Invoice", {
	refresh(frm) {
		if (frm.doc.docstatus !== 1) return;
		frm.add_custom_button(
			__("UBL downloaden"),
			() => window.open(`/api/method/openaec_bouw.ubl.download?${new URLSearchParams({ factuur: frm.doc.name })}`),
			__("Nederland"),
		);
		frm.add_custom_button(__("Klaarzetten voor Peppol"),
			() => frappe.call({ method: "openaec_bouw.peppol.zet_klaar", args: { factuur: frm.doc.name }, freeze: true }).then((r) => frappe.set_route("Form", "Peppolbericht", r.message)),
			__("Nederland"),
		);
		if (frm.doc.is_internal_customer || frm.doc.represents_company) {
			frm.add_custom_button(__("Tegenfactuur klaarzetten"), () =>
				frappe.call({ method: "openaec_bouw.concern.tegenfactuur", args: { verkoopfactuur: frm.doc.name }, freeze: true }).then((r) => frappe.set_route("Form", "Purchase Invoice", r.message)),
			);
		}
	},
});
