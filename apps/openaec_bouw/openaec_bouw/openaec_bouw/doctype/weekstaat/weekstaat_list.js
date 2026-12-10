frappe.listview_settings["Weekstaat"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const kleur = { Concept: "gray", Ingediend: "orange", Goedgekeurd: "green", Afgekeurd: "red" }[doc.status];
		return [__(doc.status), kleur, `status,=,${doc.status}`];
	},
	// Personeelszaken: de weken klaarzetten volgens de instellingen van het bedrijf en de medewerker.
	onload(listview) {
		if (!frappe.user.has_role(["HR Manager", "HR User", "System Manager"])) return;
		listview.page.add_inner_button(__("Weken klaarzetten"), () =>
			frappe.prompt(
				[{ fieldname: "week_van", label: __("Week van"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 }],
				(w) =>
					frappe.call({ method: "openaec_bouw.uren.klaarzetten", args: w, freeze: true }).then((r) => {
						frappe.show_alert({ message: __("{0} weekstaten klaargezet; {1} medewerkers zijn niet ingepland.", [r.message.gemaakt, r.message.niet_ingepland]), indicator: "green" });
						listview.refresh();
					}),
				__("Weken klaarzetten"),
				__("Klaarzetten"),
			),
		);
	},
};
