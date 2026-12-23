frappe.listview_settings["Bankgarantie"] = {
	add_fields: ["status", "einddatum"],
	get_indicator(doc) {
		const kleur = { Aangevraagd: "gray", Lopend: "blue", Vrijgegeven: "green", Ingeroepen: "red", Verlopen: "orange" }[doc.status];
		if (doc.status === "Lopend" && doc.einddatum && doc.einddatum <= frappe.datetime.add_days(frappe.datetime.get_today(), 30)) {
			return [__("Verloopt binnenkort"), "orange", "status,=,Lopend"];
		}
		return [__(doc.status), kleur, "status,=," + doc.status];
	},
};
