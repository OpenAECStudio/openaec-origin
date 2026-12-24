// Verlofbewaking: een klik op het aantal opent de lijst met de medewerkers, aanvragen of boekingen van dat signaal.
// Opbouw inhalen (personeelszaken en beheer) boekt de opbouw die in de afgelopen maanden ontbreekt.
frappe.query_reports["Verlofbewaking"] = {
	filters: [
		{ fieldname: "company", label: __("Bedrijf"), fieldtype: "Link", options: "Company" },
		{ fieldname: "alleen_aandacht", label: __("Alleen wat aandacht vraagt"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		const tekst = default_formatter(value, row, column, data);
		if (!data) return tekst;
		if (column.fieldname === "ernst") {
			const kleur = { fout: "red", "let op": "orange", "in orde": "green" }[data.ernst_code] || "gray";
			return `<span class="indicator-pill ${kleur}">${tekst}</span>`;
		}
		if (column.fieldname === "aantal" && data.aantal) return `<a href="#" data-soort="${frappe.utils.escape_html(data.soort_record)}" data-namen="${frappe.utils.escape_html(data.namen || "[]")}">${tekst}</a>`;
		return tekst;
	},
	onload(report) {
		report.page.wrapper.off("click.verlofbewaking").on("click.verlofbewaking", "a[data-namen]", (ev) => {
			ev.preventDefault();
			const link = $(ev.currentTarget);
			frappe.set_route("List", link.attr("data-soort"), { name: ["in", JSON.parse(link.attr("data-namen"))] });
		});
		if (!frappe.user.has_role("HR Manager") && !frappe.user.has_role("System Manager")) return;
		report.page.add_inner_button(__("Opbouw inhalen"), () =>
			frappe.confirm(__("De opbouw boeken van afgelopen maanden waarin een medewerker met een contract geen opbouw kreeg? Het gaat om hooguit twaalf maanden terug en nooit om maanden vóór de eerste opbouw; wat al geboekt is, blijft zoals het is."), () =>
				frappe.call({ method: "openaec_bouw.verlofbewaking.opbouw_inhalen", freeze: true }).then((r) => {
					const uit = r.message || { boekingen: 0, maanden: {} };
					frappe.msgprint(uit.boekingen ? __("{0} boekingen gemaakt, in: {1}.", [uit.boekingen, Object.keys(uit.maanden).join(", ")]) : __("Er ontbrak geen opbouw."));
					report.refresh();
				}),
			),
		);
	},
};
