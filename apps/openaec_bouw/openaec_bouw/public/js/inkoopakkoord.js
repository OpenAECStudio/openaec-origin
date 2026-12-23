// Inkooporder en inkoopfactuur: akkoord vragen, geven of weigeren. De grenzen staan in de Bedrijfsinstellingen; het
// werk doet openaec_bouw.inkoopgoedkeuring. De knoppen staan ook op de telefoon bovenaan het formulier.
for (const soort of ["Purchase Order", "Purchase Invoice"]) {
	frappe.ui.form.on(soort, {
		refresh(frm) {
			const status = frm.doc.xyz_akkoord_status;
			if (frm.is_new() || frm.doc.docstatus !== 0 || !status || status === "Niet nodig") return;
			const roep = (functie, args) =>
				frappe.call({ method: `openaec_bouw.inkoopgoedkeuring.${functie}`, args: { doctype: frm.doctype, naam: frm.doc.name, ...args }, freeze: true }).then(() => frm.reload_doc());
			frappe.call({ method: "openaec_bouw.inkoopgoedkeuring.stand", args: { doctype: frm.doctype, naam: frm.doc.name } }).then((r) => {
				const s = r.message || {};
				if (!s.nodig) return;
				const wie = s.van_naam || __("niemand: stel een budgethouder in");
				const tekst = {
					"Akkoord nodig": __("Dit document heeft akkoord nodig van {0} voordat het ingediend kan worden.", [wie]),
					"Wacht op akkoord": __("Wacht op het akkoord van {0}.", [wie]),
					Goedgekeurd: __("Goedgekeurd; het document kan ingediend worden."),
					Afgekeurd: __("Afgekeurd: {0}", [s.opmerking || ""]),
				}[s.status];
				frm.set_intro(tekst, { "Akkoord nodig": "orange", "Wacht op akkoord": "blue", Goedgekeurd: "green", Afgekeurd: "red" }[s.status]);
				if (s.status === "Akkoord nodig" || s.status === "Afgekeurd") frm.add_custom_button(__("Akkoord vragen"), () => roep("vraag"), __("Goedkeuring"));
				if (!s.mag_keuren || s.status === "Goedgekeurd") return;
				frm.add_custom_button(__("Goedkeuren"), () => roep("keur", { akkoord: 1 }), __("Goedkeuring"));
				frm.add_custom_button(
					__("Afkeuren"),
					() => frappe.prompt({ fieldname: "opmerking", fieldtype: "Small Text", label: __("Waarom"), reqd: 1 }, (v) => roep("keur", { akkoord: 0, opmerking: v.opmerking }), __("Afkeuren")),
					__("Goedkeuring"),
				);
			});
		},
	});
}
