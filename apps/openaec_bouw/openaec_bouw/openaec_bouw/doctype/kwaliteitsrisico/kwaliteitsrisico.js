// Kwaliteitsrisico: de score rekent mee, en de maatregel kan een verbeteractie worden.
frappe.ui.form.on("Kwaliteitsrisico", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.maatregel) return;
		frm.add_custom_button(frm.doc.verbeteractie ? __("Verbeteractie openen") : __("Verbeteractie maken"), () =>
			frappe.call({ method: "openaec_bouw.iso9001.verbeteractie_voor_risico", args: { risico: frm.doc.name }, freeze: true }).then((r) =>
				frappe.set_route("Form", "Quality Action", r.message),
			),
		);
	},
	kans: reken,
	impact: reken,
});
function reken(frm) {
	frm.set_value("score", cint(frm.doc.kans) * cint(frm.doc.impact));
}
