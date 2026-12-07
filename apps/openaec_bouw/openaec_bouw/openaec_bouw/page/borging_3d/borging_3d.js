// Borging in 3D: het model van een borgingsplan, elk bouwdeel gekleurd naar de stand van zijn borgingsmomenten.
// Route: borging-3d/<plan>. Klik op een bouwdeel voor zijn momenten en afwijkingen.

frappe.pages["borging-3d"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Borging in 3D"), single_column: true });
	wrapper.beeld = new Borging3D(page);
};
frappe.pages["borging-3d"].on_page_show = function (wrapper) {
	const plan = frappe.get_route()[1];
	plan && wrapper.beeld.laad(decodeURIComponent(plan));
};

const B3_STATUS = { gepland: __("Gepland"), gedaan: __("Gedaan"), akkoord: __("Akkoord borger"), afgekeurd: __("Afgekeurd"), afwijking: __("Open afwijking") };

class Borging3D {
	constructor(page) {
		this.page = page;
		$(page.body).html(`
			<div style="display:flex;gap:12px;min-height:70vh">
				<div class="b3-beeld" style="flex:1;position:relative;background:#f4f6f8;border-radius:8px;overflow:hidden">
					<div class="b3-legenda" style="position:absolute;left:10px;top:10px;background:#fffd;padding:6px 10px;border-radius:6px;font-size:12px"></div>
				</div>
				<div class="b3-paneel" style="width:320px;font-size:13px"></div>
			</div>`);
		this.$ = (s) => $(page.body).find(s);
	}

	async laad(plan) {
		if (this.plan === plan) return;
		this.plan = plan;
		this.page.set_title(__("Borging in 3D"));
		this.page.clear_actions_menu && this.page.clear_actions_menu();
		this.page.set_secondary_action(__("Borgingsplan"), () => frappe.set_route("Form", "Borgingsplan", plan));
		const r = await frappe.call({ method: "openaec_bouw.borging.borging_3d", args: { plan } });
		const d = r.message;
		this.page.set_title(d.titel || plan);
		if (!d.dingen || !d.dingen.length) return this.$(".b3-paneel").html(`<p>${frappe.utils.escape_html(d.fout || __("Geen vormen in het model"))}</p>`);
		this.$(".b3-legenda").html(Object.entries(d.kleuren).map(([k, c]) => `<div><i style="display:inline-block;width:10px;height:10px;background:${c};margin-right:6px"></i>${B3_STATUS[k]}</div>`).join("") +
			`<div><i style="display:inline-block;width:10px;height:10px;background:#dde2e7;margin-right:6px"></i>${__("Geen borgingsmoment")}</div>`);
		this.$(".b3-paneel").html(`<p class="text-muted">${__("Klik op een bouwdeel.")}</p>`);
		const T = (this.T = this.T || (await import("/assets/openaec_bouw/js/lib/three.module.min.js")));
		this.teken(T, d);
	}

	teken(T, d) {
		const doos = this.$(".b3-beeld")[0];
		if (!this.renderer) {
			this.renderer = new T.WebGLRenderer({ antialias: true });
			this.renderer.setPixelRatio(window.devicePixelRatio);
			this.renderer.setClearColor("#eef1f4");
			doos.appendChild(this.renderer.domElement);
			this.besturing(T, doos);
		}
		this.scene = new T.Scene();
		this.scene.add(new T.AmbientLight(0xffffff, 0.75));
		const zon = new T.DirectionalLight(0xffffff, 0.8);
		zon.position.set(30, 60, 40);
		this.scene.add(zon);
		this.netten = [];
		const groep = new T.Group();
		for (const ding of d.dingen) {
			const g = new T.BufferGeometry();
			const p = new Float32Array(ding.p.length);
			// Van het model (z omhoog) naar het beeld (y omhoog).
			for (let k = 0; k < p.length; k += 3) [p[k], p[k + 1], p[k + 2]] = [ding.p[k], ding.p[k + 2], -ding.p[k + 1]];
			g.setAttribute("position", new T.BufferAttribute(p, 3));
			g.setIndex(ding.i);
			g.computeVertexNormals();
			const stand = d.stand[ding.id];
			const mesh = new T.Mesh(g, new T.MeshLambertMaterial({ color: stand ? stand.kleur : "#dde2e7", side: T.DoubleSide, transparent: !stand, opacity: stand ? 1 : 0.55 }));
			mesh.userData = { ding, stand };
			mesh.add(new T.LineSegments(new T.EdgesGeometry(g, 30), new T.LineBasicMaterial({ color: "#3a3f47", transparent: true, opacity: 0.3 })));
			groep.add(mesh);
			this.netten.push(mesh);
		}
		this.scene.add(groep);
		const kader = new T.Box3().setFromObject(groep);
		this.midden = kader.getCenter(new T.Vector3());
		this.afstand = kader.getSize(new T.Vector3()).length() * 1.2 || 10;
		this.hoek = { a: Math.PI / 4, b: Math.PI / 5 };
		this.camera = new T.PerspectiveCamera(45, 1, 0.1, this.afstand * 20);
		this.maat();
		this.toon();
	}

	besturing(T, doos) {
		let sleep = null, verschoven = false;
		const el = this.renderer.domElement;
		el.addEventListener("pointerdown", (e) => ((sleep = { x: e.clientX, y: e.clientY }), (verschoven = false)));
		el.addEventListener("pointermove", (e) => {
			if (!sleep) return;
			const dx = e.clientX - sleep.x, dy = e.clientY - sleep.y;
			if (Math.abs(dx) + Math.abs(dy) > 3) verschoven = true;
			this.hoek.a -= dx * 0.01;
			this.hoek.b = Math.min(1.5, Math.max(-0.2, this.hoek.b + dy * 0.01));
			sleep = { x: e.clientX, y: e.clientY };
			this.toon();
		});
		el.addEventListener("pointerup", (e) => {
			sleep = null;
			if (!verschoven) this.kies(T, e);
		});
		el.addEventListener("wheel", (e) => {
			e.preventDefault();
			this.afstand *= e.deltaY > 0 ? 1.1 : 0.9;
			this.toon();
		}, { passive: false });
		new ResizeObserver(() => this.camera && (this.maat(), this.toon())).observe(doos);
	}

	maat() {
		const doos = this.$(".b3-beeld")[0];
		const b = doos.clientWidth, h = Math.max(doos.clientHeight, 480);
		this.renderer.setSize(b, h);
		this.camera.aspect = b / h;
		this.camera.updateProjectionMatrix();
	}

	toon() {
		const { a, b } = this.hoek, r = this.afstand;
		this.camera.position.set(this.midden.x + r * Math.cos(b) * Math.sin(a), this.midden.y + r * Math.sin(b), this.midden.z + r * Math.cos(b) * Math.cos(a));
		this.camera.lookAt(this.midden);
		this.renderer.render(this.scene, this.camera);
	}

	kies(T, e) {
		const kader = this.renderer.domElement.getBoundingClientRect();
		const muis = new T.Vector2(((e.clientX - kader.left) / kader.width) * 2 - 1, -((e.clientY - kader.top) / kader.height) * 2 + 1);
		const straal = new T.Raycaster();
		straal.setFromCamera(muis, this.camera);
		const raak = straal.intersectObjects(this.netten, false)[0];
		const esc = frappe.utils.escape_html;
		if (!raak) return;
		const { ding, stand } = raak.object.userData;
		const regel = (doctype, x, tekst) => `<li><a href="/desk/${frappe.router.slug(doctype)}/${encodeURIComponent(x.name)}">${esc(tekst)}</a></li>`;
		this.$(".b3-paneel").html(`<h4>${esc(ding.naam || ding.klasse)}</h4><p class="text-muted">${esc(ding.klasse)} · ${esc(ding.id)}</p>` +
			(stand ? `<p><b>${B3_STATUS[stand.status]}</b></p><h5>${__("Borgingsmomenten")}</h5><ul>${stand.momenten.map((m) => regel("Borgingsmoment", m, `${m.omschrijving}${m.bouwnummer ? " (" + m.bouwnummer + ")" : ""}: ${__(m.status)}`)).join("")}</ul>` +
				(stand.afwijkingen.length ? `<h5>${__("Open afwijkingen")}</h5><ul>${stand.afwijkingen.map((a) => regel("Borgingsafwijking", a, a.omschrijving)).join("")}</ul>` : "")
				: `<p>${__("Geen borgingsmoment bij dit bouwdeel.")}</p>`));
	}
}
