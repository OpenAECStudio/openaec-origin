// Nog te doen: wat op jou wacht, uit alle onderdelen bij elkaar. Het werk doet openaec_bouw.nogtedoen; een punt
// verdwijnt als het in zijn eigen scherm gedaan is.

frappe.pages["nog-te-doen"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Nog te doen"), single_column: true });
	wrapper.nogtedoen = new NogTeDoen(page);
};
frappe.pages["nog-te-doen"].on_page_show = function (wrapper) {
	wrapper.nogtedoen && wrapper.nogtedoen.laad();
};

class NogTeDoen {
	constructor(page) {
		this.page = page;
		page.set_secondary_action(__("Vernieuwen"), () => this.laad(), "refresh");
		this.$body = $('<div style="display:grid;gap:16px;padding-top:12px;max-width:980px"></div>').appendTo(page.body);
	}

	laad() {
		return frappe.call({ method: "openaec_bouw.nogtedoen.mijn" }).then((r) => this.teken(r.message));
	}

	teken(d) {
		const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
		const pil = { "te-laat": ["red", __("Te laat")], vandaag: ["orange", __("Vandaag")], "deze-week": ["blue", __("Deze week")] };
		this.page.set_indicator(d.aantal ? __("{0} punten", [d.aantal]) : __("Niets"), d.te_laat ? "red" : d.aantal ? "blue" : "green");
		if (!d.aantal) {
			this.$body.html(`<div class="frappe-card text-muted" style="padding:32px;text-align:center">${__("Er wacht niets op je.")}</div>`);
			return;
		}
		const kop =
			d.te_laat || d.vandaag
				? `<div class="text-muted">${[d.te_laat ? __("{0} te laat", [d.te_laat]) : "", d.vandaag ? __("{0} voor vandaag", [d.vandaag]) : ""].filter(Boolean).join(" · ")}</div>`
				: "";
		this.$body.html(
			kop +
				d.groepen
					.map(
						(g) => `
			<div class="frappe-card" style="padding:0;overflow:hidden">
				<h4 style="margin:0;padding:12px 16px;border-bottom:1px solid var(--border-color)">${esc(g.kop)} <small class="text-muted">${g.punten.length}</small></h4>
				<table class="table" style="margin:0"><tbody>${g.punten
					.map(
						(p) => `<tr>
						<td><a href="${esc(p.route)}">${esc(p.titel)}</a>${p.uitleg ? `<br><small class="text-muted">${esc(p.uitleg)}</small>` : ""}</td>
						<td class="text-right" style="white-space:nowrap;width:1%">
							${p.datum ? `<small class="text-muted">${frappe.datetime.str_to_user(p.datum)}</small> ` : ""}
							${pil[p.dringend] ? `<span class="indicator-pill ${pil[p.dringend][0]}">${pil[p.dringend][1]}</span>` : ""}
						</td>
					</tr>`,
					)
					.join("")}</tbody></table>
			</div>`,
					)
					.join(""),
		);
	}
}
