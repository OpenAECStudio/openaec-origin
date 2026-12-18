// Cao-periode: een loonafspraak in één keer in alle salarisschalen van de cao zetten (functiehuis.py).
frappe.ui.form.on("Cao Periode", {
	refresh(frm) {
		const open = (frm.doc.loonafspraken || []).filter((r) => !r.toegepast_op && (r.percentage || r.bedrag));
		if (frm.is_new() || !open.length || !frappe.user.has_role(["HR Manager", "System Manager"])) return;
		frm.add_custom_button(__("Loonafspraak toepassen op de schalen"), () => {
			const keuzes = open.map((r) => ({ value: r.name, label: `${frappe.datetime.str_to_user(r.datum)}: ${[r.percentage ? `${r.percentage}%` : "", r.bedrag ? format_currency(r.bedrag) : ""].filter(Boolean).join(" + ")} ${r.omschrijving || ""}` }));
			frappe.prompt(
				[{ fieldname: "regel", fieldtype: "Select", label: __("Loonafspraak"), options: keuzes, default: keuzes[0].value, reqd: 1 }],
				(v) =>
					frappe.call({ method: "openaec_bouw.functiehuis.pas_loonafspraak_toe", args: { periode: frm.doc.name, regel: v.regel }, freeze: true }).then((r) => {
						const u = r.message || {};
						frappe.msgprint(__("{0} schalen met {1} treden bijgewerkt, {2} contracten opnieuw gerekend.", [u.schalen, u.treden, u.contracten]));
						frm.reload_doc();
					}),
				__("Loonafspraak toepassen"),
				__("Toepassen"),
			);
		});
	},
});
