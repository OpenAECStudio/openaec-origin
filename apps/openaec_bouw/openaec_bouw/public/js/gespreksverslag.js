// Gespreksverslag: op elk formulier de verslagen die erbij horen, en een verslag inspreken.
// De microfoon wordt in de browser opgenomen en gaat als ruwe PCM (16 bits, mono, 16 kHz) in stukken naar de
// spraakdienst van de SuperCloud (openaec_sso.ai.transcribeer); er gaat niets naar een spraakdienst van de browser.
// De tekst verschijnt terwijl je praat. "Maak verslag" laat het taalmodel er een verslag van maken (openaec_bouw.spraak).
frappe.provide("openaec_bouw.gespreksverslag");

(() => {
	const DOEL = 16000;
	const STUK_SECONDEN = 25; // zo vaak gaat er een stuk naar de spraakdienst; de dienst neemt hoogstens twee minuten
	const instelling = () => (frappe.boot && frappe.boot.xyz_verslag) || { koppelbaar: [], spraak: false };

	// Lineair terugsamplen naar 16 kHz en naar 16-bits gehele getallen (little-endian).
	function naar_pcm16(stukken, bron_samples) {
		const lengte = stukken.reduce((n, s) => n + s.length, 0);
		const bron = new Float32Array(lengte);
		let plek = 0;
		for (const s of stukken) {
			bron.set(s, plek);
			plek += s.length;
		}
		const verhouding = bron_samples / DOEL;
		const uit_lengte = Math.floor(lengte / verhouding);
		const uit = new DataView(new ArrayBuffer(uit_lengte * 2));
		for (let i = 0; i < uit_lengte; i++) {
			const p = i * verhouding;
			const links = Math.floor(p);
			const rechts = Math.min(links + 1, lengte - 1);
			const waarde = Math.max(-1, Math.min(1, bron[links] + (bron[rechts] - bron[links]) * (p - links)));
			uit.setInt16(i * 2, waarde < 0 ? waarde * 0x8000 : waarde * 0x7fff, true);
		}
		return new Uint8Array(uit.buffer);
	}

	function naar_base64(bytes) {
		let tekst = "";
		for (let i = 0; i < bytes.length; i += 0x8000) tekst += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
		return btoa(tekst);
	}

	const kan_opnemen = () => !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.AudioContext);

	// Een opname die elke STUK_SECONDEN een stuk aflevert bij `bij_stuk` (base64 van de PCM), en het laatste bij stoppen.
	async function begin_opname(bij_stuk) {
		const stroom = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } });
		const context = new AudioContext();
		const bron = context.createMediaStreamSource(stroom);
		// ScriptProcessorNode is verouderd, maar werkt overal en vraagt geen los worklet-script.
		const verwerker = context.createScriptProcessor(4096, 1, 1);
		let stukken = [];
		let samples = 0;
		let klaar = false;
		const lever = () => {
			if (!stukken.length) return;
			const pcm = naar_pcm16(stukken, context.sampleRate);
			stukken = [];
			samples = 0;
			if (pcm.length >= DOEL / 5) bij_stuk(naar_base64(pcm)); // korter dan 0,1 s: niets te verstaan
		};
		verwerker.onaudioprocess = (e) => {
			if (klaar) return;
			const kanaal = e.inputBuffer.getChannelData(0);
			stukken.push(new Float32Array(kanaal));
			samples += kanaal.length;
			if (samples >= context.sampleRate * STUK_SECONDEN) lever();
		};
		bron.connect(verwerker);
		verwerker.connect(context.destination);
		return {
			stop() {
				klaar = true;
				lever();
				verwerker.disconnect();
				bron.disconnect();
				stroom.getTracks().forEach((t) => t.stop());
				context.close();
			},
		};
	}

	// Het venster: opnemen, de tekst nalezen, en er een verslag van laten maken.
	openaec_bouw.gespreksverslag.open = function (bij = {}) {
		const spraak = instelling().spraak && kan_opnemen();
		let opname = null;
		let begonnen = 0;
		let klok = 0;
		let wachtrij = Promise.resolve();
		let onderweg = 0;
		const taal = (frappe.boot.lang || "nl").slice(0, 2);
		const d = new frappe.ui.Dialog({
			title: bij.titel ? __("Gespreksverslag bij {0}", [bij.titel]) : __("Gespreksverslag inspreken"),
			size: "large",
			fields: [
				{ fieldname: "opnemen", fieldtype: "HTML" },
				{ fieldname: "tekst", fieldtype: "Text", label: __("Wat er gezegd is"), description: __("De tekst komt hier terwijl je praat. Je kunt hem aanpassen, of zelf typen of plakken.") },
			],
			primary_action_label: __("Maak verslag"),
			primary_action: () => {
				stop();
				// Eerst wat nog onderweg is naar de spraakdienst, dan pas het verslag.
				wachtrij.then(() => {
					const tekst = (d.get_value("tekst") || "").trim();
					if (!tekst) return frappe.show_alert({ message: __("Er is nog niets ingesproken."), indicator: "orange" });
					frappe.call({ method: "openaec_bouw.spraak.maak", args: { tekst, doctype: bij.doctype || null, naam: bij.naam || null }, freeze: true, freeze_message: __("Het verslag wordt gemaakt…") }).then((r) => {
						d.hide();
						if (r.message.melding) frappe.show_alert({ message: r.message.melding, indicator: "orange" }, 10);
						frappe.set_route("Form", "Vergaderverslag", r.message.naam);
					});
				});
			},
		});
		const $vak = d.get_field("opnemen").$wrapper;
		const teken = (melding) => {
			const bezig = !!opname;
			const seconden = bezig ? Math.floor((Date.now() - begonnen) / 1000) : 0;
			const tijd = `${Math.floor(seconden / 60)}:${String(seconden % 60).padStart(2, "0")}`;
			$vak.html(`
				<div style="display:flex;align-items:center;gap:12px;margin-bottom:12px">
					<button type="button" class="btn ${bezig ? "btn-danger" : "btn-primary"}" data-opname ${spraak ? "" : "disabled"}>${bezig ? __("Stop met opnemen") : __("Begin met praten")}</button>
					<span class="text-muted">${
						frappe.utils.escape_html(melding || "") ||
						(!spraak
							? instelling().spraak
								? __("Deze browser geeft geen microfoon. Typ of plak de tekst.")
								: __("Inspreken werkt op de SuperCloud. Typ of plak hier de tekst.")
							: bezig
								? __("Opname loopt: {0}", [tijd]) + (onderweg ? " · " + __("tekst komt eraan…") : "")
								: onderweg
									? __("tekst komt eraan…")
									: __("Praat gewoon: wie je sprak, waarover, wat is afgesproken en wie wat gaat doen."))
					}</span>
				</div>`);
		};
		const erbij = (stuk) => {
			if (!stuk) return;
			const al = (d.get_value("tekst") || "").trim();
			d.set_value("tekst", al ? `${al} ${stuk}` : stuk);
		};
		const stuur = (audio) => {
			onderweg += 1;
			// Na elkaar: de stukken komen in volgorde in de tekst.
			wachtrij = wachtrij.then(() =>
				frappe
					.xcall("openaec_sso.ai.transcribeer", { audio, taal })
					.then((r) => erbij(r && r.tekst))
					.catch(() => teken(__("Een stuk van de opname kon niet worden omgezet naar tekst.")))
					.then(() => {
						onderweg -= 1;
						teken();
					}),
			);
		};
		function stop() {
			if (!opname) return;
			opname.stop();
			opname = null;
			clearInterval(klok);
			teken();
		}
		$vak.on("click", "[data-opname]", () => {
			if (opname) return stop();
			begin_opname(stuur)
				.then((o) => {
					opname = o;
					begonnen = Date.now();
					klok = setInterval(() => teken(), 1000);
					teken();
				})
				.catch(() => teken(__("De microfoon is niet toegestaan. Sta hem toe in de browser, of typ de tekst.")));
		});
		d.onhide = () => stop();
		teken();
		d.show();
		return d;
	};

	// Op het formulier van wat koppelbaar is: de verslagen die erbij horen, en een nieuw verslag inspreken of schrijven.
	$(document).on("form-refresh", (e, frm) => {
		if (!frm || frm.is_new() || !instelling().koppelbaar.includes(frm.doctype)) return;
		const groep = __("Verslagen");
		const bij = { doctype: frm.doctype, naam: frm.doc.name, titel: frm.get_title ? frm.get_title() : frm.doc.name };
		frm.add_custom_button(__("Verslag inspreken"), () => openaec_bouw.gespreksverslag.open(bij), groep);
		frm.add_custom_button(
			__("Verslag schrijven"),
			() => frappe.new_doc("Vergaderverslag", { soort: instelling().soort, linked_doctype: frm.doctype, linked_name: frm.doc.name, ...(frm.doctype === "Project" ? { project: frm.doc.name } : {}) }),
			groep,
		);
		frappe.call({ method: "openaec_bouw.vergaderingen.bij", args: { doctype: frm.doctype, naam: frm.doc.name } }).then((r) => {
			if (frm.doc.name !== bij.naam) return;
			for (const v of r.message || []) {
				frm.add_custom_button(`${frappe.datetime.str_to_user(v.meeting_date)} · ${v.title || v.name}`, () => frappe.set_route("Form", "Vergaderverslag", v.name), groep);
			}
		});
	});
})();
