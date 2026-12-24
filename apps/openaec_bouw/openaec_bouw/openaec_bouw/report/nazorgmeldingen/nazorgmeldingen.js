// Nazorgmeldingen: de meldingen bij de woningen die je mag zien. Een klik op de melding toont haar, met doorzetten
// naar een onderaannemer en oplossen; dat gaat langs openaec_bouw.nazorg en vraagt geen rechten op de Issues.
frappe.query_reports["Nazorgmeldingen"] = {
	filters: [
		{ fieldname: "project", label: __("Project"), fieldtype: "Link", options: "Project" },
		{ fieldname: "bouwnummer", label: __("Bouwnummer"), fieldtype: "Link", options: "Bouwnummer" },
		{ fieldname: "stand", label: __("Stand"), fieldtype: "Select", options: ["Open", "Nieuw", "Doorgezet", "Opgelost", "Alle"].map((s) => ({ value: s, label: __(s) })), default: "Open" },
		{ fieldname: "mijn", label: __("Alleen mijn woningen"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		const tekst = default_formatter(value, row, column, data);
		if (column.fieldname === "subject" && data && data.name) return `<a href="#" data-melding="${frappe.utils.escape_html(data.name)}">${tekst}</a>`;
		if (column.fieldname === "stand" && data && data.te_laat) return `<span class="text-danger">${tekst}</span>`;
		return tekst;
	},
	onload(report) {
		report.page.wrapper.off("click.nazorg").on("click.nazorg", "a[data-melding]", (ev) => {
			ev.preventDefault();
			toon_melding($(ev.currentTarget).attr("data-melding"), () => report.refresh());
		});
	},
};

function toon_melding(naam, daarna) {
	frappe.call({ method: "openaec_bouw.nazorg.melding", args: { melding: naam } }).then((r) => {
		const m = r.message;
		if (!m) return;
		const e = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
		const dag = (d) => (d ? frappe.datetime.str_to_user(d) : "");
		const regel = (kop, waarde) => (waarde ? `<tr><td class="text-muted" style="width:38%">${e(kop)}</td><td>${e(waarde)}</td></tr>` : "");
		const venster = new frappe.ui.Dialog({ title: m.subject, fields: [{ fieldtype: "HTML", fieldname: "inhoud" }] });
		venster.fields_dict.inhoud.$wrapper.html(
			`<div style="white-space:pre-wrap;margin-bottom:10px">${e(m.omschrijving)}</div><table class="table table-bordered table-sm">` +
				regel(__("Bouwnummer"), m.nummer + (m.adres ? " · " + m.adres : "")) +
				regel(__("Plek in de woning"), m.ruimte) +
				regel(__("Stand"), __(m.stand) + (m.te_laat ? " · " + __("te laat") : "")) +
				regel(__("Gemeld op"), dag(m.gemeld_op)) +
				regel(__("Valt onder"), __(m.termijn || "")) +
				regel(__("Naam van de melder"), m.melder) +
				regel(__("Telefoon van de melder"), m.telefoon) +
				regel(__("Doorgezet naar"), m.onderaannemer_naam) +
				regel(__("Herstel vóór"), dag(m.herstel_voor)) +
				regel(__("Oplossing"), m.oplossing) +
				`</table>`,
		);
		const roep = (functie, args) =>
			frappe.call({ method: `openaec_bouw.nazorg.${functie}`, args: { melding: naam, ...args }, freeze: true }).then(() => {
				venster.hide();
				daarna();
			});
		if (m.stand !== "Opgelost") {
			venster.set_primary_action(__("Doorzetten naar onderaannemer"), () =>
				frappe.prompt(
					[
						{ fieldname: "onderaannemer", fieldtype: "Link", options: "Supplier", label: __("Onderaannemer"), reqd: 1, default: m.onderaannemer },
						{ fieldname: "herstel_voor", fieldtype: "Date", label: __("Herstel vóór"), default: m.herstel_voor },
						{ fieldname: "stuur", fieldtype: "Check", label: __("De onderaannemer een e-mail sturen") },
					],
					(v) => roep("zet_door", v),
					__("Doorzetten naar onderaannemer"),
				),
			);
			venster.set_secondary_action_label(__("Opgelost"));
			venster.set_secondary_action(() => frappe.prompt({ fieldname: "oplossing", fieldtype: "Small Text", label: __("Wat is er gedaan?"), reqd: 1 }, (v) => roep("los_op", v), __("Opgelost")));
		}
		if (m.mag_issue) venster.add_custom_action(__("Openen als Issue"), () => frappe.set_route("Form", "Issue", naam));
		venster.show();
	});
}
