// Vastgoed en beheer: een IFC-model inlezen naar de boom van plekken en naar gebouwelementen, en zien wat er hangt.
frappe.ui.form.on("Location", {
	refresh(frm) {
		if (frm.is_new()) return;
		// QR-stickers: voor deze plek, of voor alles wat er direct onder hangt (de ruimten van een bouwlaag).
		frm.add_custom_button(__("Deze plek"), () => window.open(`/etiketten?soort=r&namen=${encodeURIComponent(frm.doc.name)}`, "_blank"), __("QR-stickers"));
		frm.add_custom_button(__("De plekken hieronder"), () => window.open(`/etiketten?soort=r&plek=${encodeURIComponent(frm.doc.name)}`, "_blank"), __("QR-stickers"));
		frm.add_custom_button(__("De installaties hier"), () => window.open(`/etiketten?soort=e&plek=${encodeURIComponent(frm.doc.name)}`, "_blank"), __("QR-stickers"));
		// Naar het werkscherm Vastgoed: de locatie op de kaart, het gebouw in 3D, de ruimte in het gebouw.
		if (["Locatie", "Gebouw", "Bouwlaag", "Ruimte"].includes(frm.doc.xyz_soort_locatie)) {
			frm.add_custom_button(__("Toon in 3D"), () => {
				frappe.call({ method: "openaec_bouw.vastgoed_scherm.waar", args: { doctype: "Location", naam: frm.doc.name } }).then((r) => {
					const w = r.message;
					frappe.set_route(...["vastgoed", w.locatie, w.gebouw, w.plek].filter(Boolean));
				});
			});
		}
		if (!["Portefeuille", "Locatie", "Gebouw"].includes(frm.doc.xyz_soort_locatie)) return;

		frm.add_custom_button(__("IFC inlezen"), () => {
			const d = new frappe.ui.Dialog({
				title: __("IFC-model inlezen"),
				fields: [
					{
						fieldname: "bestand",
						fieldtype: "Attach",
						label: __("IFC-bestand"),
						reqd: 1,
						default: frm.doc.model,
						options: { restrictions: { allowed_file_types: [".ifc"] } },
					},
					{
						fieldname: "schil",
						fieldtype: "Check",
						label: __("Ook wanden, vloeren en daken als element"),
						description: __("Standaard alleen installaties en inrichting: wat je beheert."),
					},
					{
						fieldtype: "HTML",
						options: `<p class="text-muted small">${__(
							"Plekken en elementen worden herkend aan hun GlobalId. Wat je in ERPNext hebt ingevuld blijft staan; wat uit het model is verdwenen wordt gemarkeerd, niet verwijderd.",
						)}</p>`,
					},
				],
				primary_action_label: __("Inlezen"),
				primary_action(waarden) {
					d.hide();
					// Bij een gebouw hangt het model onder de plek erboven: het gebouw zelf wordt herkend aan zijn GlobalId.
					const onder = frm.doc.xyz_soort_locatie === "Gebouw" ? frm.doc.parent_location : frm.doc.name;
					frappe
						.call({
							method: "openaec_bouw.vastgoed.ifc_inlezen",
							args: { bestand: waarden.bestand, onder, bedrijf: frm.doc.bedrijf, schil: waarden.schil ? 1 : 0 },
							freeze: true,
							freeze_message: __("Model lezen…"),
						})
						.then((r) => {
							const t = r.message;
							if (t.achtergrond) {
								frappe.msgprint(__("Dit is een groot model. Het wordt op de achtergrond ingelezen; je krijgt een melding als het klaar is."));
								return;
							}
							frappe.msgprint({
								title: __("Model ingelezen"),
								indicator: "green",
								message: [
									__("Plekken: {0} nieuw, {1} bijgewerkt", [t.locaties_nieuw, t.locaties_bijgewerkt]),
									__("Elementen: {0} nieuw, {1} bijgewerkt", [t.elementen_nieuw, t.elementen_bijgewerkt]),
									t.niet_meer_in_model ? __("Niet meer in het model: {0}", [t.niet_meer_in_model]) : "",
								]
									.filter(Boolean)
									.join("<br>"),
							});
							frm.reload_doc();
						});
				},
			});
			d.show();
		});

		frm.add_custom_button(__("Elementen"), () => {
			const veld = frm.doc.xyz_soort_locatie === "Gebouw" ? "gebouw" : "locatie";
			frappe.set_route("List", "Gebouwelement", { [veld]: frm.doc.name });
		});

		frappe.call({ method: "openaec_bouw.vastgoed.overzicht", args: { locatie: frm.doc.name } }).then((r) => {
			const o = r.message || {};
			const plekken = Object.entries(o.plekken || {}).map(([soort, n]) => `${n} × ${frappe.utils.escape_html(__(soort))}`);
			const elementen = (o.elementen || []).slice(0, 8).map(([soort, n]) => `${n} × ${frappe.utils.escape_html(soort)}`);
			if (!plekken.length && !elementen.length) return;
			frm.dashboard.clear_headline();
			frm.dashboard.set_headline(
				[plekken.join(" · "), elementen.join(" · ")].filter(Boolean).join("<br>"),
			);
		});
	},
});
