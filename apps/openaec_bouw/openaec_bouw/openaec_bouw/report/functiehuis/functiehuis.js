// Het functiehuis: per functie, of per medewerker met de periodieken die nog in de schaal zitten.
frappe.query_reports["Functiehuis"] = {
	filters: [
		{ fieldname: "weergave", label: __("Weergave"), fieldtype: "Select", options: ["Functies", "Medewerkers"], default: "Functies" },
		{ fieldname: "company", label: __("Bedrijf"), fieldtype: "Link", options: "Company" },
	],
};
