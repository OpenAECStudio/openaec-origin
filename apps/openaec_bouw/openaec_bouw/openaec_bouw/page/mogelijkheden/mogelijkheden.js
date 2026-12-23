// Mogelijkheden: de boom van alles wat Origin kan, met per onderdeel of het op deze omgeving aan staat.
// De boom zelf staat in mogelijkheden.json; dit scherm tekent hem en zet modules aan of uit: voor de hele omgeving (de
// groep), of bij één bedrijf.

frappe.pages["mogelijkheden"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Mogelijkheden"), single_column: true });
	wrapper.mogelijkheden = new Mogelijkheden(page);
};
frappe.pages["mogelijkheden"].on_page_show = function (wrapper) {
	wrapper.mogelijkheden && wrapper.mogelijkheden.laad();
};

class Mogelijkheden {
	constructor(page) {
		this.page = page;
		this.toon = "alles";
		this.zoek = "";
		this.bedrijf = "";
		this.dicht = new Set();
		this.$body = $('<div class="mo"></div>').appendTo(page.body);
		this.page.set_secondary_action(__("Vernieuwen"), () => this.laad(), "refresh");
		this.$body.on("input", "[data-zoek]", (e) => {
			this.zoek = $(e.currentTarget).val().trim().toLowerCase();
			this.teken_takken();
		});
		this.$body.on("click", "[data-toon]", (e) => {
			this.toon = $(e.currentTarget).attr("data-toon");
			this.teken();
		});
		this.$body.on("click", "[data-tak]", (e) => {
			const tak = $(e.currentTarget).attr("data-tak");
			this.dicht.has(tak) ? this.dicht.delete(tak) : this.dicht.add(tak);
			this.teken_takken();
		});
		this.$body.on("change", "[data-bedrijf]", (e) => {
			this.bedrijf = $(e.currentTarget).val();
			this.laad();
		});
		// Het soort bedrijf: in één keer uit wat zo'n bedrijf niet gebruikt. Overschrijft een eerdere keuze per onderdeel.
		this.$body.on("change", "[data-soort]", (e) => {
			const soort = $(e.currentTarget).val();
			const bedrijf = this.d.doel;
			if (!soort || !bedrijf) return;
			frappe.confirm(
				__("{0} instellen als {1}? Wat zo'n bedrijf niet gebruikt gaat uit, de rest gaat aan. Wat je eerder per onderdeel koos, wordt overschreven; er gaan geen gegevens weg.", [frappe.utils.escape_html(bedrijf), __(soort)]),
				() =>
					frappe.call({ method: "openaec_bouw.mogelijkheden.kies_bedrijfstype", args: { bedrijf, soort }, freeze: true }).then((r) => {
						frappe.show_alert({ message: __("{0} staat nu ingesteld als {1}: {2} onderdelen uit", [bedrijf, __(soort), (r.message.uit || []).length]), indicator: "green" });
						this.laad();
					}),
				() => this.laad(),
			);
		});
		this.$body.on("click", "[data-pad]", (e) => {
			const knop = $(e.currentTarget);
			this.zet_bij_bedrijf(knop.attr("data-pad"), knop.attr("data-titel"), knop.attr("data-zet") === "1");
		});
		this.$body.on("click", "[data-module]", (e) => {
			const knop = $(e.currentTarget);
			this.zet(knop.attr("data-module"), knop.attr("data-titel"), knop.attr("data-zet") === "1");
		});
	}

	laad() {
		return frappe.call({ method: "openaec_bouw.mogelijkheden.overzicht", args: { bedrijf: this.bedrijf || null } }).then((r) => {
			this.d = r.message;
			this.teken();
		});
	}

	zet(module, titel, aan) {
		const vraag = aan
			? __("{0} aanzetten? De stamgegevens van de module komen erbij; wat er al staat, blijft zoals het is.", [titel])
			: __("{0} uitzetten? Wat de module zette en niemand wijzigde of gebruikt, gaat weg. Gegevens die je zelf invoerde blijven staan.", [titel]);
		frappe.confirm(vraag, () =>
			frappe.call({ method: "openaec_bouw.profiel.zet_module", args: { module, aan: aan ? 1 : 0 }, freeze: true }).then(() => {
				frappe.show_alert({ message: aan ? __("{0} staat aan", [titel]) : __("{0} staat uit", [titel]), indicator: "green" });
				this.laad();
			}),
		);
	}

	// Bij één bedrijf: er gaat niets weg, dus geen vraag vooraf.
	zet_bij_bedrijf(pad, titel, aan) {
		return frappe.call({ method: "openaec_bouw.mogelijkheden.zet_bij_bedrijf", args: { bedrijf: this.bedrijf, pad, aan: aan ? 1 : 0 }, freeze: true }).then(() => {
			frappe.show_alert({
				message: aan ? __("{0} staat aan bij {1}", [titel, this.bedrijf]) : __("{0} staat uit bij {1}", [titel, this.bedrijf]),
				indicator: "green",
			});
			this.laad();
		});
	}

	// Welke standen bij een keuze bovenaan horen.
	past(stand) {
		if (this.toon === "aan") return stand === "aan" || stand === "altijd";
		if (this.toon === "uit") return stand === "uit" || stand === "ontbreekt" || stand === "land";
		if (this.toon === "komt") return stand === "komt";
		return true;
	}

	// Een onderdeel blijft staan als het zelf past, of als er iets onder hangt dat past. Wie op "magazijn" zoekt, ziet
	// ook wat onder het magazijn hangt: `gevonden` geeft de treffer van de ouder door.
	filter(onderdelen, gevonden = false) {
		return onderdelen
			.map((o) => {
				const raak = gevonden || !this.zoek || `${o.titel} ${o.omschrijving || ""}`.toLowerCase().includes(this.zoek);
				const onder = this.filter(o.onderdelen, raak && !!this.zoek);
				return (raak && this.past(o.stand)) || onder.length ? { ...o, onderdelen: onder } : null;
			})
			.filter(Boolean);
	}

	teken() {
		const t = this.d.telling;
		const aan = (t.aan || 0) + (t.altijd || 0);
		const uit = (t.uit || 0) + (t.ontbreekt || 0) + (t.land || 0);
		const keuze = (id, tekst, aantal) =>
			`<button class="mo-keuze${this.toon === id ? " mo-gekozen" : ""}" data-toon="${id}">${tekst} <span>${aantal}</span></button>`;
		const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
		// Met meer dan één bedrijf: de hele groep, of wat één bedrijf aan heeft.
		const kies =
			this.d.bedrijven.length > 1
				? `<select class="form-control mo-bedrijf" data-bedrijf aria-label="${__("Bedrijf")}">
					<option value="">${__("Hele groep")}</option>
					${this.d.bedrijven.map((b) => `<option value="${esc(b)}"${b === this.d.bedrijf ? " selected" : ""}>${esc(b)}</option>`).join("")}
				</select>`
				: "";
		// Het soort bedrijf: bij één gekozen bedrijf, of als de omgeving maar één bedrijf heeft.
		const soort =
			this.d.beheerder && this.d.doel
				? `<select class="form-control mo-bedrijf" data-soort aria-label="${__("Soort bedrijf")}">
					<option value="">${this.d.bedrijfstype ? "" : __("Soort bedrijf kiezen")}</option>
					${this.d.bedrijfstypen.map((s) => `<option value="${esc(s)}"${s === this.d.bedrijfstype ? " selected" : ""}>${esc(__(s))}</option>`).join("")}
				</select>`
				: "";
		const uitleg = this.d.bedrijf
			? __("Wat {0} gebruikt. Zet uit wat dit bedrijf niet nodig heeft; de andere bedrijven houden het, en er gaat niets weg. Een module voor de hele groep aan- of uitzetten doe je bij Hele groep.", [esc(this.d.bedrijf)])
			: __("Alles wat Origin kan, per tak. Wat aan staat gebruik je; wat uit staat zet een beheerder aan; wat nog komt staat erbij, zodat je ziet waar het heen gaat.");
		// De stand per land: Nederland is compleet, een ander land heeft de basis. Zo ziet een bedrijf buiten Nederland
		// waar het staat, in plaats van alleen wat er niet is.
		const landen = (this.d.lokalisatie || [])
			.map((l) => {
				const compleet = l.stand === "compleet";
				const wie = this.d.bedrijf || l.bedrijven.length < 2 ? "" : ` <small>${esc(l.bedrijven.join(", "))}</small>`;
				const tekst = compleet
					? __("Compleet: {0} onderdelen speciaal voor dit land (belasting, rekeningschema, personeel en loon).", [l.eigen])
					: __("Basis: alles wat voor elk land geldt werkt. Wat per land verschilt (belasting, rekeningschema, personeel en loon) is voor dit land nog niet opgezet; daarvoor gebruik je standaard ERPNext.");
				const elders = !compleet && l.elders.length ? `<small>${__("Nog niet voor dit land: {0}", [esc(l.elders.join(", "))])}</small>` : "";
				return `<div class="mo-land mo-land-${compleet ? "compleet" : "basis"}">
					<span class="mo-merk ${compleet ? "mo-aan" : "mo-komt"}">${esc(l.naam)}</span>
					<div><span>${tekst}</span>${wie}${elders}</div>
				</div>`;
			})
			.join("");
		this.$body.html(`
			<p class="mo-uitleg">${uitleg}</p>
			${landen ? `<div class="mo-landen">${landen}</div>` : ""}
			<div class="mo-balk">
				${kies}
				${soort}
				<input type="search" class="form-control mo-zoek" data-zoek placeholder="${__("Zoek een mogelijkheid")}">
				<div class="mo-keuzes">
					${keuze("alles", __("Alles"), aan + uit + (t.komt || 0))}
					${keuze("aan", __("Aan"), aan)}
					${keuze("uit", __("Uit"), uit)}
					${keuze("komt", __("Komt nog"), t.komt || 0)}
				</div>
			</div>
			<div class="mo-takken"></div>`);
		this.$body.find("[data-zoek]").val(this.zoek);
		this.teken_takken();
	}

	teken_takken() {
		const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
		const merk = (o) => {
			if (o.stand === "aan") return `<span class="mo-merk mo-aan">${__("Aan")}</span>`;
			if (o.stand === "altijd") return `<span class="mo-merk mo-aan">${__("Aan")}</span>`;
			if (o.stand === "uit") return `<span class="mo-merk mo-uit">${__("Uit")}</span>`;
			if (o.stand === "ontbreekt") return `<span class="mo-merk mo-uit" title="${__("De app {0} staat niet op deze omgeving", [esc(o.app)])}">${__("Niet op deze omgeving")}</span>`;
			// Een onderdeel van een ander land dan dat van het bedrijf: het geldt hier niet.
			if (o.stand === "land") return `<span class="mo-merk mo-uit" title="${__("Dit onderdeel hoort bij een ander land dan dat van het bedrijf")}">${__("Alleen in {0}", [esc((o.land || []).join(", "))])}</span>`;
			return `<span class="mo-merk mo-komt">${o.gepland ? __("Komt in {0}", [esc(o.gepland)]) : __("Komt nog")}</span>`;
		};
		const knop = (o) => {
			if (!o.module) return "";
			if (o.vereist && o.vereist.length) return `<small class="mo-wacht">${__("Wacht op {0}", [esc(o.vereist.join(", "))])}</small>`;
			if (!o.schakelbaar) return "";
			const aan = o.stand === "aan";
			return `<button class="btn btn-xs ${aan ? "btn-default" : "btn-primary"}" data-module="${esc(o.module)}" data-titel="${esc(o.titel)}" data-zet="${aan ? 0 : 1}">${aan ? __("Uitzetten") : __("Aanzetten")}</button>`;
		};
		// Bij één bedrijf: aan of uit voor dat bedrijf. Wat onder iets hangt dat uit staat, volgt.
		const knop_bedrijf = (o) => {
			if (!o.bedrijf_schakelbaar) return "";
			const aan = o.bij_bedrijf;
			return `<button class="btn btn-xs ${aan ? "btn-default" : "btn-primary"}" data-pad="${esc(o.pad)}" data-titel="${esc(o.titel)}" data-zet="${aan ? 0 : 1}">${aan ? __("Uit bij dit bedrijf") : __("Aan bij dit bedrijf")}</button>`;
		};
		const bedrijven = (o) => {
			if (!o.bedrijven || o.bedrijven.length < 2) return "";
			const aan = o.bedrijven.filter((b) => b.aan);
			return `<small class="mo-bedrijven">${aan.length ? __("Bij {0} van {1} bedrijven: {2}", [aan.length, o.bedrijven.length, esc(aan.map((b) => b.naam).join(", "))]) : __("Nog bij geen enkel bedrijf")}</small>`;
		};
		const rij = (o, diepte) => `
			<li class="mo-rij mo-${o.stand}" style="--diepte:${diepte}">
				<div class="mo-tekst">
					${o.open ? `<a href="${esc(o.open)}">${esc(o.titel)}</a>` : `<strong>${esc(o.titel)}</strong>`}
					${o.land && o.stand !== "land" ? `<span class="mo-merk mo-komt" title="${__("Dit onderdeel is van één land; de rest van de app is voor elk land")}">${esc(o.land.join(", "))}</span>` : ""}
					<small>${esc(o.omschrijving)}</small>
					${bedrijven(o)}
				</div>
				<div class="mo-stand">${knop(o)}${knop_bedrijf(o)}${merk(o)}</div>
			</li>
			${o.onderdelen.map((k) => rij(k, diepte + 1)).join("")}`;
		const takken = this.d.takken
			.map((tak) => ({ ...tak, onderdelen: this.filter(tak.onderdelen) }))
			.filter((tak) => tak.onderdelen.length)
			.map((tak) => {
				const t = tak.telling;
				const aan = (t.aan || 0) + (t.altijd || 0);
				const totaal = aan + (t.uit || 0) + (t.ontbreekt || 0) + (t.komt || 0) + (t.land || 0);
				// Bij zoeken of kiezen staat alles open: je zoekt iets, dus je wilt het zien.
				const dicht = this.dicht.has(tak.id) && !this.zoek && this.toon === "alles";
				return `
					<section class="mo-tak">
						<button class="mo-kop" data-tak="${esc(tak.id)}" aria-expanded="${!dicht}">
							<span class="mo-icoon">${frappe.utils.icon(tak.icoon || "folder", "md")}</span>
							<span class="mo-titel"><strong>${esc(tak.titel)}</strong><small>${esc(tak.omschrijving)}</small></span>
							<span class="mo-teller">${__("{0} van {1} aan", [aan, totaal])}</span>
						</button>
						${dicht ? "" : `<ul class="mo-lijst">${tak.onderdelen.map((o) => rij(o, 0)).join("")}</ul>`}
					</section>`;
			})
			.join("");
		this.$body.find(".mo-takken").html(takken || `<p class="mo-leeg">${__("Niets gevonden.")}</p>`);
	}
}
