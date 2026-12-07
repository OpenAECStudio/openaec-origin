frappe.listview_settings["Borgingsplan"] = {
	add_fields: ["status", "afwijkingen_open", "klaar_voor_gereedmelding"],
	get_indicator(doc) {
		if (doc.klaar_voor_gereedmelding && doc.status !== "Afgesloten") return [__("Klaar voor gereedmelding"), "green", "klaar_voor_gereedmelding,=,1"];
		if (doc.afwijkingen_open) return [__("Open afwijkingen"), "orange", "afwijkingen_open,>,0"];
		return [__(doc.status), { Concept: "gray", Ingediend: "blue", "In uitvoering": "blue", "Gereed gemeld": "green", Afgesloten: "green" }[doc.status], `status,=,${doc.status}`];
	},
};
