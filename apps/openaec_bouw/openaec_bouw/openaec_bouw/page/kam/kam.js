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
		page.add_inner_button(__("Klacht"), () => frappe.new_doc("Non Conformance", { xyz_bedrijf: this.bedrijf.get_value(), xyz_soort: "Klacht" }), __("Nieuw"));
		page.add_inner_button(__("Interne audit"), () => nieuw("Interne Audit"), __("Nieuw"));
		page.add_inner_button(__("TRA of LMRA"), () => nieuw("Taakrisicoanalyse"), __("Nieuw"));
		page.add_inner_button(__("V&G-plan"), () => nieuw("VG Plan"), __("Nieuw"));
		page.add_inner_button(__("CO2-emissie"), () => nieuw("CO2 Emissie"), __("Nieuw"));
		page.add_inner_button(__("Leveranciersbeoordeling"), () => nieuw("Leveranciersbeoordeling"), __("Nieuw"));
		page.add_inner_button(__("Noodoefening"), () => nieuw("Noodoefening"), __("Nieuw"));
		page.add_inner_button(__("Directiebeoordeling"), () =>
			frappe
				.call({ method: "openaec_bouw.kam_systeem.directiebeoordeling", args: { bedrijf: this.bedrijf.get_value(), jaar: (this.tot.get_value() || frappe.datetime.get_today()).slice(0, 4) }, freeze: true })
				.then((r) => frappe.set_route("Form", "Quality Meeting", r.message)),
		);
		page.add_inner_button(__("Contextanalyse"), () => nieuw("Contextanalyse", { jaar: Number(frappe.datetime.get_today().slice(0, 4)) }), __("Nieuw"));
		page.add_inner_button(__("Risico of kans"), () => nieuw("Kwaliteitsrisico"), __("Nieuw"));
		page.add_inner_button(__("Kwaliteitshandboek"), () =>
			window.open(`/api/method/openaec_bouw.iso9001.kwaliteitshandboek_pdf?bedrijf=${encodeURIComponent(this.bedrijf.get_value())}`),
		);
		page.add_inner_button(__("Bedrijfscertificaten"), () => frappe.set_route("List", "Bedrijfscertificaat", { bedrijf: this.bedrijf.get_value() }), __("Openen"));
		page.add_inner_button(__("Procedures"), () => frappe.set_route("Tree", "Quality Procedure"), __("Openen"));
		page.add_inner_button(__("RI&E"), () => frappe.set_route("List", "Risicoinventarisatie", { bedrijf: this.bedrijf.get_value() }), __("Openen"));
		page.add_inner_button(__("Doelstellingen"), () => frappe.set_route("List", "Quality Goal", { xyz_bedrijf: this.bedrijf.get_value() }), __("Openen"));
		page.add_inner_button(__("Beoordelingen"), () => frappe.set_route("List", "Quality Review", { xyz_bedrijf: this.bedrijf.get_value() }), __("Openen"));
		page.add_inner_button(__("Verbeteracties"), () => frappe.set_route("List", "Quality Action", { xyz_bedrijf: this.bedrijf.get_value() }), __("Openen"));
		const lijst = (label, doctype) => page.add_inner_button(label, () => frappe.set_route("List", doctype, { bedrijf: this.bedrijf.get_value() }), __("Openen"));
		lijst(__("Processen"), "Quality Procedure");
		lijst(__("Contextanalyses"), "Contextanalyse");
		lijst(__("Risico's en kansen"), "Kwaliteitsrisico");
		lijst(__("Auditplanning"), "Interne Audit");
		lijst(__("V&G-plannen"), "VG Plan");
		lijst(__("TRA en LMRA"), "Taakrisicoanalyse");
		lijst(__("CO2-footprint"), "CO2 Emissie");
		lijst(__("Leveranciersbeoordelingen"), "Leveranciersbeoordeling");
		lijst(__("Wettelijke eisen"), "Wettelijke Eis");
		lijst(__("Milieuaspecten"), "Milieuaspect");
		lijst(__("Gevaarlijke stoffen"), "Gevaarlijke Stof");
		lijst(__("Noodplannen"), "Noodplan");
		page.add_inner_button(__("Klanttevredenheid"), () => frappe.set_route("List", "Quality Feedback", { xyz_bedrijf: this.bedrijf.get_value() }), __("Openen"));
		this.$body = $('<div class="kam" style="display:grid;gap:16px;padding-top:12px"></div>').appendTo(page.body);
	}

	laad() {
		if (this.bezig) return;
		this.bezig = true;
		return frappe
			.call({ method: "openaec_bouw.kam.overzicht", args: { bedrijf: this.bedrijf.get_value() || null, van: this.van.get_value() || null, tot: this.tot.get_value() || null } })
			.then((r) => {
				this.teken(r.message);
				return this.tekenDekking(r.message.bedrijf);
			})
			.always(() => (this.bezig = false)); // jQuery kent geen finally
	}

	tekenDekking(bedrijf) {
		if (!bedrijf) return;
		return frappe.call({ method: "openaec_bouw.iso9001.dekking", args: { bedrijf } }).then((r) => {
			const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
			const kleur = { Geregeld: "green", Deels: "orange", Open: "red" };
			const rijen = (r.message || []).map(
				(d) => `<tr><td>${esc(d.paragraaf)}</td><td><a href="${esc(d.route)}">${esc(d.titel)}</a></td><td><span class="indicator-pill ${kleur[d.status]}">${esc(__(d.status))}</span></td><td class="text-muted">${esc(d.toelichting)}</td></tr>`,
			);
			const geregeld = (r.message || []).filter((d) => d.status === "Geregeld").length;
			this.$body.append(
				`<div class="frappe-card" style="padding:0;overflow:auto"><h4 style="margin:0;padding:12px 16px;border-bottom:1px solid var(--border-color)">${__("ISO 9001: {0} van {1} paragrafen geregeld", [geregeld, rijen.length])}</h4><table class="table" style="margin:0"><thead><tr><th>§</th><th>${__("Eis")}</th><th>${__("Status")}</th><th>${__("Waar")}</th></tr></thead><tbody>${rijen.join("")}</tbody></table></div>`,
			);
		});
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
			kaart(__("CO2-footprint"), w["CO2-uitstoot (ton)"] == null ? "–" : __("{0} ton", [getal(w["CO2-uitstoot (ton)"])]), __("Scope 1: {0} · scope 2: {1} · scope 3: {2}", [getal(d.co2.scope["1"]), getal(d.co2.scope["2"]), getal(d.co2.scope["3"])])),
			kaart(__("Interne audits"), w["Interne audits"], __("{0} gepland · {1} te laat", [d.audits.filter((a) => a.status === "Gepland").length, d.audits.filter((a) => a.te_laat).length]), d.audits.some((a) => a.te_laat) ? "orange" : null),
			kaart(__("Klanten"), w["Klanttevredenheid (1-5)"] == null ? "–" : getal(w["Klanttevredenheid (1-5)"]), __("{0} beoordelingen · {1} klachten", [d.feedback, w.Klachten]), w.Klachten ? "orange" : null),
			kaart(
				__("Noodplan"),
				d.noodplan ? __("Vastgesteld") : __("Ontbreekt"),
				__("{0} oefeningen · {1} BHV'ers", [w.Noodoefeningen, d.bhvers]),
				d.noodplan ? "green" : "red",
			),
			kaart(__("Gevaarlijke stoffen"), d.stoffen.aantal, __("{0} CMR · {1} zonder actueel blad", [d.stoffen.cmr, d.stoffen.verouderd.length]), d.stoffen.verouderd.length ? "orange" : null),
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
		const audits = d.audits.map(
			(a) => `<tr><td><a href="/desk/interne-audit/${encodeURIComponent(a.name)}">${esc(a.onderwerp)}</a></td><td class="${a.te_laat ? "text-danger" : ""}">${frappe.datetime.str_to_user(a.datum)}</td><td>${esc(__(a.status))}</td><td class="text-right">${a.afwijkingen || 0}</td></tr>`,
		);
		const eisen = d.eisen.map(
			(e) => `<tr><td><a href="/desk/wettelijke-eis/${encodeURIComponent(e.name)}">${esc(e.onderwerp)}</a></td><td>${esc(__(e.thema))}</td><td>${esc(__(e.status))}</td><td>${e.volgende_toets ? frappe.datetime.str_to_user(e.volgende_toets) : ""}</td></tr>`,
		);
		const leveranciers = d.leveranciers.map(
			(l) => `<tr><td><a href="/desk/supplier/${encodeURIComponent(l.leverancier)}">${esc(l.supplier_name)}</a></td><td>${esc(__(l.oordeel))}</td><td class="text-right">${getal(l.cijfer)}</td><td>${frappe.datetime.str_to_user(l.datum)}</td></tr>`,
		);
		const stoffen = d.stoffen.verouderd.map(
			(s) => `<tr><td><a href="/desk/gevaarlijke-stof/${encodeURIComponent(s.name)}">${esc(s.stof)}</a></td><td>${s.vib_datum ? frappe.datetime.str_to_user(s.vib_datum) : __("Geen blad")}</td></tr>`,
		);
		this.$body.html(`
			${d.aan ? "" : `<div class="frappe-card text-muted" style="padding:12px 16px">${__("Kwaliteit en veiligheid staat op deze omgeving uit (Mogelijkheden).")}</div>`}
			<div style="display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(210px,1fr))">${tegels.join("")}</div>
			${tabel(__("Bedrijfscertificaten"), [__("Norm of schema"), __("Status"), __("Geldig tot"), __("Volgende audit")], certificeringen, __("Dit bedrijf heeft nog geen certificaten vastgelegd."))}
			${tabel(__("Doelstellingen"), [__("Doel"), __("Doelstelling"), __("Meting"), __("Streefwaarde"), __("Gemeten"), ""], doelen, __("Nog geen doelstellingen voor dit bedrijf. Maak een Quality Goal met het bedrijf, het jaar en per doel een meting."))}
			${tabel(__("Open maatregelen"), [__("Bron"), __("Wat"), __("Wie"), __("Uiterlijk")], maatregelen, __("Niets open."))}
			<div style="display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(320px,1fr))">
				${tabel(__("Achter met toolboxen"), [__("Medewerker"), __("Bijgewoond")], achter, __("Iedereen op de bouwplaats haalt de norm."))}
				${tabel(__("Certificaten"), [__("Medewerker"), __("Soort"), __("Geldig tot"), __("Status")], verlopen, __("Alle certificaten zijn geldig."))}
				${tabel(__("Auditplanning"), [__("Onderwerp"), __("Datum"), __("Status"), __("Afwijkingen")], audits, __("Nog geen interne audits gepland dit jaar."))}
				${tabel(__("Wettelijke eisen die aandacht vragen"), [__("Onderwerp"), __("Thema"), __("Status"), __("Volgende toets")], eisen, __("Alle eisen in het register zijn getoetst en in orde."))}
				${tabel(__("Leveranciers niet zonder meer goedgekeurd"), [__("Leverancier"), __("Oordeel"), __("Cijfer"), __("Beoordeeld op")], leveranciers, __("Geen leverancier met een voorwaardelijk of afkeurend oordeel."))}
				${tabel(__("Stoffen zonder actueel veiligheidsinformatieblad"), [__("Stof of product"), __("Datum van het blad")], stoffen, __("Van elke stof in gebruik is er een actueel blad."))}
				${tabel(__("Afval"), [__("Afvalstroom"), __("Kg"), __("Gescheiden")], afval, __("Nog geen afvoer in deze periode."))}
			</div>`);
	}
}
