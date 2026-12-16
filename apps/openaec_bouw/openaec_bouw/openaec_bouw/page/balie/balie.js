// Balie: wat er vandaag afgehaald en bezorgd wordt, klaarzetten, meegeven, en de zaagstaat voor de zagerij.
// Het werk doet openaec_bouw.handel.

frappe.pages["balie"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Balie: afhalen en bezorgen"), single_column: true });
	wrapper.balie = new Balie(page);
};
frappe.pages["balie"].on_page_show = function (wrapper) {
	wrapper.balie && wrapper.balie.laad();
};

class Balie {
	constructor(page) {
		this.page = page;
		this.datum = page.add_field({ fieldname: "datum", label: __("Dag"), fieldtype: "Date", default: frappe.datetime.get_today(), change: () => this.laad() });
		page.set_secondary_action(__("Vernieuwen"), () => this.laad(), "refresh");
		page.add_inner_button(__("Zaagstaat van de dag"), () => this.zaagstaat());
		page.add_inner_button(__("Nieuwe order"), () => frappe.new_doc("Sales Order"));
		this.$body = $('<div style="display:grid;gap:16px;padding-top:12px"></div>').appendTo(page.body);
		this.$body.on("click", "[data-doe]", (e) => this.doe($(e.currentTarget)));
	}

	roep(functie, args) {
		return frappe.call({ method: `openaec_bouw.handel.${functie}`, args, freeze: true }).then((r) => r.message);
	}

	laad() {
		return frappe.call({ method: "openaec_bouw.handel.dagoverzicht", args: { datum: this.datum.get_value() || null } }).then((r) => this.teken(r.message));
	}

	teken(d) {
		const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
		const lijst = (titel, orders, mee) => `
			<div class="frappe-card" style="padding:0;overflow:hidden">
				<h4 style="margin:0;padding:12px 16px;border-bottom:1px solid var(--border-color)">${titel} <small class="text-muted">${orders.length}</small></h4>
				${
					orders.length
						? `<table class="table" style="margin:0"><tbody>${orders
								.map(
									(o) => `<tr>
							<td><a href="/desk/sales-order/${encodeURIComponent(o.name)}">${esc(o.customer_name)}</a><br><small class="text-muted">${esc(o.name)}${o.te_laat ? ` · <span class="text-danger">${__("van {0}", [frappe.datetime.str_to_user(o.delivery_date)])}</span>` : ""}${o.xyz_dagdeel ? " · " + esc(__(o.xyz_dagdeel)) : ""}</small></td>
							<td>${__("{0} regels", [o.regels])}${o.zaagregels ? `<br><a href="#" data-doe="zaagstaat" data-order="${esc(o.name)}">${__("{0} met zaagwerk", [o.zaagregels])}</a>` : ""}</td>
							<td>${esc(o.adres)}${o.xyz_leverinstructie ? `<br><small>${esc(o.xyz_leverinstructie)}</small>` : ""}</td>
							<td class="text-right" style="white-space:nowrap">
								${o.xyz_klaargezet ? `<span class="indicator-pill green">${__("Staat klaar")}</span> ` : `<button class="btn btn-xs btn-default" data-doe="klaar" data-order="${esc(o.name)}">${__("Klaarzetten")}</button> `}
								<button class="btn btn-xs btn-primary" data-doe="mee" data-order="${esc(o.name)}">${mee}</button>
							</td>
						</tr>`,
								)
								.join("")}</tbody></table>`
						: `<div class="text-muted" style="padding:16px">${__("Niets voor deze dag.")}</div>`
				}
			</div>`;
		this.$body.html(lijst(__("Afhalen"), d.afhalen, __("Meegegeven")) + lijst(__("Bezorgen"), d.bezorgen, __("Afgeleverd")));
	}

	doe(knop) {
		const order = knop.attr("data-order");
		const doe = knop.attr("data-doe");
		if (doe === "klaar") return this.roep("zet_klaar", { order }).then(() => this.laad());
		if (doe === "zaagstaat") return this.zaagstaat(order);
		if (doe === "mee") {
			return this.roep("geef_mee", { order }).then((uit) => {
				frappe.show_alert({ message: uit.geboekt ? __("Pakbon {0} is gemaakt.", [uit.pakbon]) : uit.melding, indicator: uit.geboekt ? "green" : "orange" }, 8);
				this.laad();
			});
		}
	}

	zaagstaat(order) {
		this.roep("zaagstaat", order ? { order } : { datum: this.datum.get_value() || null }).then((rijen) => {
			const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
			const tabel = rijen.length
				? `<table class="table table-bordered table-sm"><thead><tr><th>${__("Order")}</th><th>${__("Artikel")}</th><th class="text-right">${__("Maat (mm)")}</th><th class="text-right">${__("Stukken")}</th><th class="text-right">${__("Sneden")}</th></tr></thead><tbody>${rijen
						.map(
							(r) =>
								`<tr><td>${esc(r.klant)}<br><small class="text-muted">${esc(r.order)} · ${esc(__(r.levering || ""))}</small></td><td>${esc(r.naam)}<br><small class="text-muted">${format_number(r.aantal, null, 2)} ${esc(r.eenheid)}</small></td><td class="text-right">${r.lengte || ""}${r.breedte ? " × " + r.breedte : ""}</td><td class="text-right">${r.stuks || ""}</td><td class="text-right">${r.sneden}</td></tr>`,
						)
						.join("")}</tbody></table>`
				: `<p class="text-muted">${__("Er is geen zaagwerk.")}</p>`;
			const d = new frappe.ui.Dialog({ title: __("Zaagstaat"), size: "large", fields: [{ fieldtype: "HTML", options: tabel }], primary_action_label: __("Afdrukken"), primary_action: () => {
					const venster = window.open("", "_blank");
					venster.document.write(`<html><head><title>${__("Zaagstaat")}</title><style>body{font-family:sans-serif}table{border-collapse:collapse;width:100%}td,th{border:1px solid #999;padding:4px 8px;text-align:left}small{color:#555}</style></head><body><h3>${__("Zaagstaat")}</h3>${tabel}</body></html>`);
					venster.document.close();
					venster.print();
				},
			});
			d.show();
		});
	}
}
