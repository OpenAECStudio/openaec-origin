// Een KAM-doelstelling (Quality Goal met een bedrijf): nu beoordelen, met de gemeten waarden.
frappe.ui.form.on("Quality Goal", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.xyz_bedrijf) return;
		frm.add_custom_button(__("Nu beoordelen"), () =>
			frappe.call({ method: "openaec_bouw.kam.beoordeel", args: { doel: frm.doc.name }, freeze: true }).then((r) => frappe.set_route("Form", "Quality Review", r.message)),
		);
		frm.add_custom_button(__("KAM-overzicht"), () => frappe.set_route("kam"));
	},
});
