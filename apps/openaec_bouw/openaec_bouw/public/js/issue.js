// Issue bij een woning (nazorg): doorzetten naar een onderaannemer en de oplossing vastleggen.
frappe.ui.form.on("Issue", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.xyz_bouwnummer || ["Resolved", "Closed"].includes(frm.doc.status)) return;
		const roep = (functie, args) => frappe.call({ method: `openaec_bouw.nazorg.${functie}`, args: { melding: frm.doc.name, ...args }, freeze: true }).then(() => frm.reload_doc());
		frm.add_custom_button(
			__("Doorzetten naar onderaannemer"),
			() =>
				frappe.prompt(
					[
						{ fieldname: "onderaannemer", fieldtype: "Link", options: "Supplier", label: __("Onderaannemer"), reqd: 1, default: frm.doc.xyz_onderaannemer },
						{ fieldname: "herstel_voor", fieldtype: "Date", label: __("Herstel vóór"), default: frm.doc.xyz_herstel_voor },
						{ fieldname: "stuur", fieldtype: "Check", label: __("De onderaannemer een e-mail sturen") },
					],
					(v) => roep("zet_door", v),
					__("Doorzetten naar onderaannemer"),
				),
			__("Nazorg"),
		);
		frm.add_custom_button(
			__("Opgelost"),
			() => frappe.prompt({ fieldname: "oplossing", fieldtype: "Small Text", label: __("Wat is er gedaan?"), reqd: 1 }, (v) => roep("los_op", v), __("Opgelost")),
			__("Nazorg"),
		);
		if (frm.doc.xyz_herstel_voor && frm.doc.xyz_herstel_voor < frappe.datetime.get_today())
			frm.dashboard.set_headline_alert(__("Te laat: het herstel was afgesproken vóór {0}", [frappe.datetime.str_to_user(frm.doc.xyz_herstel_voor)]), "red");
	},
});
