// Op het project: het klantenportaal (zien wat de klant ziet, een verborgen link, klanten toegang geven) en, als de
// module Voorraad en magazijn aan staat, het magazijn op de bouwplaats.
frappe.ui.form.on("Project", {
	refresh(frm) {
		if (frm.is_new()) return;
		bouw_magazijn(frm);
		// Projectbewaking: een nieuwe stand maken, met het budget van de vorige.
		frm.add_custom_button(__("Nieuwe stand projectbewaking"), () =>
			frappe.call({ method: "openaec_bouw.projectbewaking.nieuw", args: { project: frm.doc.name }, freeze: true }).then((r) => frappe.set_route("Form", "Projectbewaking", r.message)),
		);
		// Uren doorbelasten: de goedgekeurde, factureerbare uren van het project op een conceptfactuur.
		frappe.call({ method: "openaec_bouw.uren.door_te_belasten", args: { project: frm.doc.name } }).then((r) => {
			const open = (r.message || [])[0];
			if (!open || !open.uren) return;
			frm.add_custom_button(__("Uren doorbelasten ({0} uur)", [format_number(open.uren, null, 2)]), () =>
				frappe.call({ method: "openaec_bouw.uren.factuur", args: { project: frm.doc.name }, freeze: true }).then((f) => frappe.set_route("Form", "Sales Invoice", f.message)),
			);
		});
		const groep = __("Klantenportaal");
		frm.add_custom_button(__("Zien als de klant"), () => window.open(`/portaal/p/${encodeURIComponent(frm.doc.name)}`), groep);
		frm.add_custom_button(
			__("Verborgen link maken"),
			() => {
				frappe.prompt(
					[
						{ fieldname: "omschrijving", label: __("Voor wie"), fieldtype: "Data" },
						{ fieldname: "dagen", label: __("Geldig (dagen)"), fieldtype: "Int", default: 90 },
					],
					(waarden) =>
						frappe
							.call({ method: "openaec_bouw.portaal.link_maken", args: { project: frm.doc.name, ...waarden } })
							.then((r) => {
								const d = new frappe.ui.Dialog({
									title: __("Verborgen link"),
									fields: [
										{
											fieldtype: "HTML",
											options: `<p>${__("Wie deze link heeft, kan het project bekijken (niet reageren) tot {0}. De link is alleen nu te zien; intrekken kan bij Portaallink.", [frappe.datetime.str_to_user(r.message.geldig_tot)])}</p>`,
										},
										{ fieldname: "url", fieldtype: "Data", read_only: 1, default: r.message.url },
									],
									primary_action_label: __("Kopiëren"),
									primary_action: () => frappe.utils.copy_to_clipboard(r.message.url),
								});
								d.show();
							}),
					__("Verborgen link maken"),
					__("Maken"),
				);
			},
			groep,
		);
		frm.add_custom_button(
			__("Klant toegang geven"),
			() => frappe.new_doc("Portaaltoegang", { project: frm.doc.name }),
			groep,
		);
		frm.add_custom_button(
			__("Foto toevoegen"),
			() => frappe.new_doc("Bouwfoto", { project: frm.doc.name, gedeeld: 1 }),
			groep,
		);
	},
});

// Het magazijn op de bouwplaats: een container bij dit project, in één keer gevuld uit een standaardvoorraad.
function bouw_magazijn(frm) {
	frappe.call({ method: "openaec_bouw.voorraad.bij_project", args: { project: frm.doc.name } }).then((r) => {
		const d = r.message || {};
		if (!d.aan) return;
		const groep = __("Magazijn");
		for (const m of d.magazijnen) {
			frm.add_custom_button(`${m.naam} (${m.artikelen})`, () => frappe.set_route("magazijn", m.name), groep);
		}
		if (!d.mag_inrichten) return;
		frm.add_custom_button(
			__("Magazijn op de bouwplaats maken"),
			() => {
				const dialoog = new frappe.ui.Dialog({
					title: __("Magazijn op de bouwplaats"),
					fields: [
						{ fieldname: "naam", label: __("Naam"), fieldtype: "Data", default: __("Bouwplaats {0}", [frm.doc.project_name || frm.doc.name]), reqd: 1 },
						{ fieldname: "standaardvoorraad", label: __("Vullen met standaardvoorraad"), fieldtype: "Link", options: "Standaardvoorraad" },
						{
							fieldname: "uit_magazijn",
							label: __("Uit welk magazijn"),
							fieldtype: "Link",
							options: "Warehouse",
							depends_on: "standaardvoorraad",
							mandatory_depends_on: "standaardvoorraad",
							get_query: () => ({ filters: { is_group: 0, company: frm.doc.company } }),
						},
						{ fieldname: "boek", label: __("Meteen boeken"), fieldtype: "Check", depends_on: "standaardvoorraad", description: __("Zonder vinkje staat de verplaatsing klaar als concept.") },
					],
					primary_action_label: __("Maken"),
					primary_action: (waarden) =>
						frappe.call({ method: "openaec_bouw.voorraad.projectmagazijn", args: { project: frm.doc.name, ...waarden }, freeze: true }).then((r) => {
							dialoog.hide();
							const uit = r.message;
							const tekort = uit.tekort.length ? " " + __("Niet geboekt: van {0} artikelen ligt er te weinig in het magazijn waaruit gevuld wordt.", [uit.tekort.length]) : "";
							frappe.msgprint({
								title: __("Magazijn gemaakt"),
								indicator: uit.tekort.length ? "orange" : "green",
								message:
									__("Magazijn {0} hoort nu bij dit project.", [frappe.utils.escape_html(uit.magazijn)]) +
									(uit.boeking ? " " + (uit.geboekt ? __("De standaardvoorraad is verplaatst.") : __("De verplaatsing staat klaar als concept: {0}.", [`<a href="/desk/stock-entry/${encodeURIComponent(uit.boeking)}">${frappe.utils.escape_html(uit.boeking)}</a>`])) : "") +
									tekort,
							});
							frm.reload_doc();
						}),
				});
				dialoog.show();
			},
			groep,
		);
	});
}
