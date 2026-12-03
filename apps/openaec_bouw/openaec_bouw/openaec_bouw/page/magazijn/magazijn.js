// Werkscherm Voorraad en magazijn: per magazijn wat er ligt en wat het waard is, en wat de scanner niet kon boeken.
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
}
