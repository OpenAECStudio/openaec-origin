// RI&E: het plan van aanpak is een verbeteractie met een regel per maatregel.
frappe.ui.form.on("Risicoinventarisatie", {
	refresh(frm) {
		if (frm.is_new()) return;
		if ((frm.doc.risicos || []).some((r) => r.maatregel && r.score > 20 && !r.resolutie)) {
			frm.add_custom_button(__("Plan van aanpak"), () =>
				frappe.call({ method: "openaec_bouw.kam.plan_van_aanpak", args: { rie: frm.doc.name }, freeze: true }).then((r) => frappe.set_route("Form", "Quality Action", r.message)),
			);
		}
	},
});
frappe.ui.form.on("Risicoinventarisatie Risico", {
	waarschijnlijkheid: reken,
	blootstelling: reken,
	effect: reken,
});
function reken(frm, cdt, cdn) {
	const r = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "score", flt(r.waarschijnlijkheid) * flt(r.blootstelling) * flt(r.effect));
}
