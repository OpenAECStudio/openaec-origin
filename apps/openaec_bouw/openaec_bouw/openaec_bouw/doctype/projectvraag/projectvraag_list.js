frappe.listview_settings["Projectvraag"] = {
	add_fields: ["status", "antwoord_voor"],
	get_indicator(doc) {
		const kleur = { Concept: "gray", Gesteld: "blue", Beantwoord: "green", Gesloten: "gray", Vervallen: "gray" }[doc.status];
		if (doc.status === "Gesteld" && doc.antwoord_voor && doc.antwoord_voor < frappe.datetime.get_today()) {
			return [__("Te laat"), "red", "status,=,Gesteld"];
		}
		return [__(doc.status), kleur, "status,=," + doc.status];
	},
};
