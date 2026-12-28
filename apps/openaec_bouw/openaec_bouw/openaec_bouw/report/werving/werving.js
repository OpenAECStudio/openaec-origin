// Werving: per vacature de sollicitanten, de beste match bovenaan. Een klik op de sollicitant opent hem.
frappe.query_reports["Werving"] = {
	filters: [
		{ fieldname: "company", label: __("Bedrijf"), fieldtype: "Link", options: "Company" },
		{
			fieldname: "vacature",
			label: __("Vacature"),
			fieldtype: "Link",
			options: "Job Opening",
			get_query: () => {
				const bedrijf = frappe.query_report.get_filter_value("company");
				return bedrijf ? { filters: { company: bedrijf } } : {};
			},
		},
		{ fieldname: "functie", label: __("Functie"), fieldtype: "Link", options: "Designation" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: ["", "Open", "Replied", "Shortlisted", "Rejected", "Hold", "Accepted"].map((s) => ({ value: s, label: __(s) })) },
	],
	formatter(value, row, column, data, default_formatter) {
		const tekst = default_formatter(value, row, column, data);
		if (!data) return tekst;
		if (column.fieldname === "match" && data.match !== null && data.match !== undefined) {
			const kleur = data.match >= 70 ? "green" : data.match >= 50 ? "orange" : "red";
			return `<span class="indicator-pill ${kleur}">${tekst}</span>`;
		}
		if (column.fieldname === "open_acties" && data.open_acties) return `<b>${tekst}</b>`;
		return tekst;
	},
};
