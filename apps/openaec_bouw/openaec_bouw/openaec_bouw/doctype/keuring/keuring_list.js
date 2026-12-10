// Keuringen: de kleur zegt of de installatie nog gekeurd is.
frappe.listview_settings["Keuring"] = {
	get_indicator(doc) {
		const kleur = { Geldig: "green", "Verloopt binnenkort": "orange", Verlopen: "red", Afgekeurd: "red", Vervangen: "gray" }[doc.status] || "gray";
		return [__(doc.status), kleur, "status,=," + doc.status];
	},
};
