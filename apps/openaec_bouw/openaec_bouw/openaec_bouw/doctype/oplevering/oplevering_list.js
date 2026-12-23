frappe.listview_settings["Oplevering"] = {
	add_fields: ["status", "open_punten"],
	get_indicator(doc) {
		if (doc.status === "Getekend" && doc.open_punten) return [__("Getekend, {0} open", [doc.open_punten]), "orange", "status,=,Getekend"];
		const kleur = { Gepland: "blue", Opgenomen: "orange", Getekend: "green", Vervallen: "gray" }[doc.status];
		return [__(doc.status), kleur, "status,=," + doc.status];
	},
};
