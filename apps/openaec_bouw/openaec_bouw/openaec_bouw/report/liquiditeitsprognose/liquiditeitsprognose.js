// De komende weken: wat er op de bank staat, binnenkomt en uitgaat. Het rekenwerk doet openaec_bouw.liquiditeit.
frappe.query_reports["Liquiditeitsprognose"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Bedrijf"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			reqd: 1,
		},
		{
			fieldname: "weken",
			label: __("Aantal weken"),
			fieldtype: "Int",
			default: 13,
			reqd: 1,
		},
		{
			fieldname: "met_concepten",
			label: __("Met concepten"),
			fieldtype: "Check",
			default: 0,
		},
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		return column.fieldname === "eind" && data && data.eind < 0 ? `<span style="color:var(--red-600)">${value}</span>` : value;
	},
};
