// Certificaten: de kleur zegt of iemand het nog mag.
frappe.listview_settings["Certificaat"] = {
	get_indicator(doc) {
		const kleur = { Geldig: "green", "Verloopt binnenkort": "orange", Verlopen: "red" }[doc.status] || "gray";
		return [__(doc.status), kleur, "status,=," + doc.status];
	},
};
