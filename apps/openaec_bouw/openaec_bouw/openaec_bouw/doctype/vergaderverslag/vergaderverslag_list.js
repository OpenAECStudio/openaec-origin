frappe.listview_settings["Vergaderverslag"] = {
	add_fields: ["status", "soort", "volgnummer"],
	onload(listview) {
		listview.page.add_inner_button(__("Verslag inspreken"), () => openaec_bouw.gespreksverslag.open());
	},
	get_indicator(doc) {
		return doc.status === "Vastgesteld" ? [__("Vastgesteld"), "green", "status,=,Vastgesteld"] : [__("Concept"), "orange", "status,=,Concept"];
	},
};
