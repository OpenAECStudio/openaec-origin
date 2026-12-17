// Op een concept-inkoopfactuur: de assistent stelt een boeking voor (project en rekening per regel, de btw-code).
// Het voorstel staat erboven tot iemand het overneemt of afwijst; het werk doet openaec_bouw.voorboeken.
frappe.ui.form.on("Purchase Invoice", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.docstatus !== 0 || !frappe.user.has_role(["Accounts User", "Accounts Manager", "System Manager"])) return;
		const roep = (functie) => frappe.call({ method: `openaec_bouw.voorboeken.${functie}`, args: { factuur: frm.doc.name }, freeze: true });
		frm.add_custom_button(__("Boeking voorstellen"), () =>
				roep("stel_voor").then((r) => {
					if (r.message.leeg) frappe.msgprint(__("Er is bij deze factuur niets voor te stellen: de leverancier heeft nog geen geboekte facturen en er is geen inkooporder."));
					frm.reload_doc();
				}),
			__("Assistent"),
		);
		if (frm.doc.xyz_voorstel_status !== "Voorgesteld") return;
		frappe.call({ method: "openaec_bouw.voorboeken.voorstel", args: { factuur: frm.doc.name } }).then((r) => {
			const v = r.message;
			if (!v || frm.doc.xyz_voorstel_status !== "Voorgesteld") return;
			const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
			const cel = (nieuw, nu) => (nieuw ? (nieuw === nu ? esc(nieuw) : `<b>${esc(nieuw)}</b>`) : `<span class="text-muted">${__("geen voorstel")}</span>`);
			const rijen = v.regels
				.map(
					(x) => `<tr><td>${esc(x.naam)}</td><td class="text-right">${format_currency(x.bedrag, v.valuta)}</td>
					<td>${cel(x.project, x.nu_project)}</td><td>${cel(x.rekening, x.nu_rekening)}</td><td>${x.kostensoort ? esc(__(x.kostensoort)) : ""}</td></tr>`,
				)
				.join("");
			frm.dashboard.clear_headline();
			frm.dashboard.set_headline(`
				<div><b>${__("Voorstel van de assistent")}</b> <span class="text-muted">${v.bron === "model" ? __("uit de factuur en eerdere boekingen") : __("uit eerdere boekingen")}</span></div>
				<div class="text-muted" style="margin:4px 0 8px">${esc(v.toelichting)}</div>
				<table class="table table-bordered" style="background:var(--fg-color);margin-bottom:8px"><thead><tr>
					<th>${__("Regel")}</th><th class="text-right">${__("Bedrag")}</th><th>${__("Project")}</th><th>${__("Rekening")}</th><th>${__("Kostensoort")}</th></tr></thead>
					<tbody>${rijen}</tbody></table>
				<div style="margin-bottom:8px">${__("Btw")}: ${cel(v.btw_sjabloon, v.nu_btw_sjabloon)}</div>
				<button class="btn btn-xs btn-primary" data-voorstel="neem_over">${__("Overnemen")}</button>
				<button class="btn btn-xs btn-default" data-voorstel="wijs_af">${__("Niet gebruiken")}</button>`);
			frm.dashboard.wrapper.find("[data-voorstel]").on("click", (e) => roep($(e.currentTarget).attr("data-voorstel")).then(() => frm.reload_doc()));
		});
	},
});
