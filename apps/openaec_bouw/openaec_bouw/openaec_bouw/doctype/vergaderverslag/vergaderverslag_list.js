frappe.listview_settings["Vergaderverslag"] = {
	add_fields: ["status", "soort", "volgnummer"],
	get_indicator(doc) {
		return doc.status === "Vastgesteld" ? [__("Vastgesteld"), "green", "status,=,Vastgesteld"] : [__("Concept"), "orange", "status,=,Concept"];
	},
};
