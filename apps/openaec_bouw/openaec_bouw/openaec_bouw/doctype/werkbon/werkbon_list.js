frappe.listview_settings["Werkbon"] = {
	add_fields: ["status", "spoed"],
	get_indicator(doc) {
		const kleur = { Open: "orange", Gepland: "blue", Onderweg: "purple", Uitgevoerd: "green", Gefactureerd: "gray", Vervallen: "gray" }[doc.status];
		return [doc.spoed && ["Open", "Gepland"].includes(doc.status) ? __("Spoed") : __(doc.status), doc.spoed && ["Open", "Gepland"].includes(doc.status) ? "red" : kleur, `status,=,${doc.status}`];
	},
};
