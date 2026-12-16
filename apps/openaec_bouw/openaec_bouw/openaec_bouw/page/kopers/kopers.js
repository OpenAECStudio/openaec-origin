// Kopersbegeleiding: de bouwnummers van een wijk, en per bouwnummer de optielijst, de eigen wensen van de koper en
// het model van het woningtype. In het model wijs je een onderdeel aan en zeg je hoeveel het verschuift; dat wordt een
// wens, die pas definitief is als de prijs en het akkoord er zijn. Het werk doet openaec_bouw.kopers.
// De route is kopers/<bouwnummer>; zonder bouwnummer staat het overzicht er.

frappe.pages["kopers"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Kopersbegeleiding"), single_column: true });
	wrapper.kopers = new Kopers(page);
};
frappe.pages["kopers"].on_page_show = function (wrapper) {
	wrapper.kopers && wrapper.kopers.laad();
};

class Kopers {
	constructor(page) {
		this.page = page;
		this.$body = $('<div class="kp"></div>').appendTo(page.body);
		this.$body.on("click", "tr[data-bouwnummer]", (e) => frappe.set_route("kopers", $(e.currentTarget).attr("data-bouwnummer")));
		this.$body.on("click", "[data-doe]", (e) => this.doe($(e.currentTarget)));
		this.$body.on("input", "[data-as]", () => this.schuif());
		this.$body.on("change", "[data-kies]", (e) => this.wijs_aan($(e.currentTarget).val() || null));
		this.gekozen = null; // het aangewezen onderdeel in het model
	}

	roep(functie, args) {
		return frappe.call({ method: `openaec_bouw.kopers.${functie}`, args, freeze: true }).then((r) => r.message);
	}

	laad() {
		const bouwnummer = frappe.get_route()[1] || null;
		this.page.clear_actions();
		this.page.set_secondary_action(__("Vernieuwen"), () => this.laad(), "refresh");
		if (!bouwnummer) {
			this.beeld = null;
			return frappe.call({ method: "openaec_bouw.kopers.wijk" }).then((r) => this.teken_wijk(r.message));
		}
		this.page.add_inner_button(__("Alle bouwnummers"), () => frappe.set_route("kopers"));
		return frappe.call({ method: "openaec_bouw.kopers.scherm", args: { bouwnummer } }).then((r) => this.teken(r.message));
	}

	teken_wijk(d) {
		const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
		const geld = (n) => format_currency(n || 0, d.valuta);
		this.page.set_title(__("Kopersbegeleiding"));
		const rijen = d.bouwnummers
			.map(
				(b) => `<tr data-bouwnummer="${esc(b.name)}">
					<td><strong>${esc(b.nummer)}</strong></td><td>${esc(b.type)}</td><td>${esc(b.project_naam || b.project)}</td>
					<td>${esc(b.koper_naam || "")}</td><td>${esc(__(b.status))}</td>
					<td class="kp-getal">${geld(b.totaal)}</td>
					<td class="kp-getal">${b.open_wijzigingen ? `<span class="kp-merk loopt">${__("{0} open", [b.open_wijzigingen])}</span>` : ""}</td>
				</tr>`,
			)
			.join("");
		this.$body.html(
			`<div class="kp-vak">${
				rijen
					? `<table class="kp-tabel"><thead><tr><th>${__("Bouwnummer")}</th><th>${__("Type")}</th><th>${__("Project")}</th><th>${__("Koper")}</th><th>${__("Status")}</th><th class="kp-getal">${__("Totaal")}</th><th></th></tr></thead><tbody>${rijen}</tbody></table>`
					: `<div class="kp-leeg">${__("Er zijn nog geen bouwnummers. Maak bij een project de woningtypen met hun optielijst, en daarna de bouwnummers.")}</div>`
			}</div>`,
		);
	}

	teken(d) {
		this.d = d;
		const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
		const geld = (n) => format_currency(n || 0, d.valuta);
		const b = d.bouwnummer;
		this.page.set_title(__("Bouwnummer {0}", [b.nummer]));
		const merk = (status) => `<span class="kp-merk ${status === "Goedgekeurd" ? "goed" : status === "Afgewezen" ? "fout" : status ? "loopt" : ""}">${esc(__(status === "Goedgekeurd" ? "Definitief" : status))}</span>`;

		// De optielijst, per categorie.
		const per = {};
		for (const o of d.opties) (per[o.categorie] = per[o.categorie] || []).push(o);
		const opties = Object.entries(per)
			.map(
				([categorie, lijst]) =>
					`<h5>${esc(__(categorie))}</h5>` +
					lijst
						.map(
							(o) => `<div class="kp-rij">
								<div><strong>${esc(o.titel)}</strong>${o.code ? ` <span class="text-muted">${esc(o.code)}</span>` : ""}
									<small>${esc(o.omschrijving || "")}${o.keuzegroep ? ` ${__("Eén uit: {0}.", [esc(o.keuzegroep)])}` : ""}${o.sluitingsdatum ? ` ${__("Te kiezen tot en met {0}.", [frappe.datetime.str_to_user(o.sluitingsdatum)])}` : ""}</small></div>
								<div class="kp-rechts"><span>${geld(o.prijs)}</span>${o.status ? merk(o.status) : ""}
									${
										o.status
											? o.status !== "Goedgekeurd" || d.mag_beheren
												? `<button class="btn btn-xs btn-default" data-doe="optie" data-optie="${esc(o.name)}" data-aan="0">${__("Weghalen")}</button>`
												: ""
											: !o.gesloten || d.mag_beheren
												? `<button class="btn btn-xs btn-primary" data-doe="optie" data-optie="${esc(o.name)}" data-aan="1">${__("Kiezen")}</button>`
												: `<small>${__("Gesloten")}</small>`
									}</div>
							</div>`,
						)
						.join(""),
			)
			.join("");

		// De eigen wensen, met wat er nog op wacht.
		const wensen = d.wijzigingen
			.filter((w) => w.soort !== "Kopersoptie")
			.map((w) => {
				const open = w.goedkeuringen.filter((g) => g.status === "Open");
				const knoppen = [];
				if (w.status === "Concept") knoppen.push(`<button class="btn btn-xs btn-primary" data-doe="dien" data-w="${esc(w.name)}">${__("Indienen")}</button>`);
				if (d.mag_beheren && ["Concept", "Wacht op prijs", "In goedkeuring"].includes(w.status)) knoppen.push(`<button class="btn btn-xs btn-default" data-doe="prijs" data-w="${esc(w.name)}">${__("Prijs geven")}</button>`);
				if (w.status === "In goedkeuring") {
					for (const g of open) {
						if (g.wie && g.wie !== d.gebruiker) continue;
						if (!g.wie && !d.mag_beheren && !["Koper", "Kopersbegeleider"].includes(g.partij)) continue;
						knoppen.push(`<button class="btn btn-xs btn-default" data-doe="akkoord" data-w="${esc(w.name)}" data-partij="${esc(g.partij)}">${__("Akkoord {0}", [esc(__(g.partij))])}</button>`);
					}
					knoppen.push(`<button class="btn btn-xs btn-default" data-doe="wijs-af" data-w="${esc(w.name)}">${__("Afwijzen")}</button>`);
				}
				if (["Concept", "Wacht op prijs", "In goedkeuring"].includes(w.status) || (w.status === "Goedgekeurd" && d.mag_beheren)) knoppen.push(`<button class="btn btn-xs btn-default" data-doe="trek-in" data-w="${esc(w.name)}">${__("Intrekken")}</button>`);
				const verschuift = w.element_globalid ? `${esc(w.element_naam || "")}: ${[w.dx, w.dy, w.dz].map((n, i) => (n ? `${"xyz"[i]} ${n > 0 ? "+" : ""}${Math.round(n)} mm` : "")).filter(Boolean).join(", ")}` : "";
				const wacht = w.status === "In goedkeuring" && open.length ? __("Wacht op: {0}", [esc(open.map((g) => __(g.partij)).join(", "))]) : "";
				return `<div class="kp-rij">
					<div><a href="/desk/wijziging/${encodeURIComponent(w.name)}"><strong>${esc(w.titel)}</strong></a>
						<small>${[verschuift, esc(w.omschrijving || ""), wacht].filter(Boolean).join(" · ")}</small>
						${w.element_globalid ? `<a href="#" data-doe="toon" data-id="${esc(w.element_globalid)}"><small>${__("Toon in het model")}</small></a>` : ""}</div>
					<div class="kp-rechts"><span>${w.geprijsd_op ? geld(w.prijs) : `<span class="text-muted">${__("Nog geen prijs")}</span>`}</span>${merk(w.status)}<div class="kp-knoppen">${knoppen.join("")}</div></div>
				</div>`;
			})
			.join("");

		this.$body.html(`
			<div class="kp-tegels">
				<div class="kp-tegel"><small>${esc(d.project_naam || b.project)} · ${__("type {0}", [esc(d.woningtype.typenaam)])}</small><strong>${esc(d.koper_naam || __("Nog geen koper"))}</strong></div>
				<div class="kp-tegel"><small>${__("Koopsom")}</small><strong>${geld(b.koopsom)}</strong></div>
				<div class="kp-tegel"><small>${__("Opties en wensen, definitief")}</small><strong>${geld(b.opties_bedrag + b.wensen_bedrag)}</strong></div>
				<div class="kp-tegel"><small>${__("Totaal")}</small><strong>${geld(b.totaal)}</strong></div>
				<div class="kp-tegel"><small>${__("Nog niet definitief")}</small><strong>${geld(b.in_behandeling)}</strong></div>
			</div>
			<div class="kp-werk">
				<div class="kp">
					<div class="kp-vak"><h4>${__("Optielijst")}</h4>${opties || `<div class="kp-leeg">${__("Dit woningtype heeft nog geen opties.")}</div>`}</div>
					<div class="kp-vak"><h4>${__("Eigen wensen van de koper")}<button class="btn btn-xs btn-default" data-doe="wens">${__("Wens zonder model")}</button></h4>
						${wensen || `<div class="kp-leeg">${__("Nog geen eigen wensen. Wijs rechts in het model aan wat er anders moet.")}</div>`}</div>
				</div>
				<div class="kp-vak">
					<h4>${__("Model van type {0}", [esc(d.woningtype.typenaam)])}<small class="text-muted">${__("Slepen draait, het wiel zoomt, een klik wijst aan")}</small></h4>
					${d.vorm ? `<div class="kp-3d"></div><div class="kp-wijs"></div>` : `<div class="kp-leeg">${esc(d.fout || __("Bij dit woningtype is nog geen model gezet. Zet het IFC-bestand bij het woningtype."))}</div>`}
				</div>
			</div>`);
		this.gekozen = null;
		if (d.vorm) this.toon_model();
	}

	// --- het model -------------------------------------------------------------------------------------------------

	async toon_model() {
		const T = await import("/assets/openaec_bouw/js/lib/three.module.min.js");
		this.beeld = new KopersBeeld(T, this.$body.find(".kp-3d")[0], this.d.vorm, (id) => this.wijs_aan(id));
		this.pas_toe();
		this.teken_wijs();
	}

	// Het model van dit bouwnummer: het moedermodel met de wijzigingen erop. Definitief gewoon, voorstel oranje.
	pas_toe() {
		this.beeld.herstel();
		for (const w of this.d.wijzigingen) {
			if (!w.element_globalid || w.status === "Afgewezen") continue;
			this.beeld.verschuif(w.element_globalid, w.dx, w.dy, w.dz, w.status === "Goedgekeurd" ? null : "#e8850c");
		}
		this.beeld.teken();
	}

	wijs_aan(id) {
		this.gekozen = id ? this.d.vorm.dingen.find((x) => x.id === id) : null;
		this.pas_toe();
		if (this.gekozen) this.beeld.licht_op(id);
		this.teken_wijs();
	}

	naam_van(ding) {
		return ding.naam || this.d.klassen[ding.klasse] || ding.klasse;
	}

	teken_wijs() {
		const esc = (t) => frappe.utils.escape_html(t == null ? "" : String(t));
		const $vak = this.$body.find(".kp-wijs");
		// Kleine onderdelen zijn lastig te raken: ze staan ook in een lijst, zonder de schil van de woning.
		const schil = new Set(["IFCWALL", "IFCWALLSTANDARDCASE", "IFCSLAB", "IFCROOF", "IFCSPACE", "IFCCOVERING", "IFCBEAM", "IFCCOLUMN"]);
		const keuzes = this.d.vorm.dingen
			.filter((x) => !schil.has(x.klasse))
			.map((x) => ({ id: x.id, naam: this.naam_van(x) }))
			.sort((a, b) => a.naam.localeCompare(b.naam, undefined, { numeric: true }));
		const lijst = `<select class="form-control input-sm" data-kies><option value="">${__("Of kies een onderdeel uit de lijst")}</option>${keuzes.map((k) => `<option value="${esc(k.id)}"${this.gekozen && this.gekozen.id === k.id ? " selected" : ""}>${esc(k.naam)}</option>`).join("")}</select>`;
		if (!this.gekozen) return $vak.html(`<span class="text-muted">${__("Klik in het model op wat de koper anders wil, bijvoorbeeld een wandcontactdoos.")}</span>${lijst}`);
		const naam = this.naam_van(this.gekozen);
		$vak.html(`
			${lijst}
			<div><strong>${esc(naam)}</strong> <span class="text-muted">${esc(this.d.klassen[this.gekozen.klasse] || "")}</span></div>
			<div class="kp-assen">
				${["x", "y", "z"].map((as) => `<div><label>${__("Verschuiven {0} (mm)", [as])}</label><input type="number" step="50" class="form-control input-sm" data-as="${as}" value="0"></div>`).join("")}
			</div>
			<div><label>${__("Wat wil de koper")}</label><input type="text" class="form-control input-sm" data-wens-titel value="${esc(__("{0} verplaatsen", [naam]))}"></div>
			<div><button class="btn btn-sm btn-primary" data-doe="leg-vast">${__("Wens vastleggen")}</button> <button class="btn btn-sm btn-default" data-doe="los">${__("Niets aanwijzen")}</button></div>`);
	}

	assen() {
		const waarde = (as) => parseFloat(this.$body.find(`[data-as="${as}"]`).val()) || 0;
		return { dx: waarde("x"), dy: waarde("y"), dz: waarde("z") };
	}

	// Terwijl je de maten intypt, schuift het onderdeel mee: zo zie je wat je vastlegt.
	schuif() {
		if (!this.gekozen || !this.beeld) return;
		const a = this.assen();
		this.pas_toe();
		this.beeld.verschuif(this.gekozen.id, a.dx, a.dy, a.dz, "#e8850c", true);
		this.beeld.licht_op(this.gekozen.id);
		this.beeld.teken();
	}

	doe(knop) {
		const doe = knop.attr("data-doe");
		const b = this.d && this.d.bouwnummer;
		const opnieuw = () => this.laad();
		const w = knop.attr("data-w");
		if (doe === "optie") return this.roep("kies_optie", { bouwnummer: b.name, optie: knop.attr("data-optie"), aan: knop.attr("data-aan") }).then(opnieuw);
		if (doe === "dien") return this.roep("dien_in", { naam: w }).then(opnieuw);
		if (doe === "trek-in") return frappe.confirm(__("Deze wijziging vervalt. Weet je het zeker?"), () => this.roep("trek_in", { naam: w }).then(opnieuw));
		if (doe === "akkoord") return this.roep("keur", { naam: w, akkoord: 1, partij: knop.attr("data-partij") }).then(opnieuw);
		if (doe === "prijs") {
			return frappe.prompt([{ fieldname: "prijs", label: __("Prijs"), fieldtype: "Currency", reqd: 1 }], (v) => this.roep("zet_prijs", { naam: w, prijs: v.prijs }).then(opnieuw), __("Prijs geven"), __("Vastleggen"));
		}
		if (doe === "wijs-af") {
			const rij = this.d.wijzigingen.find((x) => x.name === w);
			const open = rij.goedkeuringen.filter((g) => g.status === "Open" && (!g.wie || g.wie === this.d.gebruiker));
			return frappe.prompt(
				[
					{ fieldname: "partij", label: __("Namens"), fieldtype: "Select", options: open.map((g) => g.partij), default: open[0] && open[0].partij, reqd: 1 },
					{ fieldname: "opmerking", label: __("Waarom"), fieldtype: "Small Text", reqd: 1 },
				],
				(v) => this.roep("keur", { naam: w, akkoord: 0, ...v }).then(opnieuw),
				__("Afwijzen"),
				__("Afwijzen"),
			);
		}
		if (doe === "wens") {
			return frappe.prompt(
				[
					{ fieldname: "titel", label: __("Wat wil de koper"), fieldtype: "Data", reqd: 1 },
					{ fieldname: "omschrijving", label: __("Omschrijving"), fieldtype: "Small Text" },
				],
				(v) => this.roep("wens", { bouwnummer: b.name, ...v }).then(opnieuw),
				__("Wens zonder model"),
				__("Vastleggen"),
			);
		}
		if (doe === "leg-vast") {
			const a = this.assen();
			if (!a.dx && !a.dy && !a.dz) return frappe.show_alert({ message: __("Zeg hoeveel het verschuift."), indicator: "orange" });
			return this.roep("wens", { bouwnummer: b.name, titel: this.$body.find("[data-wens-titel]").val(), element_globalid: this.gekozen.id, element_naam: this.naam_van(this.gekozen), ...a }).then(opnieuw);
		}
		if (doe === "los") return this.wijs_aan(null);
		if (doe === "toon") {
			if (this.beeld) {
				this.wijs_aan(knop.attr("data-id"));
				this.$body.find(".kp-3d")[0].scrollIntoView({ block: "center", behavior: "smooth" });
			}
			return false;
		}
	}
}

// Het model in 3D: de vormen uit het IFC-bestand, draaien en zoomen, en een onderdeel aanwijzen en verschuiven.
class KopersBeeld {
	constructor(T, houder, vorm, bij_klik) {
		this.T = T;
		this.renderer = new T.WebGLRenderer({ antialias: true });
		this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
		houder.appendChild(this.renderer.domElement);
		this.scene = new T.Scene();
		this.scene.background = new T.Color("#eef1f4");
		this.scene.add(new T.HemisphereLight("#ffffff", "#8d949c", 2.2));
		const zon = new T.DirectionalLight("#ffffff", 1.4);
		zon.position.set(30, 60, 20);
		this.scene.add(zon);
		this.camera = new T.PerspectiveCamera(45, 1, 0.1, 2000);
		this.netten = new Map();
		for (const ding of vorm.dingen) {
			if (ding.klasse === "IFCSPACE") continue;
			const g = new T.BufferGeometry();
			// Van het model (x oost, y noord, z omhoog) naar het beeld (x oost, y omhoog, z zuid).
			const punten = new Float32Array(ding.p.length);
			for (let k = 0; k < ding.p.length; k += 3) {
				punten[k] = ding.p[k];
				punten[k + 1] = ding.p[k + 2];
				punten[k + 2] = -ding.p[k + 1];
			}
			g.setAttribute("position", new T.BufferAttribute(punten, 3));
			g.setIndex(ding.i);
			const vlak = g.toNonIndexed();
			vlak.computeVertexNormals();
			const doorzicht = ding.doorzicht > 0;
			const stof = new T.MeshLambertMaterial({ color: new T.Color(...ding.kleur), transparent: doorzicht, opacity: 1 - ding.doorzicht, side: T.DoubleSide, depthWrite: !doorzicht });
			const mesh = new T.Mesh(vlak, stof);
			mesh.userData = { id: ding.id, kleur: stof.color.clone() };
			const rand = new T.LineSegments(new T.EdgesGeometry(vlak, 30), new T.LineBasicMaterial({ color: "#3a3f47", transparent: true, opacity: 0.35 }));
			rand.raycast = () => {};
			mesh.add(rand);
			this.scene.add(mesh);
			this.netten.set(ding.id, mesh);
		}
		const doos = new T.Box3();
		this.netten.forEach((m) => doos.expandByObject(m));
		this.doel = doos.getCenter(new T.Vector3());
		this.afstand = Math.max(doos.getSize(new T.Vector3()).length() * 1.5, 5);
		this.hoek = 0.7;
		this.helling = 0.5;
		this.bedien(bij_klik);
		new ResizeObserver(() => this.teken()).observe(houder);
		this.teken();
	}

	teken() {
		const el = this.renderer.domElement.parentElement;
		if (!el || !el.clientWidth) return;
		this.renderer.setSize(el.clientWidth, el.clientHeight, false);
		this.camera.aspect = el.clientWidth / el.clientHeight;
		this.camera.updateProjectionMatrix();
		const r = this.afstand * Math.cos(this.helling);
		this.camera.position.set(this.doel.x + r * Math.sin(this.hoek), this.doel.y + this.afstand * Math.sin(this.helling), this.doel.z + r * Math.cos(this.hoek));
		this.camera.lookAt(this.doel);
		this.renderer.render(this.scene, this.camera);
	}

	herstel() {
		this.netten.forEach((m) => {
			m.position.set(0, 0, 0);
			m.material.color.copy(m.userData.kleur);
			m.material.emissive && m.material.emissive.set("#000000");
		});
	}

	// Verschuif een onderdeel (millimeters, in de assen van het model); `erbij` telt op bij wat er al op staat.
	verschuif(id, dx, dy, dz, kleur, erbij) {
		const m = this.netten.get(id);
		if (!m) return;
		const stap = new this.T.Vector3((dx || 0) / 1000, (dz || 0) / 1000, -(dy || 0) / 1000);
		erbij ? m.position.add(stap) : m.position.copy(stap);
		if (kleur) m.material.color.set(kleur);
	}

	licht_op(id) {
		const m = this.netten.get(id);
		if (m && m.material.emissive) m.material.emissive.set("#7a3d00");
	}

	bedien(bij_klik) {
		const el = this.renderer.domElement, T = this.T;
		let vorige = null, versleept = 0;
		el.addEventListener("contextmenu", (e) => e.preventDefault());
		el.addEventListener("pointerdown", (e) => {
			el.setPointerCapture(e.pointerId);
			vorige = [e.clientX, e.clientY];
			versleept = 0;
		});
		el.addEventListener("pointermove", (e) => {
			if (!vorige) return;
			const dx = e.clientX - vorige[0], dy = e.clientY - vorige[1];
			vorige = [e.clientX, e.clientY];
			versleept += Math.abs(dx) + Math.abs(dy);
			if (e.shiftKey || e.buttons & 2) {
				const stap = this.afstand / el.clientHeight;
				const rechts = new T.Vector3().setFromMatrixColumn(this.camera.matrix, 0);
				this.doel.addScaledVector(rechts, -dx * stap);
				this.doel.y += dy * stap;
			} else {
				this.hoek -= dx * 0.006;
				this.helling = Math.min(Math.max(this.helling + dy * 0.005, -0.2), 1.52);
			}
			this.teken();
		});
		el.addEventListener("pointerup", (e) => {
			vorige = null;
			if (versleept >= 6) return;
			const r = el.getBoundingClientRect();
			const straal = new T.Raycaster();
			straal.setFromCamera(new T.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), this.camera);
			const raak = straal.intersectObjects([...this.netten.values()], false);
			// Door glas en door de doorzichtige gevel heen: het eerste dat niet doorzichtig is, anders het eerste.
			const vast = raak.find((t) => !t.object.material.transparent) || raak[0];
			bij_klik(vast ? vast.object.userData.id : null);
		});
		el.addEventListener(
			"wheel",
			(e) => {
				e.preventDefault();
				this.afstand = Math.min(Math.max(this.afstand * Math.exp(e.deltaY * 0.0012), 1), 1500);
				this.teken();
			},
			{ passive: false },
		);
	}
}
