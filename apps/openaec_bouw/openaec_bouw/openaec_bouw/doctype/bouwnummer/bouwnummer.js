// Bouwnummer: naar het scherm van de kopersbegeleider, met de optielijst en het model.
frappe.ui.form.on("Bouwnummer", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Opties en wensen"), () => frappe.set_route("kopers", frm.doc.name)).addClass("btn-primary");
		frm.add_custom_button(__("Wijzigingen"), () => frappe.set_route("List", "Wijziging", { bouwnummer: frm.doc.name }));
		if (frm.doc.koper && !frm.doc.contract)
			frm.add_custom_button(__("Contract maken"), () =>
				frappe.call({ method: "openaec_bouw.woning.maak_contract", args: { bouwnummer: frm.doc.name }, freeze: true }).then((r) => frappe.set_route("Form", "Contract", r.message)),
			);
		if (frm.doc.koper)
			frappe.db.count("Wijziging", { filters: { bouwnummer: frm.doc.name, status: "Goedgekeurd", prijs: ["!=", 0], factuur: ["is", "not set"] } }).then((aantal) => {
				if (!aantal) return;
				frm.add_custom_button(__("Meerwerk factureren"), () =>
					frappe.confirm(__("{0} goedgekeurde wijzigingen op een conceptfactuur aan de koper zetten?", [aantal]), () =>
						frappe.call({ method: "openaec_bouw.kopers.factureer_meerwerk", args: { bouwnummer: frm.doc.name }, freeze: true }).then((r) => frappe.set_route("Form", "Sales Invoice", r.message)),
					),
				);
			});
		frm.add_custom_button(__("Wat de koper ziet"), () => window.open(`/portaal/w/${encodeURIComponent(frm.doc.name)}`, "_blank"));
		frm.add_custom_button(__("Model naar de Git-server"), () =>
			frappe.call({ method: "openaec_bouw.woning.werk_model_bij", args: { bouwnummer: frm.doc.name }, freeze: true }).then((r) => {
				const uit = r.message || {};
				frappe.show_alert(uit.versie ? __("Het model staat op de Git-server.") : __("Niet geschreven: {0}", [__(uit.overgeslagen || uit.fout || "")]));
				frm.reload_doc();
			}),
		);
		frm.add_custom_button(__("Opleveringen"), () => frappe.set_route("List", "Oplevering", { bouwnummer: frm.doc.name }), __("Oplevering en nazorg"));
		frm.add_custom_button(
			__("Oplevering plannen"),
			() => frappe.new_doc("Oplevering", { project: frm.doc.project, bouwnummer: frm.doc.name }),
			__("Oplevering en nazorg"),
		);
		frm.add_custom_button(
			__("Melding vastleggen"),
			() =>
				frappe.prompt(
					[
						{ fieldname: "omschrijving", fieldtype: "Small Text", label: __("Wat is er aan de hand?"), reqd: 1 },
						{ fieldname: "ruimte", fieldtype: "Data", label: __("Plek in de woning") },
						{ fieldname: "melder", fieldtype: "Data", label: __("Naam van de melder") },
						{ fieldname: "telefoon", fieldtype: "Data", label: __("Telefoon van de melder") },
					],
					(v) => frappe.call({ method: "openaec_bouw.nazorg.meld_bij_woning", args: { bouwnummer: frm.doc.name, ...v }, freeze: true }).then((r) => (frappe.model.can_read("Issue") ? frappe.set_route("Form", "Issue", r.message) : frm.reload_doc())),
					__("Melding vastleggen"),
				),
			__("Oplevering en nazorg"),
		);
		frm.add_custom_button(
			__("Meldlink en QR-code maken"),
			() =>
				frappe.confirm(__("De link is alleen nu te zien, en een eerdere link van deze woning werkt daarna niet meer. Doorgaan?"), () =>
					frappe.call({ method: "openaec_bouw.nazorg.maak_meldlink", args: { bouwnummer: frm.doc.name }, freeze: true }).then((r) => {
						const uit = r.message || {};
						frappe.msgprint({
							title: __("Meldlink voor de bewoner"),
							message: `<p>${__("Kopieer deze link nu of druk de QR-code af: hij is hierna niet meer te zien.")}</p><p style="word-break:break-all"><b>${frappe.utils.escape_html(uit.url)}</b></p><div style="max-width:220px">${uit.qr}</div>`,
						});
						frm.reload_doc();
					}),
				),
			__("Oplevering en nazorg"),
		);
		toon_nazorg(frm);
		if (frm.doc.open_wijzigingen) frm.dashboard.set_headline_alert(__("{0} wijzigingen zijn nog niet definitief.", [frm.doc.open_wijzigingen]), "orange");
	},
});

// De termijnen en de meldingen van de woning, onder Oplevering en nazorg.
function toon_nazorg(frm) {
	const veld = frm.get_field("nazorg_html");
	if (!veld) return;
	veld.$wrapper.empty();
	frappe.call({ method: "openaec_bouw.nazorg.woning", args: { bouwnummer: frm.doc.name } }).then((r) => {
		const n = r.message;
		if (!n) return;
		const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
		const dag = (d) => (d ? frappe.datetime.str_to_user(d) : "");
		const termijnen = n.termijnen
			.map((t) => `<tr><td>${esc(t.onderdeel)}</td><td>${esc(__(t.garantiegever || ""))}${t.onderaannemer_naam ? ": " + esc(t.onderaannemer_naam) : ""}</td><td>${dag(t.tot)}</td>
				<td>${t.lopend ? `<span class="indicator-pill green">${__("loopt nog {0} dagen", [t.dagen])}</span>` : `<span class="indicator-pill gray">${__("afgelopen")}</span>`}</td></tr>`)
			.join("");
		const kleur = { Nieuw: "orange", Doorgezet: "blue", Opgelost: "green" };
		// Zonder rechten op de Issues van ERPNext opent een melding in het rapport Nazorgmeldingen (doorzetten, oplossen).
		const rapport = "/desk/query-report/Nazorgmeldingen?bouwnummer=" + encodeURIComponent(frm.doc.name) + "&stand=Alle";
		const meldingen = n.meldingen
			.map((m) => `<tr><td><a href="${n.mag_issue ? "/desk/issue/" + encodeURIComponent(m.name) : rapport}">${esc(m.subject)}</a></td><td>${dag(m.opening_date)}</td><td>${esc(__(m.xyz_termijn || ""))}</td>
				<td><span class="indicator-pill ${m.te_laat ? "red" : kleur[m.stand]}">${esc(__(m.stand))}${m.onderaannemer_naam ? ": " + esc(m.onderaannemer_naam) : ""}${m.te_laat ? " · " + __("te laat") : ""}</span></td></tr>`)
			.join("");
		veld.$wrapper.html(`
			<div class="text-muted" style="margin-bottom:6px">${n.opgeleverd_op ? __("Opgeleverd op {0}.", [dag(n.opgeleverd_op)]) : __("Nog niet opgeleverd: de termijnen beginnen bij de getekende oplevering.")}
				${n.meldlink_op ? __("Er is een meldlink voor de bewoner.") : __("Er is nog geen meldlink voor de bewoner.")}</div>
			${termijnen ? `<table class="table table-bordered" style="margin-bottom:10px"><thead><tr><th>${__("Termijn")}</th><th>${__("Garantie van")}</th><th>${__("Tot en met")}</th><th></th></tr></thead><tbody>${termijnen}</tbody></table>` : ""}
			${meldingen ? `<table class="table table-bordered"><thead><tr><th>${__("Melding")}</th><th>${__("Gemeld op")}</th><th>${__("Valt onder")}</th><th>${__("Stand")}</th></tr></thead><tbody>${meldingen}</tbody></table>` : `<div class="text-muted">${__("Er zijn geen meldingen bij deze woning.")}</div>`}`);
	});
}
