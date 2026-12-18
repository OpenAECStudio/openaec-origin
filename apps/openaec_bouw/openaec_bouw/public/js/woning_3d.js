// De woning van de koper in 3D, als poppenhuis: elke ruimte een vloer met wanden, in de kleuren die de koper koos,
// per verdieping op elkaar. De ruimtes van een gekozen optie (een aanbouw, een dakkapel) staan er vanzelf in: de
// ruimtes komen uit `woning.ruimtes`. Geen model nodig; wat er is, zijn de maten van het woningtype.
//
//   import { toon } from "/assets/openaec_bouw/js/woning_3d.js";
//   const beeld = await toon(houder, ruimtes, inrichting, { kies: (ruimte) => … });
//   beeld.kleur(ruimte, "Vloer", "#c8a27a");
//
// Draaien met slepen, zoomen met het wiel of twee vingers, een ruimte aanwijzen met een klik.

const VERDIEPINGEN = ["Buiten", "Begane grond", "Verdieping", "Zolder"];
const VLOER = 0.08;
const WAND = 0.1;
const TUSSEN = 0.3; // vloerpakket tussen twee verdiepingen
const KLEUR = { vloer: "#e9e6df", wand: "#f7f5f0", buiten: "#cfe3c4", gekozen: "#f0b429" };

export async function toon(houder, ruimtes, inrichting, opties = {}) {
	const T = await import("/assets/openaec_bouw/js/lib/three.module.min.js");
	return new WoningBeeld(T, houder, ruimtes || [], inrichting || {}, opties);
}

class WoningBeeld {
	constructor(T, houder, ruimtes, inrichting, opties) {
		this.T = T;
		this.opties = opties;
		this.houder = houder;
		houder.classList.add("woning-3d");
		this.doek = document.createElement("div");
		this.doek.className = "woning-3d-doek";
		houder.appendChild(this.doek);
		this.renderer = new T.WebGLRenderer({ antialias: true });
		this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
		this.doek.appendChild(this.renderer.domElement);
		this.scene = new T.Scene();
		this.scene.background = new T.Color("#eef1f4");
		this.scene.add(new T.HemisphereLight("#ffffff", "#8d949c", 2.0));
		const zon = new T.DirectionalLight("#ffffff", 1.5);
		zon.position.set(-20, 40, 25);
		this.scene.add(zon);
		this.camera = new T.PerspectiveCamera(40, 1, 0.1, 500);
		this.ruimtes = new Map(); // naam → {groep, vloer, wanden, verdieping}
		this.bouw(ruimtes, inrichting);
		this.knoppen();
		this.bedien();
		new ResizeObserver(() => this.teken()).observe(this.doek);
		this.teken();
	}

	// De hoogte van elke verdieping: de hoogste ruimte eronder plus het vloerpakket.
	peilen(ruimtes) {
		const hoogste = {};
		for (const r of ruimtes) hoogste[r.verdieping] = Math.max(hoogste[r.verdieping] || 0, Number(r.hoogte) || 2.6);
		const peil = { Buiten: 0, "Begane grond": 0 };
		peil.Verdieping = (hoogste["Begane grond"] || 2.6) + TUSSEN;
		peil.Zolder = peil.Verdieping + (hoogste.Verdieping || 2.6) + TUSSEN;
		return peil;
	}

	bouw(ruimtes, inrichting) {
		const T = this.T;
		const peil = this.peilen(ruimtes);
		const doos = new T.Box3();
		for (const r of ruimtes) {
			const b = Number(r.breedte) || 0;
			const d = Number(r.diepte) || 0;
			if (!b || !d) continue;
			const binnen = r.verdieping !== "Buiten";
			const h = binnen ? Number(r.hoogte) || 2.6 : 0;
			const keuze = inrichting[r.ruimte] || {};
			const groep = new T.Group();
			// Van de plattegrond (x oost, y noord) naar het beeld (x oost, y omhoog, z zuid); het midden van de ruimte.
			groep.position.set((Number(r.x) || 0) + b / 2, peil[r.verdieping] || 0, -((Number(r.y) || 0) + d / 2));
			// Een tuin ligt net onder de vloer van het huis, zodat twee vlakken nooit op dezelfde hoogte liggen.
			const vloer = this.blok(b, VLOER, d, binnen ? keuze.Vloer?.kleur || KLEUR.vloer : KLEUR.buiten);
			vloer.position.y = binnen ? VLOER / 2 : -VLOER / 2 - 0.02;
			vloer.userData.ruimte = r.ruimte;
			groep.add(vloer);
			const wanden = [];
			if (binnen) {
				const kleur = keuze.Wand?.kleur || KLEUR.wand;
				// De wanden binnen de ruimte: twee ruimtes naast elkaar krijgen elk een eigen wand, niet twee op dezelfde plek
				// (dat flikkert).
				const x0 = b / 2 - WAND / 2, z0 = d / 2 - WAND / 2;
				for (const [w, dd, x, z] of [[b, WAND, 0, z0], [b, WAND, 0, -z0], [WAND, d - 2 * WAND, x0, 0], [WAND, d - 2 * WAND, -x0, 0]]) {
					const wand = this.blok(w, h, dd, kleur, 0.55);
					wand.position.set(x, VLOER + h / 2, z);
					wand.userData.ruimte = r.ruimte;
					groep.add(wand);
					wanden.push(wand);
				}
			}
			this.scene.add(groep);
			this.ruimtes.set(r.ruimte, { groep, vloer, wanden, verdieping: r.verdieping });
			doos.expandByObject(groep);
		}
		if (doos.isEmpty()) doos.set(new T.Vector3(-3, 0, -3), new T.Vector3(3, 3, 3));
		this.doel = doos.getCenter(new T.Vector3());
		this.afstand = Math.max(doos.getSize(new T.Vector3()).length() * 1.25, 6);
		this.hoek = -0.6;
		this.helling = 0.6;
	}

	blok(b, h, d, kleur, doorzicht = 1) {
		const T = this.T;
		const stof = new T.MeshLambertMaterial({ color: new T.Color(kleur), transparent: doorzicht < 1, opacity: doorzicht, depthWrite: doorzicht === 1 });
		const mesh = new T.Mesh(new T.BoxGeometry(b, h, d), stof);
		const rand = new T.LineSegments(new T.EdgesGeometry(mesh.geometry), new T.LineBasicMaterial({ color: "#3a3f47", transparent: true, opacity: 0.3 }));
		rand.raycast = () => {};
		mesh.add(rand);
		return mesh;
	}

	// Knoppen per verdieping: tot en met die verdieping zichtbaar, zodat je van boven in een lagere verdieping kijkt.
	knoppen() {
		const aanwezig = VERDIEPINGEN.filter((v) => v !== "Buiten" && [...this.ruimtes.values()].some((r) => r.verdieping === v));
		if (aanwezig.length < 2) return;
		const balk = document.createElement("div");
		balk.className = "woning-3d-knoppen";
		const zet = (tot, knop) => {
			balk.querySelectorAll("button").forEach((k) => k.classList.toggle("aan", k === knop));
			const grens = tot ? VERDIEPINGEN.indexOf(tot) : VERDIEPINGEN.length;
			const doos = new this.T.Box3();
			this.ruimtes.forEach((r) => {
				r.groep.visible = VERDIEPINGEN.indexOf(r.verdieping) <= grens;
				if (r.groep.visible) doos.expandByObject(r.groep);
			});
			// Kijk naar wat er nog staat: bij één verdieping naar die verdieping, niet naar het midden van het huis.
			if (!doos.isEmpty()) this.doel = doos.getCenter(new this.T.Vector3());
			this.teken();
		};
		for (const [label, tot] of [[this.opties.alles || "Alles", null], ...aanwezig.map((v) => [this.opties.vertaal?.(v) || v, v])]) {
			const knop = document.createElement("button");
			knop.type = "button";
			knop.textContent = label;
			knop.addEventListener("click", () => zet(tot, knop));
			balk.appendChild(knop);
		}
		balk.firstChild.classList.add("aan");
		this.houder.insertBefore(balk, this.doek);
	}

	bedien() {
		const el = this.renderer.domElement;
		const wijzers = new Map();
		let begin = null;
		let geschoven = false;
		el.addEventListener("pointerdown", (e) => {
			el.setPointerCapture(e.pointerId);
			wijzers.set(e.pointerId, { x: e.clientX, y: e.clientY });
			begin = { x: e.clientX, y: e.clientY };
			geschoven = false;
		});
		el.addEventListener("pointermove", (e) => {
			const vorig = wijzers.get(e.pointerId);
			if (!vorig) return;
			if (wijzers.size === 2) {
				const [a, b] = [...wijzers.values()];
				const oud = Math.hypot(a.x - b.x, a.y - b.y);
				wijzers.set(e.pointerId, { x: e.clientX, y: e.clientY });
				const [c, d] = [...wijzers.values()];
				const nieuw = Math.hypot(c.x - d.x, c.y - d.y);
				if (oud && nieuw) this.zoom(oud / nieuw);
				geschoven = true;
				return;
			}
			this.hoek -= (e.clientX - vorig.x) * 0.008;
			this.helling = Math.min(1.45, Math.max(0.05, this.helling + (e.clientY - vorig.y) * 0.006));
			wijzers.set(e.pointerId, { x: e.clientX, y: e.clientY });
			if (begin && Math.hypot(e.clientX - begin.x, e.clientY - begin.y) > 4) geschoven = true;
			this.teken();
		});
		const los = (e) => {
			wijzers.delete(e.pointerId);
			if (e.type === "pointerup" && !geschoven && wijzers.size === 0) this.klik(e);
		};
		el.addEventListener("pointerup", los);
		el.addEventListener("pointercancel", los);
		el.addEventListener("wheel", (e) => { e.preventDefault(); this.zoom(e.deltaY > 0 ? 1.1 : 0.9); }, { passive: false });
	}

	zoom(factor) {
		this.afstand = Math.min(200, Math.max(2, this.afstand * factor));
		this.teken();
	}

	klik(e) {
		const T = this.T;
		const vak = this.renderer.domElement.getBoundingClientRect();
		const punt = new T.Vector2(((e.clientX - vak.left) / vak.width) * 2 - 1, -((e.clientY - vak.top) / vak.height) * 2 + 1);
		const straal = new T.Raycaster();
		straal.setFromCamera(punt, this.camera);
		const zichtbaar = [];
		this.ruimtes.forEach((r) => { if (r.groep.visible) zichtbaar.push(r.vloer, ...r.wanden); });
		// Een vloer gaat voor een wand: wie in een ruimte klikt, bedoelt die ruimte, niet de wand ervoor.
		const raak = straal.intersectObjects(zichtbaar, false);
		const vloer = raak.find((x) => this.ruimtes.get(x.object.userData.ruimte)?.vloer === x.object);
		const naam = (vloer || raak[0])?.object.userData.ruimte;
		if (!naam) return;
		this.wijs_aan(naam);
		this.opties.kies?.(naam);
	}

	wijs_aan(naam) {
		this.ruimtes.forEach((r, n) => r.vloer.material.emissive?.set(n === naam ? "#5a3d00" : "#000000"));
		this.teken();
	}

	// Na een keuze in het paneel: de nieuwe kleur van een vloer of de wanden.
	kleur(naam, onderdeel, kleur) {
		const r = this.ruimtes.get(naam);
		if (!r) return;
		if (onderdeel === "Vloer") r.vloer.material.color.set(kleur || KLEUR.vloer);
		if (onderdeel === "Wand") r.wanden.forEach((w) => w.material.color.set(kleur || KLEUR.wand));
		this.teken();
	}

	teken() {
		const el = this.doek;
		if (!el.clientWidth) return;
		this.renderer.setSize(el.clientWidth, el.clientHeight, false);
		this.camera.aspect = el.clientWidth / el.clientHeight;
		this.camera.updateProjectionMatrix();
		const r = this.afstand * Math.cos(this.helling);
		this.camera.position.set(this.doel.x + r * Math.sin(this.hoek), this.doel.y + this.afstand * Math.sin(this.helling), this.doel.z + r * Math.cos(this.hoek));
		this.camera.lookAt(this.doel);
		this.renderer.render(this.scene, this.camera);
	}
}
