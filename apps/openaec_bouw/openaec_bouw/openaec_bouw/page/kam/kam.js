// KAM: kwaliteit, arbo en milieu van één bedrijf over een periode. Het werk doet openaec_bouw.kam.overzicht.

frappe.pages["kam"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("KAM"), single_column: true });
	wrapper.kam = new Kam(page);
};
frappe.pages["kam"].on_page_show = function (wrapper) {
	wrapper.kam && wrapper.kam.laad();
};

const BRON = { Incident: "incident", "Quality Action": "quality-action", "Non Conformance": "non-conformance" };

class Kam {
	constructor(page) {
		this.page = page;
		const jaar = frappe.datetime.get_today().slice(0, 4);
		this.bedrijf = page.add_field({ fieldname: "bedrijf", label: __("Bedrijf"), fieldtype: "Select", options: [], change: () => this.laad() });
		this.van = page.add_field({ fieldname: "van", label: __("Van"), fieldtype: "Date", default: `${jaar}-01-01`, change: () => this.laad() });
		this.tot = page.add_field({ fieldname: "tot", label: __("Tot en met"), fieldtype: "Date", default: frappe.datetime.get_today(), change: () => this.laad() });
		page.set_secondary_action(__("Vernieuwen"), () => this.laad(), "refresh");
		const nieuw = (doctype, waarden) => frappe.new_doc(doctype, { bedrijf: this.bedrijf.get_value(), ...(waarden || {}) });
		page.add_inner_button(__("Toolbox"), () => nieuw("Toolbox"), __("Nieuw"));
		page.add_inner_button(__("Incident"), () => nieuw("Incident"), __("Nieuw"));
		page.add_inner_button(__("Werkplekinspectie"), () => nieuw("Werkplekinspectie"), __("Nieuw"));
		page.add_inner_button(__("Afvalafvoer"), () => nieuw("Afvalafvoer"), __("Nieuw"));
		page.add_inner_button(__("Afwijking"), () => frappe.new_doc("Non Conformance", { xyz_bedrijf: this.bedrijf.get_value() }), __("Nieuw"));
		page.add_inner_button(__("Bedrijfscertificaten"), () => frappe.set_route("List", "Bedrijfscertificaat", { bedrijf: this.bedrijf.get_value() }), __("Openen"));
		page.add_inner_button(__("Procedures"), () => frappe.set_route("Tree", "Quality Procedure"), __("Openen"));
		page.add_inner_button(__("RI&E"), () => frappe.set_route("List", "Risicoinventarisatie", { bedrijf: this.bedrijf.get_value() }), __("Openen"));
		page.add_inner_button(__("Doelstellingen"), () => frappe.set_route("List", "Quality Goal", { xyz_bedrijf: this.bedrijf.get_value() }), __("Openen"));
		page.add_inner_button(__("Beoordelingen"), () => frappe.set_route("List", "Quality Review", { xyz_bedrijf: this.bedrijf.get_value() }), __("Openen"));
		page.add_inner_button(__("Verbeteracties"), () => frappe.set_route("List", "Quality Action", { xyz_bedrijf: this.bedrijf.get_value() }), __("Openen"));
		this.$body = $('<div class="kam" style="display:grid;gap:16px;padding-top:12px"></div>').appendTo(page.body);
	}

	laad() {
		if (this.bezig) return;
		this.bezig = true;
		return frappe
			.call({ method: "openaec_bouw.kam.overzicht", args: { bedrijf: this.bedrijf.get_value() || null, van: this.van.get_value() || null, tot: this.tot.get_value() || null } })
			.then((r) => this.teken(r.message))
			.finally(() => (this.bezig = false));
	}

	teken(d) {
		const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
		if (!d.bedrijven.length) return this.$body.html(`<div class="frappe-card text-muted" style="padding:32px">${__("Er is nog geen bedrijf.")}</div>`);
		this.bedrijf.df.options = d.bedrijven;
		this.bedrijf.refresh();
		this.bedrijf.$input.val(d.bedrijf);
		const getal = (w) => (w == null ? "–" : format_number(w, null, w % 1 ? 1 : 0));
		const w = d.waarden;
		const kaart = (titel, waarde, onder, kleur) =>
			`<div class="frappe-card" style="padding:12px 16px"><div class="text-muted small">${titel}</div><div style="font-size:24px;font-weight:600;${kleur ? `color:var(--${kleur}-600)` : ""}">${waarde}</div><div class="text-muted small">${onder || ""}</div></div>`;
		const inc = Object.entries(d.incidenten).map(([s, n]) => `${esc(__(s))}: ${n}`).join(" · ");
		const tegels = [
			kaart(__("LTIF"), getal(w.LTIF), d.uren_geschat
					? __("{0} ongevallen met verzuim · {1} uur (geschat uit de contracten)", [w["Ongevallen met verzuim"], format_number(d.uren, null, 0)])
					: __("{0} ongevallen met verzuim · {1} uur", [w["Ongevallen met verzuim"], format_number(d.uren, null, 0)]), w["Ongevallen met verzuim"] ? "red" : null),
			kaart(__("Incidenten"), w.Incidenten, inc || __("Geen meldingen")),
			kaart(__("Werkplekinspecties"), w.Werkplekinspecties, __("{0} punten niet in orde", [d.niet_in_orde])),
			kaart(__("Toolboxen"), w.Toolboxen, w["Toolboxdeelname (%)"] == null ? "" : __("{0}% aanwezig · norm {1} per persoon", [getal(w["Toolboxdeelname (%)"]), getal(d.toolbox_norm)])),
			kaart(__("Certificaten geldig"), w["Certificaten geldig (%)"] == null ? "–" : `${getal(w["Certificaten geldig (%)"])}%`, __("{0} verlopen · {1} binnenkort", [d.certificaten.Verlopen || 0, d.certificaten["Verloopt binnenkort"] || 0]), d.certificaten.Verlopen ? "orange" : null),
			kaart(__("Open maatregelen"), w["Open maatregelen"], __("Uit incidenten, verbeteracties en afwijkingen"), w["Open maatregelen"] ? "orange" : null),
			kaart(__("Afval gescheiden"), w["Afval gescheiden (%)"] == null ? "–" : `${getal(w["Afval gescheiden (%)"])}%`, __("{0} ton afgevoerd", [format_number(d.afval_totaal / 1000, null, 1)])),
			kaart(
				__("RI&E"),
				d.rie ? (d.rie.actueel ? __("Actueel") : __("Herzien")) : __("Ontbreekt"),
				d.rie ? __("{0} · {1} open maatregelen", [frappe.datetime.str_to_user(d.rie.datum), d.rie.open_maatregelen]) : __("Een werkgever met personeel moet een RI&E hebben"),
				d.rie && d.rie.actueel ? "green" : "red",
			),
		];
		const tabel = (titel, kop, rijen, leeg) =>
			`<div class="frappe-card" style="padding:0;overflow:auto"><h4 style="margin:0;padding:12px 16px;border-bottom:1px solid var(--border-color)">${titel}</h4>${
				rijen.length ? `<table class="table" style="margin:0"><thead><tr>${kop.map((k) => `<th>${k}</th>`).join("")}</tr></thead><tbody>${rijen.join("")}</tbody></table>` : `<div class="text-muted" style="padding:16px">${leeg}</div>`
			}</div>`;
		const vlag = (g) => (g == null ? `<span class="indicator-pill gray">${__("Niet gemeten")}</span>` : g ? `<span class="indicator-pill green">${__("Gehaald")}</span>` : `<span class="indicator-pill red">${__("Niet gehaald")}</span>`);
		const doelen = d.doelen.map(
			(o) => `<tr><td><a href="/desk/quality-goal/${encodeURIComponent(o.doel)}">${esc(o.doel)}</a></td><td>${esc(o.objective)}</td><td>${esc(o.meting ? __(o.meting) : "")}</td><td class="text-right">${esc(o.target)}</td><td class="text-right">${getal(o.gemeten)}</td><td>${vlag(o.gehaald)}</td></tr>`,
		);
		const vandaag = frappe.datetime.get_today();
		const maatregelen = d.maatregelen
			.slice(0, 60)
			.map(
				(m) => `<tr><td><a href="/desk/${BRON[m.bron]}/${encodeURIComponent(m.naam)}">${esc(m.naam)}</a><br><small class="text-muted">${esc(m.titel)}</small></td><td>${esc(m.wat)}</td><td>${esc(m.wie || "")}</td>
				<td class="${m.uiterlijk && m.uiterlijk < vandaag ? "text-danger" : ""}">${m.uiterlijk ? frappe.datetime.str_to_user(m.uiterlijk) : ""}</td></tr>`,
			);
		const achter = d.toolbox_achter.slice(0, 40).map((m) => `<tr><td><a href="/desk/employee/${encodeURIComponent(m.medewerker)}">${esc(m.naam || m.medewerker)}</a></td><td class="text-right">${m.bijgewoond}</td></tr>`);
		const verlopen = d.verlopen.map(
			(c) => `<tr><td><a href="/desk/certificaat/${encodeURIComponent(c.name)}">${esc(c.medewerker_naam)}</a></td><td>${esc(c.soort)}</td><td>${frappe.datetime.str_to_user(c.geldig_tot)}</td><td>${esc(__(c.status))}</td></tr>`,
		);
		const certificeringen = d.certificeringen.map(
			(c) => `<tr><td><a href="/desk/bedrijfscertificaat/${encodeURIComponent(c.name)}">${esc(c.norm)}</a><br><small class="text-muted">${esc(c.certificatie_instelling || "")}</small></td><td>${esc(__(c.status))}</td><td>${c.geldig_tot ? frappe.datetime.str_to_user(c.geldig_tot) : ""}</td><td>${c.volgende_audit ? frappe.datetime.str_to_user(c.volgende_audit) : ""}</td></tr>`,
		);
		const afval = d.afval.map((a) => `<tr><td>${esc(__(a.stroom))}</td><td class="text-right">${format_number(a.kg, null, 0)}</td><td>${a.gescheiden ? __("Ja") : __("Nee")}</td></tr>`);
		this.$body.html(`
			${d.aan ? "" : `<div class="frappe-card text-muted" style="padding:12px 16px">${__("Kwaliteit en veiligheid staat op deze omgeving uit (Mogelijkheden).")}</div>`}
			<div style="display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(210px,1fr))">${tegels.join("")}</div>
			${tabel(__("Bedrijfscertificaten"), [__("Norm of schema"), __("Status"), __("Geldig tot"), __("Volgende audit")], certificeringen, __("Dit bedrijf heeft nog geen certificaten vastgelegd."))}
			${tabel(__("Doelstellingen"), [__("Doel"), __("Doelstelling"), __("Meting"), __("Streefwaarde"), __("Gemeten"), ""], doelen, __("Nog geen doelstellingen voor dit bedrijf. Maak een Quality Goal met het bedrijf, het jaar en per doel een meting."))}
			${tabel(__("Open maatregelen"), [__("Bron"), __("Wat"), __("Wie"), __("Uiterlijk")], maatregelen, __("Niets open."))}
			<div style="display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(320px,1fr))">
				${tabel(__("Achter met toolboxen"), [__("Medewerker"), __("Bijgewoond")], achter, __("Iedereen op de bouwplaats haalt de norm."))}
				${tabel(__("Certificaten"), [__("Medewerker"), __("Soort"), __("Geldig tot"), __("Status")], verlopen, __("Alle certificaten zijn geldig."))}
				${tabel(__("Afval"), [__("Afvalstroom"), __("Kg"), __("Gescheiden")], afval, __("Nog geen afvoer in deze periode."))}
			</div>`);
	}
}
