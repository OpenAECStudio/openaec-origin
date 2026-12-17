// Op de lijst: een batch maken van alles wat er te innen is.
frappe.listview_settings["Incassobatch"] = {
	get_indicator: (doc) => [__(doc.status), { Concept: "orange", Aangeboden: "blue", Verwerkt: "green", Vervallen: "gray" }[doc.status], `status,=,${doc.status}`],
	onload(listview) {
		listview.page.add_inner_button(__("Batch van openstaande facturen"), () =>
			frappe.prompt(
				[
					{ fieldname: "bedrijf", label: __("Bedrijf"), fieldtype: "Link", options: "Company", reqd: 1, default: frappe.defaults.get_user_default("Company") },
					{ fieldname: "bankrekening", label: __("Innen op"), fieldtype: "Link", options: "Bank Account", reqd: 1, get_query: () => ({ filters: { is_company_account: 1, disabled: 0 } }) },
					{ fieldname: "soort", label: __("Soort machtiging"), fieldtype: "Select", options: ["Particulier (CORE)", "Zakelijk (B2B)"], default: "Particulier (CORE)", reqd: 1 },
					{ fieldname: "incassodatum", label: __("Incassodatum"), fieldtype: "Date", reqd: 1, default: frappe.datetime.add_days(frappe.datetime.get_today(), 3) },
					{ fieldname: "tot", label: __("Facturen die vervallen tot en met"), fieldtype: "Date" },
				],
				(w) => frappe.call({ method: "openaec_bouw.incasso.maak_batch", args: w, freeze: true }).then((r) => frappe.set_route("Form", "Incassobatch", r.message.naam)),
				__("Incassobatch maken"),
				__("Maken"),
			),
		);
	},
};
