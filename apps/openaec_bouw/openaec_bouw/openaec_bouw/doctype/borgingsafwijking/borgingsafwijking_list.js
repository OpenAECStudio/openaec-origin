frappe.listview_settings["Borgingsafwijking"] = {
	add_fields: ["status", "ernst"],
	get_indicator(doc) {
		const kleur = { Open: "red", "In herstel": "orange", Heropend: "red", Hersteld: "blue", Gesloten: "green" }[doc.status] || "gray";
		return [__(doc.status), kleur, `status,=,${doc.status}`];
	},
};
