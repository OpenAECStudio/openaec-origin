// Assessment: de scores beginnen met de competenties van de functie van de sollicitant.
frappe.ui.form.on("Assessment", {
	functie(frm) {
		vul_competenties(frm);
	},
	refresh(frm) {
		if (frm.doc.docstatus === 0 && frm.doc.functie) frm.add_custom_button(__("Competenties van de functie"), () => vul_competenties(frm, true));
	},
});

function vul_competenties(frm, ook_als_gevuld) {
	if (!frm.doc.functie || frm.doc.docstatus !== 0) return;
	if ((frm.doc.scores || []).length && !ook_als_gevuld) return;
	frappe.call({ method: "openaec_bouw.openaec_bouw.doctype.assessment.assessment.competenties", args: { functie: frm.doc.functie } }).then((r) => {
		const er = new Set((frm.doc.scores || []).map((s) => s.skill));
		(r.message || []).filter((s) => !er.has(s)).forEach((skill) => frm.add_child("scores", { skill }));
		frm.refresh_field("scores");
		if (!(r.message || []).length) frappe.show_alert({ message: __("Deze functie heeft nog geen competenties."), indicator: "orange" });
	});
}
