frappe.listview_settings["Vergunning"] = {
	add_fields: ["status", "uiterste_beslisdatum"],
	get_indicator(doc) {
		const kleur = {
			"In voorbereiding": "gray",
			Ingediend: "blue",
			"In behandeling": "blue",
			"Aanvulling gevraagd": "orange",
			Verleend: "green",
			"Verleend onder voorwaarden": "green",
			Geweigerd: "red",
			Ingetrokken: "gray",
			"Bezwaar of beroep": "purple",
		}[doc.status];
		const open = ["Ingediend", "In behandeling", "Aanvulling gevraagd"].includes(doc.status);
		if (open && doc.uiterste_beslisdatum && doc.uiterste_beslisdatum < frappe.datetime.get_today()) {
			return [__("Termijn verstreken"), "red", "status,in," + ["Ingediend", "In behandeling", "Aanvulling gevraagd"].join(",")];
		}
		return [__(doc.status), kleur, "status,=," + doc.status];
	},
};
