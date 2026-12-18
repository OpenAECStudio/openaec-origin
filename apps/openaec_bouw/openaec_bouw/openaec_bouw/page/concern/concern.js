// Concern: de cijfers van de groep als geheel, met wat onderling is eruit, en de onderlinge posities per paar
// bedrijven. Het werk doet openaec_bouw.concern.

frappe.pages["concern"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Concern"), single_column: true });
	wrapper.concern = new Concern(page);
};
frappe.pages["concern"].on_page_show = function (wrapper) {
	wrapper.concern && wrapper.concern.laad();
};

class Concern {
	constructor(page) {
		this.page = page;
		const jaar = frappe.datetime.get_today().slice(0, 4);
		this.bedrijf = page.add_field({ fieldname: "bedrijf", label: __("Groep"), fieldtype: "Select", options: [], change: () => this.laad() });
		this.van = page.add_field({ fieldname: "van", label: __("Van"), fieldtype: "Date", default: `${jaar}-01-01`, change: () => this.laad() });
		this.tot = page.add_field({ fieldname: "tot", label: __("Tot en met"), fieldtype: "Date", default: frappe.datetime.get_today(), change: () => this.laad() });
		page.set_secondary_action(__("Vernieuwen"), () => this.laad(), "refresh");
		page.add_inner_button(__("Concern inrichten"), () =>
			frappe.confirm(__("Voor elk bedrijf van de groep komt er een interne klant en een interne leverancier, als die er nog niet zijn."), () =>
				frappe.call({ method: "openaec_bouw.concern.richt_in", args: { bedrijf: this.bedrijf.get_value() }, freeze: true }).then((r) => {
					frappe.show_alert({ message: __("{0} bedrijven, {1} relaties gemaakt.", [r.message.bedrijven, r.message.gemaakt]), indicator: "green" });
					this.laad();
				}),
			),
		);
		page.add_inner_button(__("Rapport van ERPNext"), () => frappe.set_route("query-report", "Consolidated Financial Statement"));
		this.$body = $('<div style="display:grid;gap:16px;padding-top:12px"></div>').appendTo(page.body);
		this.$body.on("click", "[data-tegen]", (e) =>
			frappe.call({ method: "openaec_bouw.concern.tegenfactuur", args: { verkoopfactuur: $(e.currentTarget).attr("data-tegen") }, freeze: true }).then((r) => frappe.set_route("Form", "Purchase Invoice", r.message)),
		);
	}

	laad() {
		if (this.bezig) return;
		this.bezig = true;
		return frappe
			.call({ method: "openaec_bouw.concern.scherm", args: { bedrijf: this.bedrijf.get_value() || null, van: this.van.get_value() || null, tot: this.tot.get_value() || null } })
			.then((r) => this.teken(r.message))
			.always(() => (this.bezig = false)); // jQuery kent geen finally
	}

	teken(d) {
		const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
		if (!d.groepen.length) {
			this.$body.html(`<div class="frappe-card text-muted" style="padding:32px;text-align:center">${__("Er is geen groep: geen bedrijf heeft dochters. Zet bij een bedrijf het moederbedrijf om een groep te maken.")}</div>`);
			return;
		}
		const c = d.consolidatie;
		this.bedrijf.df.options = d.groepen.map((g) => g.moeder);
		this.bedrijf.refresh();
		this.bedrijf.$input.val(c.moeder);
		const geld = (b) => format_currency(b, c.valuta, 0);
		const kolommen = [
			["omzet", __("Omzet")],
			["kosten", __("Kosten")],
			["resultaat", __("Resultaat")],
			["activa", __("Activa")],
			["schulden", __("Schulden")],
			["vermogen", __("Eigen vermogen")],
		];
		const rij = (naam, cijfers, stijl) => `<tr style="${stijl || ""}"><td>${naam}</td>${kolommen.map(([k]) => `<td class="text-right">${geld(cijfers[k])}</td>`).join("")}</tr>`;
		const o = d.onderling;
		this.$body.html(`
			<div class="frappe-card" style="padding:0;overflow:auto">
				<h4 style="margin:0;padding:12px 16px;border-bottom:1px solid var(--border-color)">${__("Consolidatie")} <small class="text-muted">${frappe.datetime.str_to_user(c.van)} – ${frappe.datetime.str_to_user(c.tot)}</small></h4>
				<table class="table" style="margin:0"><thead><tr><th>${__("Bedrijf")}</th>${kolommen.map(([, t]) => `<th class="text-right">${t}</th>`).join("")}</tr></thead><tbody>
					${c.bedrijven.map((b) => rij(esc(b.bedrijf), b)).join("")}
					${rij(__("Opgeteld"), c.som, "font-weight:600;border-top:2px solid var(--border-color)")}
					${rij(__("Onderling eruit"), c.eliminatie, "color:var(--text-muted)")}
					${rij(__("Groep"), c.geconsolideerd, "font-weight:700;background:var(--subtle-fg)")}
				</tbody></table>
				${c.aansluitverschil ? `<div style="padding:10px 16px" class="text-danger">${__("Er is onderling {0} gefactureerd dat het andere bedrijf nog niet heeft geboekt. Het resultaat van de groep klopt pas als dat is weggewerkt.", [geld(c.aansluitverschil)])}</div>` : ""}
			</div>
			<div class="frappe-card" style="padding:0;overflow:auto">
				<h4 style="margin:0;padding:12px 16px;border-bottom:1px solid var(--border-color)">${__("Onderlinge posities")}</h4>
				${
					o.paren.length
						? `<table class="table" style="margin:0"><thead><tr><th>${__("Van")}</th><th>${__("Aan")}</th><th class="text-right">${__("Facturen")}</th><th class="text-right">${__("Gefactureerd")}</th><th class="text-right">${__("Geboekt bij de ander")}</th><th class="text-right">${__("Verschil")}</th><th class="text-right">${__("Vordering")}</th><th class="text-right">${__("Schuld")}</th></tr></thead><tbody>
					${o.paren.map((p) => `<tr><td>${esc(p.van)}</td><td>${esc(p.aan)}</td><td class="text-right">${p.facturen}</td><td class="text-right">${geld(p.gefactureerd)}</td><td class="text-right">${geld(p.geboekt)}</td><td class="text-right ${p.verschil ? "text-danger" : ""}">${geld(p.verschil)}</td><td class="text-right">${geld(p.vordering)}</td><td class="text-right">${geld(p.schuld)}</td></tr>`).join("")}
				</tbody></table>`
						: `<div class="text-muted" style="padding:16px">${__("Er is onderling niets gefactureerd.")}</div>`
				}
			</div>
			${
				o.ontbreekt.length
					? `<div class="frappe-card" style="padding:0;overflow:auto">
				<h4 style="margin:0;padding:12px 16px;border-bottom:1px solid var(--border-color)">${__("Nog niet geboekt bij het andere bedrijf")} <small class="text-muted">${o.ontbreekt.length}</small></h4>
				<table class="table" style="margin:0"><tbody>
					${o.ontbreekt
						.slice(0, 100)
						.map(
							(f) => `<tr><td><a href="/desk/sales-invoice/${encodeURIComponent(f.factuur)}">${esc(f.factuur)}</a><br><small class="text-muted">${frappe.datetime.str_to_user(f.datum)}</small></td><td>${esc(f.van)} → ${esc(f.aan)}</td><td class="text-right">${geld(f.bedrag)}</td>
						<td class="text-right">${f.tegenfactuur ? `<a href="/desk/purchase-invoice/${encodeURIComponent(f.tegenfactuur)}">${__("Concept {0}", [esc(f.tegenfactuur)])}</a>` : `<button class="btn btn-xs btn-default" data-tegen="${esc(f.factuur)}">${__("Tegenfactuur klaarzetten")}</button>`}</td></tr>`,
						)
						.join("")}
				</tbody></table></div>`
					: ""
			}`);
	}
}
