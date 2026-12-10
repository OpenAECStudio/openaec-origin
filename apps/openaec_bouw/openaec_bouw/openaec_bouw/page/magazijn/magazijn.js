// Werkscherm Voorraad en magazijn: per magazijn wat er ligt en wat het waard is, en wat de scanner niet kon boeken.
// Daarnaast drie tabbladen: Bestellen (besteladvies en bestellijst), Tellen (telrondes, teladvies, partijen zonder
// prijs) en Projecten (verbruik tegen budget). Het werk doet openaec_bouw.magazijn.
// De route is magazijn/<magazijn>; terug in de browser werkt dus.

frappe.pages["magazijn"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Voorraad en magazijn"), single_column: true });
	wrapper.magazijn = new Magazijn(page);
};
frappe.pages["magazijn"].on_page_show = function (wrapper) {
	wrapper.magazijn && wrapper.magazijn.laad();
};

class Magazijn {
	constructor(page) {
		this.page = page;
		this.$body = $('<div class="mg"></div>').appendTo(page.body);
		this.tab = "overzicht";
		this.$body.on("click", "[data-tab]", (e) => {
			this.tab = $(e.currentTarget).attr("data-tab");
			this.laad();
		});
		this.$body.on("click", "[data-doe]", (e) => this.doe($(e.currentTarget)));
		this.$body.on("click", "tr[data-magazijn]", (e) => frappe.set_route("magazijn", $(e.currentTarget).attr("data-magazijn")));
		this.$body.on("click", "[data-aanzetten]", () => this.zet_aan());
		this.$body.on("click", "[data-bedrijf]", (e) => {
			const knop = $(e.currentTarget);
			this.zet_bedrijf(knop.attr("data-bedrijf"), knop.attr("data-zet") === "1");
		});
	}

	laad() {
		const gekozen = frappe.get_route()[1] || null;
		return frappe.call({ method: "openaec_bouw.voorraad.overzicht", args: { magazijn: gekozen } }).then((r) => this.teken(r.message, gekozen));
	}

	zet_aan() {
		frappe.confirm(__("De module Voorraad en magazijn aanzetten? Medewerkers met de rol Magazijnmedewerker kunnen dan scannen op /magazijn."), () =>
			frappe
				.call({ method: "openaec_bouw.profiel.zet_module", args: { module: "voorraad", aan: 1 }, freeze: true })
				.then(() => frappe.call({ method: "openaec_bouw.voorraad.overzicht" }))
				// Eén bedrijf op de omgeving: dat houdt dan voorraad bij. Met meer bedrijven kiest de beheerder.
				.then((r) => (r.message.bedrijven.length === 1 && r.message.mag_beheren ? this.zet_bedrijf(r.message.bedrijven[0].naam, true) : this.laad())),
		);
	}

	zet_bedrijf(bedrijf, aan) {
		return frappe.call({ method: "openaec_bouw.voorraad.zet_bedrijf", args: { bedrijf, aan: aan ? 1 : 0 }, freeze: true }).then(() => this.laad());
	}

	knoppen(d) {
		this.page.clear_actions();
		this.page.clear_menu();
		this.page.set_secondary_action(__("Vernieuwen"), () => this.laad(), "refresh");
		this.page.add_menu_item(__("Scanner openen"), () => window.open("/magazijn"));
		this.page.add_menu_item(__("Producten"), () => frappe.set_route("List", "Voorraadproduct"));
		if (d.mag_inrichten) this.page.add_menu_item(__("Standaardvoorraad"), () => frappe.set_route("List", "Standaardvoorraad"));
	}

	teken(d, gekozen) {
		const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
		if (!d.aan) {
			this.page.clear_actions();
			this.$body.html(`
				<div class="mg-uit">
					<h3>${__("Voorraad en magazijn staat uit")}</h3>
					<p>${__("Met deze module bedien je het magazijn op de werf en de container op de bouwplaats met de telefoon: producten met een streepjescode, pakken en terugleggen door te scannen, en een overzicht van wat er ligt en wat het waard is.")}</p>
					${d.mag_aanzetten ? `<button class="btn btn-primary" data-aanzetten>${__("Module aanzetten")}</button>` : `<p class="text-muted">${__("Een beheerder zet de module aan.")}</p>`}
				</div>`);
			return;
		}
		this.knoppen(d);
		if (this.tab !== "overzicht") return this.teken_tab(d);
		const geld = (n) => format_currency(n || 0, d.valuta);
		const getal = (n) => format_number(n || 0, null, 2).replace(/[.,]00$/, "");
		const meer_bedrijven = new Set(d.magazijnen.map((m) => m.bedrijf)).size > 1;
		const totaal = d.magazijnen.reduce((s, m) => s + (m.waarde || 0), 0);
		const magazijnen = d.magazijnen
			.map(
				(m) => `
				<tr data-magazijn="${esc(m.name)}" class="${m.name === gekozen ? "mg-gekozen" : ""}">
					<td>${esc(m.naam)}<small>${esc([m.project && !m.naam.includes(m.projectnaam || m.project) ? m.projectnaam || m.project : "", meer_bedrijven ? m.bedrijf : ""].filter(Boolean).join(" · "))}</small></td>
					<td class="mg-getal">${m.artikelen}${m.negatief ? ` <span class="mg-negatief" title="${__("Artikelen met een negatieve voorraad")}">(${m.negatief} −)</span>` : ""}</td>
					<td class="mg-getal">${geld(m.waarde)}</td>
				</tr>`,
			)
			.join("");
		const regels = (d.regels || [])
			.map(
				(r) => `
				<tr>
					<td><a href="/desk/item/${encodeURIComponent(r.artikel)}">${esc(r.naam || r.artikel)}</a><small>${esc(r.artikel)}</small></td>
					<td class="mg-getal ${r.aantal < 0 ? "mg-negatief" : ""}">${getal(r.aantal)} ${esc(r.eenheid)}</td>
					<td class="mg-getal">${geld(r.prijs)}</td>
					<td class="mg-getal">${geld(r.waarde)}</td>
				</tr>`,
			)
			.join("");
		const wacht = d.wacht
			.map(
				(w) => `
				<tr>
					<td><a href="/desk/stock-entry/${encodeURIComponent(w.name)}">${esc(w.name)}</a><small>${esc(frappe.datetime.str_to_user(w.datum))} · ${esc(w.door)}</small></td>
					<td>${esc(w.wat)}${w.project ? `<small>${esc(w.project)}</small>` : ""}</td>
					<td>${esc(w.melding || __("Nog niet geboekt"))}</td>
				</tr>`,
			)
			.join("");
		const doen_mee = d.bedrijven.filter((b) => b.aan);
		const bedrijven =
			d.bedrijven.length > 1 || !doen_mee.length
				? `<div class="mg-vak"><h4>${__("Welke bedrijven houden voorraad bij")}</h4>
					<table class="mg-tabel"><tbody>${d.bedrijven
						.map(
							(b) => `
						<tr>
							<td>${esc(b.naam)}</td>
							<td>${b.aan ? __("Houdt voorraad bij") : `<span class="text-muted">${__("Geen voorraad")}</span>`}</td>
							<td class="mg-getal">${d.mag_beheren ? `<button class="btn btn-xs btn-default" data-bedrijf="${esc(b.naam)}" data-zet="${b.aan ? 0 : 1}">${b.aan ? __("Uitzetten") : __("Aanzetten")}</button>` : ""}</td>
						</tr>`,
						)
						.join("")}</tbody></table></div>`
				: "";
		this.$body.html(`
			${this.tabs()}
			${!doen_mee.length ? `<div class="mg-melding">${__("Nog geen enkel bedrijf houdt voorraad bij. Zet het hieronder aan voor de bedrijven met een magazijn.")}</div>` : ""}
			${d.niet_ingericht.length ? `<div class="mg-melding">${__("Zonder voorraadrekening valt er niets te boeken: {0}. Zet bij het bedrijf de standaard voorraadrekening.", [esc(d.niet_ingericht.join(", "))])}</div>` : ""}
			<div class="mg-tegels">
				<div class="mg-tegel"><small>${__("Waarde van de voorraad")}</small><strong>${geld(totaal)}</strong></div>
				<div class="mg-tegel"><small>${__("Magazijnen")}</small><strong>${d.magazijnen.length}</strong></div>
				<div class="mg-tegel"><small>${__("Producten met een code")}</small><strong>${d.producten}</strong></div>
				<div class="mg-tegel"><small>${__("Wacht op kantoor")}</small><strong>${d.wacht.length}</strong></div>
			</div>
			${
				d.wacht.length
					? `<div class="mg-vak"><h4>${__("De scanner kon dit niet boeken")}</h4>
						<table class="mg-tabel"><thead><tr><th>${__("Mutatie")}</th><th>${__("Wat")}</th><th>${__("Waarom")}</th></tr></thead><tbody>${wacht}</tbody></table></div>`
					: ""
			}
			<div class="mg-werk">
				<div class="mg-vak">
					<h4>${__("Magazijnen")}</h4>
					${
						d.magazijnen.length
							? `<table class="mg-tabel"><thead><tr><th>${__("Magazijn")}</th><th class="mg-getal">${__("Artikelen")}</th><th class="mg-getal">${__("Waarde")}</th></tr></thead><tbody>${magazijnen}</tbody></table>`
							: `<div class="mg-leeg">${__("Er zijn nog geen magazijnen.")}</div>`
					}
				</div>
				<div class="mg-vak">
					<h4>${gekozen ? esc(gekozen) : __("Kies een magazijn")}${gekozen ? `<a href="/desk/warehouse/${encodeURIComponent(gekozen)}">${__("Openen")}</a>` : ""}</h4>
					${
						!gekozen
							? `<div class="mg-leeg">${__("Klik links op een magazijn om te zien wat er ligt.")}</div>`
							: regels
								? `<table class="mg-tabel"><thead><tr><th>${__("Artikel")}</th><th class="mg-getal">${__("Ligt er")}</th><th class="mg-getal">${__("Prijs")}</th><th class="mg-getal">${__("Waarde")}</th></tr></thead><tbody>${regels}</tbody></table>`
								: `<div class="mg-leeg">${__("In dit magazijn ligt niets.")}</div>`
					}
				</div>
			</div>
			${bedrijven}`);
	}

	tabs() {
		const tab = (naam, tekst) => `<button class="btn btn-sm ${this.tab === naam ? "btn-primary" : "btn-default"}" data-tab="${naam}">${tekst}</button>`;
		return `<div class="mg-tabs">${tab("overzicht", __("Overzicht"))}${tab("bestellen", __("Bestellen"))}${tab("tellen", __("Tellen"))}${tab("projecten", __("Projecten"))}</div>`;
	}

	roep(functie, args) {
		return frappe.call({ method: `openaec_bouw.magazijn.${functie}`, args, freeze: true }).then((r) => r.message);
	}

	teken_tab(d) {
		const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
		const geld = (n) => format_currency(n || 0, d.valuta);
		const getal = (n) => format_number(n || 0, null, 2).replace(/[.,]00$/, "");
		const vak = (titel, inhoud, knop = "") => `<div class="mg-vak"><h4>${titel}${knop}</h4>${inhoud}</div>`;
		const tabel = (koppen, rijen, leeg) =>
			rijen.length ? `<table class="mg-tabel"><thead><tr>${koppen.map((k) => `<th class="${k[1] ? "mg-getal" : ""}">${k[0]}</th>`).join("")}</tr></thead><tbody>${rijen.join("")}</tbody></table>` : `<div class="mg-leeg">${leeg}</div>`;
		const klaar = (html) => this.$body.html(this.tabs() + html);
		if (this.tab === "bestellen") {
			return Promise.all([this.roep("besteladvies"), this.roep("bestellijst")]).then(([advies, lijst]) => {
				this.advies = advies;
				const a = advies.map(
					(r, n) => `<tr>
						<td>${esc(r.naam)}<small>${esc(r.magazijn)}</small></td>
						<td class="mg-getal">${getal(r.ligt)} ${esc(r.eenheid)}<small>${r.onderweg ? __("{0} onderweg", [getal(r.onderweg)]) : ""}${r.aangevraagd ? " · " + __("{0} aangevraagd", [getal(r.aangevraagd)]) : ""}</small></td>
						<td class="mg-getal">${getal(r.per_week)}</td>
						<td class="mg-getal">${getal(r.voorstel)} ${esc(r.eenheid)}<small>${r.product ? esc(`${r.verpakkingen} × ${r.product.productnaam}`) : __("Nog geen product")}</small></td>
						<td>${r.product && r.product.leverancier ? esc(r.product.leverancier) : `<span class="text-muted">${__("Geen leverancier")}</span>`}</td>
						<td class="mg-getal"><button class="btn btn-xs btn-default" data-doe="op-lijst" data-n="${n}">${__("Op de lijst")}</button></td>
					</tr>`,
				);
				const l = lijst.map((g) =>
					vak(
						`${esc(g.leverancier || __("Nog zonder leverancier"))} <small class="text-muted">${esc(g.bedrijf)} · ${geld(g.bedrag)}</small>`,
						tabel(
							[[__("Artikel")], [__("Voor magazijn")], [__("Aantal"), 1], [__("Bedrag"), 1]],
							g.regels.map(
								(r) =>
									`<tr><td><a href="/desk/bestelregel/${encodeURIComponent(r.name)}">${esc(r.artikelnaam || r.artikel)}</a></td><td>${esc(r.magazijn)}</td><td class="mg-getal">${getal(r.aantal)} ${esc(r.eenheid)}</td><td class="mg-getal">${geld(r.bedrag)}</td></tr>`,
							),
							"",
						),
						g.leverancier ? `<button class="btn btn-xs btn-primary" data-doe="verstuur" data-leverancier="${esc(g.leverancier)}" data-bedrijf="${esc(g.bedrijf)}">${__("Inkooporder maken")}</button>` : "",
					),
				);
				klaar(
					vak(
						__("Besteladvies"),
						tabel([[__("Artikel")], [__("Ligt er"), 1], [__("Per week"), 1], [__("Voorstel"), 1], [__("Leverancier")], [""]], a, __("Er hoeft nu niets besteld te worden.")),
						advies.length ? `<button class="btn btn-xs btn-default" data-doe="alles-op-lijst">${__("Alles op de lijst")}</button>` : "",
					) +
						`<h4 class="mg-kop">${__("Bestellijst")}</h4>` +
						(l.length ? l.join("") : `<div class="mg-vak"><div class="mg-leeg">${__("De bestellijst is leeg.")}</div></div>`),
				);
			});
		}
		if (this.tab === "tellen") {
			return Promise.all([frappe.db.get_list("Telronde", { filters: { status: "Open" }, fields: ["name", "magazijn", "omschrijving", "te_tellen", "aantal_geteld", "verschillen"] }), this.roep("teladvies"), this.roep("ongewaardeerd")]).then(([rondes, advies, zonder]) => {
				this.zonder = zonder;
				klaar(
					vak(
						__("Lopende telrondes"),
						tabel(
							[[__("Telronde")], [__("Geteld"), 1], [__("Met een verschil"), 1]],
							rondes.map(
								(t) => `<tr><td><a href="/desk/telronde/${encodeURIComponent(t.name)}">${esc(t.magazijn)}</a><small>${esc(t.omschrijving || t.name)}</small></td><td class="mg-getal">${t.aantal_geteld} / ${t.te_tellen}</td><td class="mg-getal">${t.verschillen}</td></tr>`,
							),
							__("Er loopt geen telronde."),
						),
						`<button class="btn btn-xs btn-primary" data-doe="tel-start">${__("Telronde starten")}</button>`,
					) +
						(zonder.length
							? vak(
									__("Partijen zonder prijs"),
									tabel(
										[[__("Artikel")], [__("Ligt er"), 1], [""]],
										zonder.map(
											(r, n) =>
												`<tr><td>${esc(r.naam || r.artikel)}<small>${esc(r.magazijn)}</small></td><td class="mg-getal">${getal(r.ligt)} ${esc(r.eenheid)}</td><td class="mg-getal"><button class="btn btn-xs btn-default" data-doe="prijs" data-n="${n}">${__("Prijs geven")}</button></td></tr>`,
										),
										"",
									),
								)
							: "") +
						vak(
							__("Teladvies"),
							tabel(
								[[__("Artikel")], [__("Ligt er"), 1], [__("Waarde"), 1], [__("Mutaties in 30 dagen"), 1], [__("Waarom")]],
								advies.map(
									(r) =>
										`<tr><td>${esc(r.naam)}<small>${esc(r.magazijn)}</small></td><td class="mg-getal">${getal(r.ligt)}</td><td class="mg-getal">${geld(r.waarde)}</td><td class="mg-getal">${r.mutaties}</td><td>${esc(r.waarom)}</td></tr>`,
								),
								__("Er ligt niets om te tellen."),
							),
						),
				);
			});
		}
		return this.roep("verbruik").then((projecten) =>
			klaar(
				vak(
					__("Verbruik uit het magazijn per project"),
					tabel(
						[[__("Project")], [__("Verbruikt"), 1], [__("Budget materiaal"), 1], [__("Nog over"), 1], [__("Waaraan")]],
						projecten.map(
							(p) => `<tr>
								<td><a href="/desk/project/${encodeURIComponent(p.project)}">${esc(p.naam || p.project)}</a></td>
								<td class="mg-getal">${geld(p.verbruik)}</td>
								<td class="mg-getal">${p.budget == null ? `<span class="text-muted">${__("Geen stand")}</span>` : geld(p.budget)}</td>
								<td class="mg-getal ${p.over != null && p.over < 0 ? "mg-negatief" : ""}">${p.over == null ? "" : geld(p.over)}</td>
								<td><small>${p.groepen
									.slice(0, 3)
									.map((g) => `${esc(g.groep)} ${geld(g.bedrag)}`)
									.join(" · ")}</small></td>
							</tr>`,
						),
						__("Er is nog niets op een project gepakt."),
					),
				),
			),
		);
	}

	doe(knop) {
		const doe = knop.attr("data-doe");
		const opnieuw = () => this.laad();
		if (doe === "op-lijst") {
			const r = this.advies[+knop.attr("data-n")];
			const p = r.product;
			return this.roep("zet_op_lijst", { artikel: r.artikel, magazijn: r.magazijn, aantal: r.voorstel, product: p ? p.name : null, leverancier: p ? p.leverancier : null, prijs: p ? p.prijs_per_eenheid : null }).then(opnieuw);
		}
		if (doe === "alles-op-lijst") return this.roep("advies_op_lijst").then(opnieuw);
		if (doe === "verstuur") {
			return this.roep("verstuur", { leverancier: knop.attr("data-leverancier"), bedrijf: knop.attr("data-bedrijf") }).then((uit) => {
				frappe.show_alert({ message: __("Inkooporder {0} staat klaar als concept.", [uit.inkooporder]), indicator: "green" });
				frappe.set_route("Form", "Purchase Order", uit.inkooporder);
			});
		}
		if (doe === "tel-start") {
			return frappe.prompt(
				[
					{ fieldname: "magazijn", label: __("Magazijn"), fieldtype: "Link", options: "Warehouse", reqd: 1, description: __("Een groep telt alle magazijnen eronder.") },
					{ fieldname: "omschrijving", label: __("Omschrijving"), fieldtype: "Data" },
				],
				(w) => this.roep("tel_start", w).then((naam) => frappe.set_route("Form", "Telronde", naam)),
				__("Telronde starten"),
				__("Starten"),
			);
		}
		if (doe === "prijs") {
			const r = this.zonder[+knop.attr("data-n")];
			return frappe.prompt(
				[{ fieldname: "prijs", label: __("Prijs per {0}", [r.eenheid]), fieldtype: "Currency", reqd: 1 }],
				(w) => this.roep("geef_prijs", { artikel: r.artikel, magazijn: r.magazijn, prijs: w.prijs }).then(opnieuw),
				r.naam || r.artikel,
				__("Prijs geven"),
			);
		}
	}
}
