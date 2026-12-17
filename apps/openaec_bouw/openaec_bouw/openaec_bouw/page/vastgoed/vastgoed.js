// Werkscherm Vastgoed: de kaart van Nederland met de locaties, een locatie met haar gebouwen in 3D tussen de panden
// uit 3D BAG, en een gebouw van binnen: bouwlaag, ruimte, en het ding met zijn kaart uit ERPNext.
// De route is vastgoed/<locatie>/<gebouw>/<bouwlaag, ruimte of element>; terug in de browser werkt dus.

frappe.pages["vastgoed"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Vastgoed"), single_column: true });
	wrapper.vastgoed = new Vastgoed(page);
};
frappe.pages["vastgoed"].on_page_show = function (wrapper) {
	wrapper.vastgoed && wrapper.vastgoed.toon_route();
};

const VG_SCHIL = new Set(["IFCWALL", "IFCWALLSTANDARDCASE", "IFCSLAB", "IFCROOF", "IFCCURTAINWALL", "IFCCOVERING", "IFCPLATE", "IFCBEAM", "IFCCOLUMN", "IFCMEMBER", "IFCWINDOW", "IFCDOOR", "IFCSTAIR", "IFCSTAIRFLIGHT", "IFCRAILING", "IFCFOOTING", "IFCBUILDINGELEMENTPROXY"]);
const VG_LABEL = { "A+++++": "#00703c", "A++++": "#00703c", "A+++": "#00703c", "A++": "#00703c", "A+": "#00703c", A: "#009a44", B: "#4db848", C: "#bfd730", D: "#fff200", E: "#fdb913", F: "#f37021", G: "#ed1c24" };
const VG_CONDITIE = ["#1a9850", "#66bd63", "#d9c84a", "#fdae61", "#f46d43", "#d73027"];
const VG_PALET = ["#4e79a7", "#f28e2b", "#59a14f", "#b07aa1", "#76b7b2", "#edc948", "#e15759", "#9c755f", "#bab0ac", "#ff9da7"];
const VG_GRIJS = "#8a8f98";
const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));

class Vastgoed {
	constructor(page) {
		this.page = page;
		this.thema = "geen";
		this.ruimtekleur = "model";
		this.luchtfoto = true;
		this.uit_elkaar = false;
		$(page.body).html(`
			<div class="vg">
				<div class="vg-pad"></div>
				<div class="vg-werk">
					<div class="vg-beeld">
						<div class="vg-kaart"></div>
						<div class="vg-3d" style="display:none"></div>
						<div class="vg-knoppen"></div>
						<div class="vg-melding" style="display:none"></div>
						<div class="vg-bron"></div>
					</div>
					<div class="vg-zij"></div>
				</div>
			</div>`);
		this.$ = (s) => $(page.body).find(s);
		page.set_secondary_action(__("Vernieuwen"), () => {
			this.gegevens = null;
			this.locatie = null;
			this.toon_route();
		});
	}

	ga(...delen) {
		frappe.set_route("vastgoed", ...delen.filter(Boolean));
	}

	async toon_route() {
		const [, locatie, gebouw, ding] = frappe.get_route();
		const beurt = (this.beurt = (this.beurt || 0) + 1);
		if (!this.gegevens) this.gegevens = (await frappe.call({ method: "openaec_bouw.vastgoed_scherm.kaart" })).message;
		if (beurt !== this.beurt) return;
		const loc = locatie && this.gegevens.locaties.find((l) => l.name === locatie);
		if (!loc) return this.toon_kaart();
		await this.toon_locatie(loc, gebouw, ding, beurt);
	}

	melding(tekst) {
		this.$(".vg-melding").toggle(!!tekst).text(tekst || "");
	}

	pad(delen) {
		this.$(".vg-pad").html(
			delen
				.map((d, i) => (i === delen.length - 1 ? `<span class="vg-hier">${esc(d.naam)}</span>` : `<a data-i="${i}">${esc(d.naam)}</a><span class="vg-pijl">›</span>`))
				.join(""),
		);
		this.$(".vg-pad a").on("click", (e) => this.ga(...delen[+e.currentTarget.dataset.i].route));
	}

	// --- de kaart -----------------------------------------------------------------------------------------------

	async toon_kaart() {
		this.$(".vg-3d").hide();
		this.$(".vg-kaart").show();
		this.melding("");
		this.pad([{ naam: __("Nederland"), route: [] }]);
		this.$(".vg-bron").html(`${__("Kaart")}: © Kadaster (PDOK, BRT)`);
		if (!this.kaart) {
			await frappe.require("leaflet.bundle.js");
			await frappe.require("leaflet.bundle.css");
			this.kaart = L.map(this.$(".vg-kaart")[0], { zoomControl: true, attributionControl: false }).setView([52.2, 5.4], 8);
			this.kaart.zoomControl.setPosition("bottomleft");
			L.tileLayer("https://service.pdok.nl/brt/achtergrondkaart/wmts/v2_0/standaard/EPSG:3857/{z}/{x}/{y}.png", { minZoom: 6, maxZoom: 19 }).addTo(this.kaart);
			this.punten = L.layerGroup().addTo(this.kaart);
			this.eerste_keer = true;
		}
		this.$(".vg-knoppen").html(`
			<select class="vg-thema" title="${__("Kleur de locaties naar")}">
				<option value="geen">${__("Kleur: geen")}</option>
				<option value="energielabel">${__("Kleur: energielabel")}</option>
				<option value="conditie">${__("Kleur: conditie")}</option>
				<option value="eigendom">${__("Kleur: eigendom of huur")}</option>
			</select>
			<label class="vg-werken" style="margin-left:8px;font-weight:400"><input type="checkbox" ${this.toon_werken === false ? "" : "checked"}> ${__("Lopende werken")} (${(this.gegevens.werken || []).length})</label>`);
		this.$(".vg-werken input").on("change", (e) => {
			this.toon_werken = e.target.checked;
			this.teken_punten();
		});
		this.$(".vg-thema").val(this.thema).on("change", (e) => {
			this.thema = e.target.value;
			this.teken_punten();
		});
		this.teken_punten();
		setTimeout(() => this.kaart.invalidateSize(), 50);
	}

	// De kleur van een locatie bij het gekozen thema: het slechtste van haar gebouwen telt.
	themakleur(loc) {
		const g = loc.gebouwen || [];
		if (this.thema === "energielabel") {
			const labels = Object.keys(VG_LABEL);
			const slechtste = g.map((x) => labels.indexOf(x.energielabel)).reduce((a, b) => Math.max(a, b), -1);
			return slechtste < 0 ? [VG_GRIJS, __("geen label")] : [VG_LABEL[labels[slechtste]], labels[slechtste]];
		}
		if (this.thema === "conditie") {
			const n = g.map((x) => parseInt(x.conditie) || 0).reduce((a, b) => Math.max(a, b), 0);
			return n ? [VG_CONDITIE[n - 1], g.find((x) => parseInt(x.conditie) === n).conditie] : [VG_GRIJS, __("geen conditie")];
		}
		if (this.thema === "eigendom") {
			const soort = loc.eigendom || (g[0] || {}).eigendom;
			return soort ? [VG_PALET[["Eigendom", "Huur", "Erfpacht"].indexOf(soort) + 1] || VG_PALET[4], soort] : [VG_GRIJS, __("onbekend")];
		}
		return ["#2e6fd9", ""];
	}

	teken_punten() {
		const locaties = this.gegevens.locaties.filter((l) => l.latitude && l.longitude);
		this.punten.clearLayers();
		const legenda = new Map();
		for (const loc of locaties) {
			const [kleur, tekst] = this.themakleur(loc);
			if (tekst) legenda.set(tekst, kleur);
			L.circleMarker([loc.latitude, loc.longitude], { radius: 8 + Math.min(loc.gebouwen.length, 6), color: "#fff", weight: 2, fillColor: kleur, fillOpacity: 0.95 })
				.bindTooltip(`<b>${esc(loc.name)}</b><br>${esc(loc.plaats || "")} · ${loc.gebouwen.length} ${loc.gebouwen.length === 1 ? __("gebouw") : __("gebouwen")}`)
				.on("click", () => this.ga(loc.name))
				.addTo(this.punten);
		}
		// De lopende werken: een ruit, klikken opent het project.
		if (this.toon_werken !== false) {
			for (const w of this.gegevens.werken || []) {
				L.marker([w.latitude, w.longitude], { icon: L.divIcon({ className: "", html: '<div style="width:11px;height:11px;background:#e8590c;border:2px solid #fff;transform:rotate(45deg);box-shadow:0 0 2px rgba(0,0,0,.5)"></div>', iconSize: [11, 11], iconAnchor: [6, 6] }) })
					.bindTooltip(`<b>${esc(w.titel)}</b><br>${esc([w.straat_huisnummer, w.plaats].filter(Boolean).join(", "))}<br>${esc(w.bedrijf)} · ${Math.round(w.voortgang)}%`)
					.on("click", () => frappe.set_route("Form", "Project", w.project))
					.addTo(this.punten);
			}
		}
		if (this.eerste_keer && locaties.length) {
			this.kaart.fitBounds(L.latLngBounds(locaties.map((l) => [l.latitude, l.longitude])).pad(0.3), { maxZoom: 13 });
			this.eerste_keer = false;
		}
		const gebouwen = this.gegevens.locaties.reduce((n, l) => n + l.gebouwen.length, 0);
		const bvo = this.gegevens.locaties.reduce((n, l) => n + l.gebouwen.reduce((m, g) => m + (g.bvo || 0), 0), 0);
		this.$(".vg-zij").html(`
			<h3>${__("Locaties")}</h3>
			<div class="vg-onder">${this.gegevens.locaties.length} ${__("locaties")} · ${gebouwen} ${__("gebouwen")} · ${format_number(bvo, null, 0)} m² BVO</div>
			${legenda.size ? `<div class="vg-legenda">${[...legenda].map(([t, k]) => `<span><i class="vg-stip" style="background:${k}"></i>${esc(t)}</span>`).join("")}</div>` : ""}
			${
				this.gegevens.locaties.length
					? `<ul class="vg-lijst" style="margin-top:10px">${this.gegevens.locaties
							.map((l, i) => `<li data-i="${i}"><span><i class="vg-stip" style="background:${this.themakleur(l)[0]}"></i>${esc(l.name)}</span><span class="vg-n">${esc(l.plaats || "")}</span></li>`)
							.join("")}</ul>`
					: `<p class="vg-leeg">${__("Er zijn nog geen locaties. Maak een plek aan met soort Locatie, of lees een IFC-model in.")}</p>`
			}
			${this.gegevens.zonder_ligging ? `<p class="vg-leeg" style="margin-top:10px">${__("{0} zonder coördinaten staan niet op de kaart.", [this.gegevens.zonder_ligging])}</p>` : ""}
			<a class="vg-open" href="/desk/location">${__("Alle plekken in ERPNext")}</a>`);
		this.$(".vg-lijst li").on("click", (e) => this.ga(this.gegevens.locaties[+e.currentTarget.dataset.i].name));
	}

	// --- de locatie en het gebouw in 3D -------------------------------------------------------------------------

	async toon_locatie(loc, gebouw, ding, beurt) {
		this.$(".vg-kaart").hide();
		this.$(".vg-3d").show();
		if (!this.beeld) {
			const T = await import("/assets/openaec_bouw/js/lib/three.module.min.js");
			this.beeld = new VastgoedBeeld(T, this.$(".vg-3d")[0], (raak) => this.geklikt(raak));
		}
		if (this.locatie !== loc.name) {
			this.locatie = loc.name;
			this.panden = new Map();
			this.beeld.leeg();
			this.melding(__("Gebouwen laden…"));
			const antwoorden = await Promise.all(loc.gebouwen.map((g) => frappe.call({ method: "openaec_bouw.vastgoed_scherm.gebouw", args: { gebouw: g.name } }).then((r) => r.message)));
			if (beurt !== this.beurt) return (this.locatie = null);
			const x0 = loc.rd_x, y0 = loc.rd_y;
			antwoorden.forEach((a, i) => {
				const pand = { ...a, kaart: loc.gebouwen[i], per_id: new Map(), plek: new Map(a.plekken.map((p) => [p.name, p])) };
				a.plekken.forEach((p) => p.ifc_globalid && pand.per_id.set(p.ifc_globalid, { plek: p }));
				a.elementen.forEach((e) => e.ifc_globalid && pand.per_id.set(e.ifc_globalid, { element: e }));
				this.panden.set(a.gebouw, pand);
				if (a.vorm && a.rd) this.beeld.pand(pand, x0, y0);
			});
			this.beeld.grond(x0, y0, this.luchtfoto);
			this.beeld.pas();
			this.melding("");
			// De omgeving komt erbij als ze er is; het scherm wacht er niet op.
			frappe.call({ method: "openaec_bouw.vastgoed_scherm.omgeving", args: { locatie: loc.name } }).then((r) => {
				if (this.locatie !== loc.name) return;
				this.beeld.omgeving(r.message.panden || []);
				if (r.message.fout) this.melding(r.message.fout);
				this.beeld.stand(this.staat);
			});
		}
		const pand = gebouw && this.panden.get(gebouw);
		if (gebouw && !pand) return this.ga(loc.name);
		// Wat is er gekozen: een bouwlaag, een ruimte of een element.
		let plek = null, element = null;
		if (pand && ding) {
			element = pand.elementen.find((e) => e.name === ding) || null;
			plek = pand.plek.get(element ? element.locatie : ding) || null;
		}
		const ruimte = plek && plek.soort_locatie === "Ruimte" ? plek : null;
		const laag = plek && plek.soort_locatie === "Bouwlaag" ? plek : ruimte ? pand.plek.get(ruimte.parent_location) : null;
		const wissel = !this.staat || this.staat.pand !== pand || this.staat.laag !== laag;
		this.staat = { loc, pand, laag, ruimte, element };
		this.beeld.stand(this.staat, { ruimtekleur: this.ruimtekleur, uit_elkaar: this.uit_elkaar });
		if (wissel) this.beeld.pas();
		this.knoppen();
		this.zijkant();
		const delen = [{ naam: __("Nederland"), route: [] }, { naam: loc.name, route: [loc.name] }];
		if (pand) delen.push({ naam: pand.kaart.korte_naam || pand.gebouw, route: [loc.name, pand.gebouw] });
		if (laag) delen.push({ naam: laag.korte_naam || laag.name, route: [loc.name, pand.gebouw, laag.name] });
		if (ruimte) delen.push({ naam: ruimte.korte_naam || ruimte.name, route: [loc.name, pand.gebouw, ruimte.name] });
		if (element) delen.push({ naam: element.naam, route: [loc.name, pand.gebouw, element.name] });
		this.pad(delen);
		this.$(".vg-bron").html(`${this.luchtfoto ? `${__("Luchtfoto")}: © Kadaster / Het Waterschapshuis (PDOK) · ` : ""}${__("Omgeving")}: 3D BAG (TU Delft)`);
	}

	knoppen() {
		const { pand, laag } = this.staat;
		const lagen = pand ? pand.plekken.filter((p) => p.soort_locatie === "Bouwlaag") : [];
		this.$(".vg-knoppen").html(`
			<label><input type="checkbox" class="vg-foto" ${this.luchtfoto ? "checked" : ""}> ${__("Luchtfoto")}</label>
			${
				pand && pand.vorm
					? `<button class="vg-laag ${laag ? "" : "vg-aan"}" data-n="">${__("Alle bouwlagen")}</button>
						${lagen.map((l) => `<button class="vg-laag ${laag && laag.name === l.name ? "vg-aan" : ""}" data-n="${esc(l.name)}">${esc(l.korte_naam || l.name)}</button>`).join("")}
						${lagen.length > 1 ? `<label><input type="checkbox" class="vg-los" ${this.uit_elkaar ? "checked" : ""}> ${__("Uit elkaar")}</label>` : ""}
						<select class="vg-ruimtekleur">
							<option value="model">${__("Ruimten: kleur uit het model")}</option>
							<option value="functie">${__("Ruimten: naar functie")}</option>
							<option value="temperatuur">${__("Ruimten: naar gewenste temperatuur")}</option>
							<option value="zone">${__("Ruimten: naar zone")}</option>
						</select>`
					: ""
			}`);
		this.$(".vg-foto").on("change", (e) => {
			this.luchtfoto = e.target.checked;
			this.beeld.grond(this.staat.loc.rd_x, this.staat.loc.rd_y, this.luchtfoto);
		});
		this.$(".vg-laag").on("click", (e) => this.ga(this.staat.loc.name, pand.gebouw, e.currentTarget.dataset.n));
		this.$(".vg-los").on("change", (e) => {
			this.uit_elkaar = e.target.checked;
			this.beeld.stand(this.staat, { ruimtekleur: this.ruimtekleur, uit_elkaar: this.uit_elkaar });
			this.beeld.pas();
		});
		this.$(".vg-ruimtekleur").val(this.ruimtekleur).on("change", (e) => {
			this.ruimtekleur = e.target.value;
			this.beeld.stand(this.staat, { ruimtekleur: this.ruimtekleur, uit_elkaar: this.uit_elkaar });
			this.zijkant();
		});
	}

	// Een klik in het 3D-beeld: een gebouw, een ruimte, een ding, of een pand uit de omgeving.
	geklikt(raak) {
		const { loc, pand } = this.staat;
		if (!raak) return;
		if (raak.bag) return this.zijkant(raak.bag);
		if (!pand || raak.pand !== pand) return this.ga(loc.name, raak.pand.gebouw);
		const rij = pand.per_id.get(raak.id);
		if (rij && rij.element) this.ga(loc.name, pand.gebouw, rij.element.name);
		else if (rij && rij.plek) this.ga(loc.name, pand.gebouw, rij.plek.name);
	}

	zijkant(bag) {
		const { loc, pand, laag, ruimte, element } = this.staat;
		const rij = (naam, waarde) => (waarde || waarde === 0 ? `<dt>${esc(naam)}</dt><dd>${esc(waarde)}</dd>` : "");
		const opp = (v) => (v ? `${format_number(v, null, 0)} m²` : "");
		const open = (doctype, naam) => `<a class="vg-open" href="/desk/${frappe.router.slug(doctype)}/${encodeURIComponent(naam)}">${__("Openen in ERPNext")} →</a>`;
		let html;
		if (bag) {
			html = `<h3>${__("Pand uit de omgeving")}</h3><div class="vg-onder">3D BAG</div>
				<dl>${rij(__("BAG-pand"), bag.id.replace("NL.IMBAG.Pand.", ""))}${rij(__("Bouwjaar"), bag.bouwjaar)}</dl>
				<p class="vg-leeg" style="margin-top:10px">${__("Dit pand is niet van jullie: het staat er om te laten zien waar de locatie ligt.")}</p>`;
		} else if (element) {
			html = `<h3>${esc(element.naam)}</h3><div class="vg-onder">${esc(element.soort || "")} · ${esc(element.name)}</div>
				<dl>
					${rij(__("Status"), element.status)}${rij(__("Plek"), (pand.plek.get(element.locatie) || {}).korte_naam || element.locatie)}
					${rij(__("NL/SfB"), element.nlsfb)}${rij(__("Merk"), element.merk)}${rij(__("Type"), element.type_aanduiding)}
					${rij(__("Conditie"), element.conditie)}${rij(__("Garantie tot"), element.garantie_tot && frappe.datetime.str_to_user(element.garantie_tot))}${rij(__("Vervangen in"), element.vervangen_in)}
				</dl>
				${open("Gebouwelement", element.name)}
				<p class="vg-leeg" style="margin-top:12px">${__("Storingen, keuringen en de live waarde van dit ding komen in een volgende stap.")}</p>`;
		} else if (ruimte) {
			const dingen = pand.elementen.filter((e) => e.locatie === ruimte.name);
			html = `<h3>${esc(ruimte.korte_naam || ruimte.name)}</h3><div class="vg-onder">${__("Ruimte")} · ${esc(laag ? laag.korte_naam : "")}</div>
				<dl>
					${rij(__("Functie"), ruimte.ruimtefunctie)}${rij(__("Zone"), ruimte.zone)}${rij(__("NVO"), opp(ruimte.nvo))}${rij(__("Hoogte"), ruimte.hoogte && `${ruimte.hoogte} m`)}
					${rij(__("Bezetting"), ruimte.bezetting)}${rij(__("Gewenste temperatuur"), ruimte.gewenste_temperatuur && `${ruimte.gewenste_temperatuur} °C`)}${rij(__("Conditie"), ruimte.conditie)}
				</dl>
				${open("Location", ruimte.name)}
				<h4>${__("In deze ruimte")} (${dingen.length})</h4>${this.elementlijst(dingen)}`;
		} else if (laag) {
			const ruimten = pand.plekken.filter((p) => p.parent_location === laag.name);
			const dingen = pand.elementen.filter((e) => e.locatie === laag.name);
			html = `<h3>${esc(laag.korte_naam || laag.name)}</h3><div class="vg-onder">${__("Bouwlaag")} · ${esc(pand.kaart.korte_naam || pand.gebouw)}</div>
				<dl>${rij(__("Peil"), laag.peil || laag.peil === 0 ? `${laag.peil} m` : "")}${rij(__("Ruimten"), ruimten.length)}</dl>
				${open("Location", laag.name)}
				<h4>${__("Ruimten")}</h4>
				<ul class="vg-lijst">${ruimten.map((r) => `<li data-ding="${esc(r.name)}"><span><i class="vg-stip" style="background:${this.beeld.ruimtetint(r, this.ruimtekleur) || "transparent"}"></i>${esc(r.korte_naam || r.name)}</span><span class="vg-n">${esc(this.ruimtewaarde(r))}</span></li>`).join("")}</ul>
				${dingen.length ? `<h4>${__("Op deze bouwlaag, buiten een ruimte")} (${dingen.length})</h4>${this.elementlijst(dingen)}` : ""}`;
		} else if (pand) {
			const g = pand.kaart;
			const lagen = pand.plekken.filter((p) => p.soort_locatie === "Bouwlaag");
			const soorten = new Map();
			pand.elementen.forEach((e) => e.status !== "Niet meer in het model" && soorten.set(e.soort || __("Onbekend"), (soorten.get(e.soort || __("Onbekend")) || 0) + 1));
			const v = pand.vorm;
			html = `<h3>${esc(g.korte_naam || g.name)}</h3><div class="vg-onder">${__("Gebouw")} · ${esc([g.straat_huisnummer, g.plaats].filter(Boolean).join(", "))}</div>
				<dl>
					${rij(__("Bouwjaar"), g.bouwjaar)}${rij(__("Gebruiksfunctie"), g.gebruiksfunctie)}${rij(__("Energielabel"), g.energielabel)}
					${rij(__("BVO"), opp(g.bvo))}${rij(__("Eigendom"), g.eigendom)}${rij(__("Conditie"), g.conditie)}${rij(__("Bedrijf"), g.bedrijf)}
				</dl>
				${open("Location", g.name)}
				${
					v
						? ""
						: `<p class="vg-leeg" style="margin-top:10px">${pand.fout ? esc(pand.fout) : __("Bij dit gebouw is nog geen model ingelezen. Open het gebouw in ERPNext en kies IFC inlezen.")}</p>`
				}
				${v && (v.niet_getekend || v.afgebroken) ? `<p class="vg-leeg" style="margin-top:10px">${__("{0} onderdelen van het model konden niet getekend worden: dit is een eenvoudige weergave.", [v.niet_getekend])}</p>` : ""}
				${lagen.length ? `<h4>${__("Bouwlagen")}</h4><ul class="vg-lijst">${lagen.map((l) => `<li data-ding="${esc(l.name)}"><span>${esc(l.korte_naam || l.name)}</span><span class="vg-n">${pand.plekken.filter((p) => p.parent_location === l.name).length} ${__("ruimten")}</span></li>`).join("")}</ul>` : ""}
				${soorten.size ? `<h4>${__("Installaties en inrichting")} (${pand.elementen.length})</h4><ul class="vg-lijst">${[...soorten].sort((a, b) => b[1] - a[1]).map(([s, n]) => `<li class="vg-vast"><span>${esc(s)}</span><span class="vg-n">${n}</span></li>`).join("")}</ul>` : ""}`;
		} else {
			html = `<h3>${esc(loc.name)}</h3><div class="vg-onder">${__("Locatie")} · ${esc([loc.straat_huisnummer, loc.postcode, loc.plaats].filter(Boolean).join(", "))}</div>
				<dl>${rij(__("Eigendom"), loc.eigendom)}${rij(__("Bedrijf"), loc.bedrijf)}${rij(__("Vestiging"), loc.vestiging)}${rij("RD", loc.rd_x && `${Math.round(loc.rd_x)}, ${Math.round(loc.rd_y)}`)}</dl>
				${open("Location", loc.name)}
				<h4>${__("Gebouwen")}</h4>
				<ul class="vg-lijst">${loc.gebouwen.map((g) => `<li data-gebouw="${esc(g.name)}"><span>${esc(g.korte_naam || g.name)}</span><span class="vg-n">${g.elementen} ${__("elementen")}</span></li>`).join("")}</ul>
				<p class="vg-leeg" style="margin-top:12px">${__("Klik op een gebouw om erin te gaan. Slepen draait, het wiel zoomt, met Shift of de rechterknop verschuif je.")}</p>`;
		}
		this.$(".vg-zij").html(html);
		this.$(".vg-zij [data-gebouw]").on("click", (e) => this.ga(loc.name, e.currentTarget.dataset.gebouw));
		this.$(".vg-zij [data-ding]").on("click", (e) => this.ga(loc.name, pand.gebouw, e.currentTarget.dataset.ding));
	}

	elementlijst(dingen) {
		if (!dingen.length) return `<p class="vg-leeg">${__("Niets.")}</p>`;
		return `<ul class="vg-lijst">${dingen.map((e) => `<li data-ding="${esc(e.name)}"><span>${esc(e.naam)}</span><span class="vg-n">${esc(e.merk || "")}</span></li>`).join("")}</ul>`;
	}

	ruimtewaarde(r) {
		if (this.ruimtekleur === "temperatuur") return r.gewenste_temperatuur ? `${r.gewenste_temperatuur} °C` : "";
		if (this.ruimtekleur === "zone") return r.zone || "";
		return r.ruimtefunctie || "";
	}
}

// Het 3D-beeld: de gebouwen van een locatie als netten uit het model, de omgeving als grijze blokken.
// In het beeld is x het oosten, y omhoog en -z het noorden, in meters vanaf de locatie.
class VastgoedBeeld {
	constructor(T, houder, bij_klik) {
		this.T = T;
		this.houder = houder;
		this.renderer = new T.WebGLRenderer({ antialias: true });
		this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
		houder.appendChild(this.renderer.domElement);
		this.scene = new T.Scene();
		this.scene.background = new T.Color("#dfe7ee");
		this.camera = new T.PerspectiveCamera(45, 1, 0.5, 5000);
		this.scene.add(new T.HemisphereLight("#ffffff", "#8d8f94", 1.6));
		const zon = new T.DirectionalLight("#ffffff", 1.4);
		zon.position.set(120, 200, 80);
		this.scene.add(zon);
		this.eigen = new T.Group();
		this.buren = new T.Group();
		this.scene.add(this.eigen, this.buren);
		this.netten = []; // { mesh, pand, ding, basis, schil, ruimte }
		this.doel = new T.Vector3();
		this.afstand = 200;
		this.hoek = -0.6;
		this.helling = 1.0;
		this.functietint = new Map();
		this.bedien(bij_klik);
		new ResizeObserver(() => this.maat()).observe(houder);
		this.maat();
	}

	maat() {
		const b = this.houder.clientWidth, h = this.houder.clientHeight;
		if (!b || !h) return;
		this.renderer.setSize(b, h, false);
		this.camera.aspect = b / h;
		this.camera.updateProjectionMatrix();
		this.teken();
	}

	teken() {
		if (this.wacht) return;
		this.wacht = requestAnimationFrame(() => {
			this.wacht = 0;
			const s = Math.sin(this.helling);
			this.camera.position.set(this.doel.x + this.afstand * s * Math.sin(this.hoek), this.doel.y + this.afstand * Math.cos(this.helling), this.doel.z + this.afstand * s * Math.cos(this.hoek));
			this.camera.lookAt(this.doel);
			this.renderer.render(this.scene, this.camera);
		});
	}

	// Slepen draait, het wiel of knijpen zoomt, Shift of de rechterknop verschuift; een klik zonder slepen kiest.
	bedien(bij_klik) {
		const el = this.renderer.domElement, T = this.T;
		const vingers = new Map();
		let versleept = 0, knijp = 0;
		el.addEventListener("contextmenu", (e) => e.preventDefault());
		el.addEventListener("pointerdown", (e) => {
			el.setPointerCapture(e.pointerId);
			vingers.set(e.pointerId, [e.clientX, e.clientY]);
			versleept = 0;
			knijp = 0;
		});
		el.addEventListener("pointermove", (e) => {
			const vorige = vingers.get(e.pointerId);
			if (!vorige) return;
			const dx = e.clientX - vorige[0], dy = e.clientY - vorige[1];
			vingers.set(e.pointerId, [e.clientX, e.clientY]);
			versleept += Math.abs(dx) + Math.abs(dy);
			if (vingers.size === 2) {
				const [a, b] = [...vingers.values()];
				const nu = Math.hypot(a[0] - b[0], a[1] - b[1]);
				if (knijp) this.afstand = Math.min(Math.max(this.afstand * (knijp / nu), 2), 3000);
				knijp = nu;
			} else if (e.shiftKey || e.buttons & 2) {
				const stap = (this.afstand * 1.1) / el.clientHeight;
				const rechts = new T.Vector3().setFromMatrixColumn(this.camera.matrix, 0);
				const vooruit = new T.Vector3(-Math.sin(this.hoek), 0, -Math.cos(this.hoek));
				this.doel.addScaledVector(rechts, -dx * stap).addScaledVector(vooruit, dy * stap);
			} else {
				this.hoek -= dx * 0.006;
				this.helling = Math.min(Math.max(this.helling - dy * 0.005, 0.05), 1.52);
			}
			this.teken();
		});
		const los = (e) => {
			const was = vingers.size;
			vingers.delete(e.pointerId);
			if (was === 1 && versleept < 6 && e.type === "pointerup") bij_klik(this.raak(e));
		};
		el.addEventListener("pointerup", los);
		el.addEventListener("pointercancel", los);
		el.addEventListener(
			"wheel",
			(e) => {
				e.preventDefault();
				this.afstand = Math.min(Math.max(this.afstand * Math.exp(e.deltaY * 0.0012), 2), 3000);
				this.teken();
			},
			{ passive: false },
		);
	}

	// Wat er onder de aanwijzer ligt. Binnen een gebouw: eerst de ruimte, en in de gekozen ruimte het ding.
	raak(e) {
		const T = this.T, r = this.renderer.domElement.getBoundingClientRect();
		const straal = new T.Raycaster();
		straal.setFromCamera(new T.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), this.camera);
		const s = this.staat_nu || {};
		const eigen = straal.intersectObjects(this.netten.filter((n) => n.mesh.visible).map((n) => n.mesh), false);
		for (const t of eigen) {
			const n = t.object.userData.net;
			if (!s.pand || n.pand !== s.pand) return { pand: n.pand, id: n.ding.id };
			if (n.schil) continue;
			if (n.ruimte && s.ruimte && n.ding.id === s.ruimte.ifc_globalid) continue;
			return { pand: n.pand, id: n.ding.id };
		}
		if (s.pand) return null;
		const bag = straal.intersectObject(this.buren, true)[0];
		if (bag && bag.object.userData.panden) {
			const pand = bag.object.userData.panden.find((p) => bag.faceIndex >= p.van && bag.faceIndex < p.tot);
			return pand ? { bag: pand } : null;
		}
		return null;
	}

	leeg() {
		for (const groep of [this.eigen, this.buren]) {
			groep.traverse((o) => {
				o.geometry && o.geometry.dispose();
				o.material && o.material.dispose();
			});
			groep.clear();
		}
		this.netten = [];
		this.staat_nu = null;
	}

	net(p, i) {
		const T = this.T, g = new T.BufferGeometry();
		// Van het model (x oost, y noord, z omhoog) naar het beeld (x oost, y omhoog, z zuid).
		const punten = new Float32Array(p.length);
		for (let k = 0; k < p.length; k += 3) {
			punten[k] = p[k];
			punten[k + 1] = p[k + 2];
			punten[k + 2] = -p[k + 1];
		}
		g.setAttribute("position", new T.BufferAttribute(punten, 3));
		g.setIndex(i);
		return g.toNonIndexed();
	}

	pand(pand, x0, y0) {
		const T = this.T, groep = new T.Group();
		groep.position.set(pand.rd.x - x0, 0, -(pand.rd.y - y0));
		groep.rotation.y = Math.atan2(pand.rd.as_y, pand.rd.as_x);
		const lagen = pand.vorm.lagen.map((l) => l.id);
		for (const ding of pand.vorm.dingen) {
			const g = this.net(ding.p, ding.i);
			g.computeVertexNormals();
			const doorzicht = ding.doorzicht > 0;
			const stof = new T.MeshLambertMaterial({ color: new T.Color(...ding.kleur), transparent: doorzicht, opacity: 1 - ding.doorzicht, side: T.DoubleSide, depthWrite: !doorzicht });
			const mesh = new T.Mesh(g, stof);
			const net = { mesh, pand, ding, basis: { kleur: stof.color.clone(), dekking: stof.opacity }, schil: VG_SCHIL.has(ding.klasse), ruimte: ding.klasse === "IFCSPACE", laag: Math.max(lagen.indexOf(ding.laag), 0) };
			mesh.userData.net = net;
			mesh.renderOrder = net.ruimte ? 2 : net.schil ? 3 : 1;
			if (!net.ruimte) {
				const rand = new T.LineSegments(new T.EdgesGeometry(g, 30), new T.LineBasicMaterial({ color: "#3a3f47", transparent: true, opacity: 0.35 }));
				rand.raycast = () => {};
				mesh.add(rand);
			}
			groep.add(mesh);
			this.netten.push(net);
		}
		pand.groep = groep;
		this.eigen.add(groep);
	}

	// De panden uit 3D BAG in één net. Een pand waar een eigen gebouw met model staat, blijft weg: dat tekent het model.
	omgeving(panden) {
		const T = this.T;
		const dozen = [];
		this.scene.updateMatrixWorld(true);
		this.eigen.children.forEach((g) => dozen.push(new T.Box3().setFromObject(g).expandByScalar(1)));
		const p = [], i = [], bereik = [];
		for (const pand of panden) {
			let x = 0, y = 0;
			for (let k = 0; k < pand.p.length; k += 3) {
				x += pand.p[k];
				y += pand.p[k + 1];
			}
			const n = pand.p.length / 3, midden = new T.Vector3(x / n, 1, -y / n);
			if (dozen.some((d) => d.min.x <= midden.x && midden.x <= d.max.x && d.min.z <= midden.z && midden.z <= d.max.z)) continue;
			const basis = p.length / 3;
			bereik.push({ id: pand.id, bouwjaar: pand.bouwjaar, van: i.length / 3, tot: (i.length + pand.i.length) / 3 });
			p.push(...pand.p);
			for (const k of pand.i) i.push(basis + k);
		}
		this.buren.clear();
		if (!i.length) return this.teken();
		const g = this.net(p, i);
		g.computeVertexNormals();
		const mesh = new T.Mesh(g, new T.MeshLambertMaterial({ color: "#c9ccd1", transparent: true, opacity: 1, side: T.DoubleSide }));
		mesh.userData.panden = bereik;
		this.buren.add(mesh);
		this.teken();
	}

	// De grond: de luchtfoto van PDOK rond de locatie, of een egaal vlak.
	grond(x0, y0, luchtfoto) {
		const T = this.T, half = 300;
		if (!this.vloer) {
			this.vloer = new T.Mesh(new T.PlaneGeometry(2 * half, 2 * half), new T.MeshBasicMaterial({ color: "#eef1f3" }));
			this.vloer.rotation.x = -Math.PI / 2;
			this.vloer.position.y = -0.35;
			this.vloer.raycast = () => {};
			this.scene.add(this.vloer);
		}
		const stof = this.vloer.material;
		stof.map && stof.map.dispose();
		stof.map = null;
		stof.color.set("#eef1f3");
		stof.needsUpdate = true;
		if (luchtfoto && x0 && y0) {
			const url = `https://service.pdok.nl/hwh/luchtfotorgb/wms/v1_0?SERVICE=WMS&REQUEST=GetMap&VERSION=1.3.0&LAYERS=Actueel_orthoHR&STYLES=&CRS=EPSG:28992&BBOX=${x0 - half},${y0 - half},${x0 + half},${y0 + half}&WIDTH=2048&HEIGHT=2048&FORMAT=image/jpeg`;
			const lader = new T.TextureLoader();
			lader.setCrossOrigin("anonymous");
			lader.load(url, (beeld) => {
				beeld.colorSpace = T.SRGBColorSpace;
				stof.map = beeld;
				stof.color.set("#ffffff");
				stof.needsUpdate = true;
				this.teken();
			});
		}
		this.teken();
	}

	ruimtetint(plek, wijze) {
		if (!plek) return null;
		if (wijze === "temperatuur") {
			if (!plek.gewenste_temperatuur) return "#b8bcc2";
			const t = Math.min(Math.max((plek.gewenste_temperatuur - 14) / 9, 0), 1);
			return `hsl(${Math.round(220 - 220 * t)}, 70%, 55%)`;
		}
		const sleutel = wijze === "functie" ? plek.ruimtefunctie : wijze === "zone" ? plek.zone : null;
		if (wijze === "model") return null;
		if (!sleutel) return "#b8bcc2";
		if (!this.functietint.has(sleutel)) this.functietint.set(sleutel, VG_PALET[this.functietint.size % VG_PALET.length]);
		return this.functietint.get(sleutel);
	}

	// Zet het beeld naar wat er gekozen is: welk gebouw, welke bouwlaag, welke ruimte, welk ding.
	stand(staat, keuze) {
		if (!staat) return;
		this.staat_nu = staat;
		this.keuze = keuze || this.keuze || {};
		const { pand, laag, ruimte, element } = staat;
		const laag_id = laag ? laag.ifc_globalid : null;
		for (const n of this.netten) {
			const stof = n.mesh.material, binnen = pand && n.pand === pand;
			const rij = n.pand.per_id.get(n.ding.id) || {};
			let kleur = n.basis.kleur, dekking = n.basis.dekking, zichtbaar = true;
			if (pand && !binnen) dekking = 0.12;
			if (binnen) {
				if (laag_id && n.ding.laag !== laag_id) zichtbaar = false;
				if (n.schil) dekking = Math.min(dekking, 0.18);
				if (n.ruimte) {
					const tint = this.ruimtetint(rij.plek, this.keuze.ruimtekleur || "model");
					if (tint) kleur = new this.T.Color(tint);
					dekking = ruimte ? (rij.plek === ruimte ? 0.3 : 0.12) : Math.max(dekking, 0.55);
				}
				if (element && rij.element === element) kleur = new this.T.Color("#ff3b6b");
				else if (ruimte && rij.element && rij.element.locatie !== ruimte.name) dekking = 0.15;
			}
			n.mesh.visible = zichtbaar;
			stof.color.copy(kleur);
			stof.opacity = dekking;
			stof.transparent = dekking < 1;
			stof.depthWrite = dekking >= 1;
			stof.emissive.set(element && rij.element === element ? "#7a0020" : "#000000");
			n.mesh.children.forEach((rand) => (rand.material.opacity = dekking < 0.2 ? 0.08 : 0.35));
			n.mesh.position.y = binnen && this.keuze.uit_elkaar && !laag_id ? n.laag * 5 : 0;
			stof.needsUpdate = true;
		}
		const buren = this.buren.children[0];
		if (buren) buren.material.opacity = pand ? 0.15 : 1;
		this.teken();
	}

	// Zet de camera zo dat wat er gekozen is in beeld staat.
	pas() {
		const T = this.T, s = this.staat_nu || {};
		const doos = new T.Box3();
		this.scene.updateMatrixWorld(true);
		const kies = this.netten.filter((n) => n.mesh.visible && (!s.pand || n.pand === s.pand));
		kies.forEach((n) => doos.expandByObject(n.mesh));
		if (doos.isEmpty()) {
			this.doel.set(0, 0, 0);
			this.afstand = 250;
		} else {
			doos.getCenter(this.doel);
			this.afstand = Math.max(doos.getSize(new T.Vector3()).length() * (s.pand ? 1.1 : 1.6), 15);
		}
		this.teken();
	}
}
