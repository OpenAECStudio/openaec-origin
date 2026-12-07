frappe.listview_settings["Borgingsmoment"] = {
	add_fields: ["status", "gepland", "stoppunt"],
	get_indicator(doc) {
		const kleur = { Gepland: "blue", Uitgevoerd: "green", Akkoord: "green", Afgekeurd: "red", Vervallen: "gray" }[doc.status] || "gray";
		if (doc.status === "Gepland" && doc.gepland && doc.gepland < frappe.datetime.get_today()) return [__("Te laat"), "orange", "status,=,Gepland"];
		return [__(doc.status), kleur, `status,=,${doc.status}`];
	},
};
