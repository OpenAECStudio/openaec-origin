// TRA en LMRA: het risicogetal rekent mee terwijl je invult.
frappe.ui.form.on("Risicoinventarisatie Risico", {
	waarschijnlijkheid: reken,
	blootstelling: reken,
	effect: reken,
});
function reken(frm, cdt, cdn) {
	const r = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "score", flt(r.waarschijnlijkheid) * flt(r.blootstelling) * flt(r.effect));
}
