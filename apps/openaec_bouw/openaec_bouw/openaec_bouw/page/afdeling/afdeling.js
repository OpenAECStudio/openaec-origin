// Dashboard van een afdeling: de cijfers waarop het afdelingshoofd stuurt. Het werk doet openaec_bouw.afdelingen.dashboard;
// zonder keuze opent de afdeling waarvan de gebruiker hoofd is.

frappe.pages["afdeling"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Afdeling"), single_column: true });
	wrapper.afdeling = new Afdeling(page);
};
frappe.pages["afdeling"].on_page_show = function (wrapper) {
	const gekozen = frappe.get_route()[1];
	wrapper.afdeling && wrapper.afdeling.laad(gekozen ? decodeURIComponent(gekozen) : null);
};

class Afdeling {
	constructor(page) {
		this.page = page;
		const jaar = frappe.datetime.get_today().slice(0, 4);
		this.afdeling = page.add_field({ fieldname: "afdeling", label: __("Afdeling"), fieldtype: "Link", options: "Department", get_query: () => ({ filters: { disabled: 0, is_group: 0 } }), change: () => this.laad() });
		this.van = page.add_field({ fieldname: "van", label: __("Van"), fieldtype: "Date", default: `${jaar}-01-01`, change: () => this.laad() });
		this.tot = page.add_field({ fieldname: "tot", label: __("Tot en met"), fieldtype: "Date", default: frappe.datetime.get_today(), change: () => this.laad() });
		page.set_secondary_action(__("Vernieuwen"), () => this.laad(), "refresh");
		page.add_inner_button(__("Afdeling openen"), () => this.afdeling.get_value() && frappe.set_route("Form", "Department", this.afdeling.get_value()));
		this.$body = $('<div class="afdeling" style="display:grid;gap:16px;padding-top:12px"></div>').appendTo(page.body);
	}

	laad(gekozen) {
		if (this.bezig) return;
		this.bezig = true;
		const afdeling = gekozen || this.afdeling.get_value() || null;
		return frappe
			.call({ method: "openaec_bouw.afdelingen.dashboard", args: { afdeling, van: this.van.get_value() || null, tot: this.tot.get_value() || null } })
			.then((r) => this.teken(r.message))
			.always(() => (this.bezig = false)); // jQuery kent geen finally
	}

	waarde(k) {
		if (k.waarde == null) return "–";
		if (k.soort === "bedrag") return format_currency(k.waarde, "EUR", 0);
		if (k.soort === "procent") return `${format_number(k.waarde, null, 1)}%`;
		if (k.soort === "uren") return __("{0} uur", [format_number(k.waarde, null, 0)]);
		if (k.soort === "dagen") return __("{0} dagen", [format_number(k.waarde, null, 0)]);
		return format_number(k.waarde, null, k.waarde % 1 ? 1 : 0);
	}

	vergelijk(k) {
		if (k.vorig == null || k.waarde == null) return "";
		const verschil = k.vorig ? (100 * (k.waarde - k.vorig)) / Math.abs(k.vorig) : null;
		if (verschil == null) return __("vorig jaar: {0}", [this.waarde({ ...k, waarde: k.vorig })]);
		const goed = k.hoger_beter == null ? null : (verschil >= 0) === k.hoger_beter;
		const kleur = goed == null ? "var(--text-muted)" : goed ? "var(--green-600)" : "var(--red-600)";
		return `<span style="color:${kleur}">${verschil >= 0 ? "▲" : "▼"} ${format_number(Math.abs(verschil), null, 0)}%</span> ${__("t.o.v. vorig jaar")}`;
	}

	teken(d) {
		const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
		if (!d.afdeling) {
			return this.$body.html(`<div class="frappe-card text-muted" style="padding:32px">${__("Kies een afdeling. Ben je zelf afdelingshoofd, dan opent hier je eigen afdeling.")}</div>`);
		}
		this.afdeling.set_value && this.afdeling.$input.val(d.afdeling);
		this.afdeling.value = d.afdeling;
		this.page.set_title(`${esc(d.naam)} · ${esc(d.bedrijf || "")}`);
		const tegels = d.kpis.map(
			(k) => `<a class="frappe-card" style="padding:12px 16px;display:block;color:inherit;text-decoration:none" href="${esc(k.route || "#")}">
				<div class="text-muted small">${esc(k.label)}</div>
				<div style="font-size:24px;font-weight:600">${this.waarde(k)}</div>
				<div class="small">${this.vergelijk(k)}</div></a>`,
		);
		const tabel = (titel, kop, rijen, leeg) =>
			`<div class="frappe-card" style="padding:0;overflow:auto"><h4 style="margin:0;padding:12px 16px;border-bottom:1px solid var(--border-color)">${titel}</h4>${
				rijen.length ? `<table class="table" style="margin:0"><thead><tr>${kop.map((k) => `<th>${k}</th>`).join("")}</tr></thead><tbody>${rijen.join("")}</tbody></table>` : `<div class="text-muted" style="padding:16px">${leeg}</div>`
			}</div>`;
		const mensen = d.mensen.map(
			(m) => `<tr><td><a href="/desk/employee/${encodeURIComponent(m.name)}">${esc(m.employee_name)}</a>${m.name === d.hoofd ? ` <span class="indicator-pill blue">${__("Hoofd")}</span>` : ""}</td><td>${esc(m.designation || "")}</td><td>${m.date_of_joining ? frappe.datetime.str_to_user(m.date_of_joining) : ""}</td></tr>`,
		);
		const kansen = (d.kansen || []).map(
			(k) => `<tr><td><a href="/desk/opportunity/${encodeURIComponent(k.name)}">${esc(k.title || k.customer_name || k.party_name)}</a><br><small class="text-muted">${esc(k.customer_name || k.party_name)}</small></td><td>${esc(__(k.sales_stage || ""))}</td><td class="text-right">${format_number(k.probability || 0, null, 0)}%</td><td class="text-right" style="white-space:nowrap">${format_currency(k.opportunity_amount, "EUR", 0)}</td><td>${k.expected_closing ? frappe.datetime.str_to_user(k.expected_closing) : ""}</td></tr>`,
		);
		const zaken = (d.zaken || []).map(
			(z) => `<tr><td><a href="/desk/juridische-zaak/${encodeURIComponent(z.name)}">${esc(z.titel)}</a><br><small class="text-muted">${esc(z.wederpartij_naam || "")} · ${esc(__(z.rol))}</small></td><td>${esc(__(z.forum || ""))}</td><td>${esc(__(z.status))}</td><td class="text-right" style="white-space:nowrap">${z.vordering ? format_currency(z.vordering, "EUR", 0) : "–"}</td><td style="white-space:nowrap">${z.volgende_zitting ? frappe.datetime.str_to_user(z.volgende_zitting).slice(0, 16) : ""}</td></tr>`,
		);
		this.$body.html(`
			<div class="text-muted">${__("Soort: {0} · hoofd: {1} · {2} t/m {3}", [esc(__(d.soort)), esc(d.hoofd_naam || __("niet ingevuld")), frappe.datetime.str_to_user(d.van), frappe.datetime.str_to_user(d.tot)])}${d.bedrijven.length > 1 ? " · " + __("hele groep") : ""}</div>
			<div style="display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(210px,1fr))">${tegels.join("") || `<div class="text-muted">${__("Voor deze soort afdeling zijn nog geen cijfers.")}</div>`}</div>
			<div class="afdeling-grafieken" style="display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(380px,1fr))"></div>
			${kansen.length ? tabel(__("Grootste open verkoopkansen"), [__("Kans"), __("Fase"), __("Kans"), __("Bedrag"), __("Verwacht")], kansen, "") : ""}
			${zaken.length ? tabel(__("Lopende juridische zaken"), [__("Zaak"), __("Forum"), __("Status"), __("Vordering"), __("Volgende zitting")], zaken, "") : ""}
			${tabel(__("Mensen in de afdeling"), [__("Naam"), __("Functie"), __("In dienst sinds")], mensen, __("Nog niemand in deze afdeling."))}`);
		const $grafieken = this.$body.find(".afdeling-grafieken");
		d.grafieken.forEach((g) => {
			const $kaart = $(`<div class="frappe-card" style="padding:12px 16px"><h5 style="margin:0 0 8px">${esc(g.titel)}</h5><div></div></div>`).appendTo($grafieken);
			new frappe.Chart($kaart.find("div")[0], {
				type: g.type,
				height: 220,
				data: { labels: g.labels, datasets: g.reeksen },
				colors: ["#2563eb", "#cbd5e1"],
				axisOptions: { xIsSeries: 1 },
				barOptions: { spaceRatio: 0.4 },
			});
		});
	}
}
