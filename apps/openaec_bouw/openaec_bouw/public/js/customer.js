// Service en onderhoud: bij de klant zijn installaties, contracten en open werkbonnen, en een storing melden.
frappe.ui.form.on("Customer", {
	refresh(frm) {
		if (frm.is_new() || !frappe.model.can_read("Werkbon")) return;
		const groep = __("Service");
		frm.add_custom_button(
			__("Storing melden"),
			() =>
				frappe.prompt(
					[
						{ fieldname: "melding", label: __("Wat is er aan de hand"), fieldtype: "Small Text", reqd: 1 },
						{ fieldname: "element", label: __("Installatie"), fieldtype: "Link", options: "Gebouwelement", get_query: () => ({ filters: { klant: frm.doc.name } }) },
						{ fieldname: "locatie", label: __("Adres of gebouw"), fieldtype: "Link", options: "Location", get_query: () => ({ filters: { xyz_klant: frm.doc.name } }) },
						{ fieldname: "spoed", label: __("Spoed"), fieldtype: "Check", default: 1 },
					],
					(w) => frappe.call({ method: "openaec_bouw.service.meld_storing", args: { klant: frm.doc.name, ...w }, freeze: true }).then((r) => frappe.set_route("Form", "Werkbon", r.message.werkbon)),
					__("Storing melden"),
					__("Melden"),
				),
			groep,
		);
		frm.add_custom_button(__("Werkbonnen"), () => frappe.set_route("List", "Werkbon", { klant: frm.doc.name }), groep);
		frm.add_custom_button(__("Onderhoudscontracten"), () => frappe.set_route("List", "Onderhoudscontract", { klant: frm.doc.name }), groep);
		frm.add_custom_button(__("Installaties"), () => frappe.set_route("List", "Gebouwelement", { klant: frm.doc.name }), groep);
		frappe.call({ method: "openaec_bouw.service.bij_klant", args: { klant: frm.doc.name } }).then((r) => {
			const d = r.message || {};
			const delen = [];
			if ((d.installaties || []).length) delen.push(__("{0} installaties", [d.installaties.length]));
			if ((d.contracten || []).length) delen.push(__("{0} onderhoudscontracten", [d.contracten.length]));
			if ((d.werkbonnen || []).length) delen.push(__("{0} open werkbonnen", [d.werkbonnen.length]));
			const niet_goed = (d.installaties || []).filter((i) => ["Verlopen", "Afgekeurd"].includes(i.keuring_status)).length;
			if (niet_goed) delen.push(__("{0} met een keuring die niet in orde is", [niet_goed]));
			if (delen.length) frm.dashboard.set_headline_alert(delen.join(" · "), niet_goed || (d.werkbonnen || []).some((w) => w.spoed) ? "orange" : "blue");
		});
	},
});
