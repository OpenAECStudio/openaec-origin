// De scanner (/magazijn): pakken, terugleggen, aanvragen, een levering aannemen, tellen en verplaatsen door de
// streepjescode te scannen. Het werk doen openaec_bouw.voorraad en openaec_bouw.magazijn; hier staat alleen het scherm.
// Zonder bereik bewaart de telefoon wat er gepakt, teruggelegd of geteld is en stuurt het later. Geen bibliotheek behalve ZXing, en die alleen waar de browser zelf geen codes leest
// (Safari op de iPhone).
(function () {
	"use strict";

	const API = "/api/method/openaec_bouw.";
	const ZXING = "/assets/openaec_bouw/js/lib/zxing.min.js";
	const SOORTEN = ["ean_13", "ean_8", "upc_a", "upc_e", "code_128", "code_39", "itf", "qr_code"];
	const wortel = document.getElementById("magazijn");
	const esc = (t) => String(t == null ? "" : t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
	const getal = (n) => new Intl.NumberFormat("nl-NL", { maximumFractionDigits: 3 }).format(n);

	const stand = {
		begin: null,
		wijze: "pak", // pak, terug, aanvraag, levering, tel of verplaats
		terug: false,
		naar: "", // verplaatsen: het magazijn waar het heen gaat
		erbij: false, // tellen: komt bij wat al geteld is
		levering: null, // de open bestellingen bij de laatste code
		wacht: [], // wat zonder bereik is bewaard
		magazijn: "",
		project: "",
		gevonden: null, // wat bij de laatste code hoort
		onbekend: null, // een code die niet bekend is
		aantal: 1,
		los: false,
		bezig: false,
		melding: null,
		zojuist: [],
		camera: false, // de camera loopt
		wil_camera: false, // de gebruiker heeft hem aangezet: terug in het scanbeeld gaat hij weer aan
	};

	// De teksten staan hier in het Nederlands; de pagina geeft de vertaling mee in de taal van de gebruiker
	// (`www/magazijn.py`). `{0}` is een invulplek.
	const vertaling = window.magazijn_teksten || {};
	const t = (tekst, ...waarden) => (vertaling[tekst] || tekst).replace(/\{(\d)\}/g, (_, n) => waarden[+n]);

	// Onthouden per telefoon: waar je staat en voor welk project je pakt.
	const onthoud = {
		lees(sleutel) {
			try {
				return localStorage.getItem("magazijn." + sleutel) || "";
			} catch {
				return "";
			}
		},
		zet(sleutel, waarde) {
			try {
				localStorage.setItem("magazijn." + sleutel, waarde || "");
			} catch {
				/* privévenster: dan onthouden we het niet */
			}
		},
	};

	async function roep(functie, gegevens, schrijven) {
		const opties = { headers: { Accept: "application/json", "X-Frappe-CSRF-Token": window.magazijn_csrf }, credentials: "same-origin" };
		let url = API + (functie.includes(".") ? functie : "voorraad." + functie);
		if (schrijven) {
			opties.method = "POST";
			opties.headers["Content-Type"] = "application/json";
			opties.body = JSON.stringify(gegevens || {});
		} else if (gegevens) {
			url += "?" + new URLSearchParams(gegevens).toString();
		}
		let antwoord;
		try {
			antwoord = await fetch(url, opties);
		} catch {
			const fout = new Error(t("Geen verbinding. Probeer het opnieuw als je weer bereik hebt."));
			fout.geen_bereik = true;
			throw fout;
		}
		const tekst = await antwoord.text();
		let inhoud = {};
		try {
			inhoud = JSON.parse(tekst);
		} catch {
			/* geen JSON: de status zegt genoeg */
		}
		if (antwoord.status === 401 || antwoord.status === 403) {
			if (inhoud.session_expired) location.href = "/login?redirect-to=/magazijn";
		}
		if (!antwoord.ok) throw new Error(foutmelding(inhoud) || t("Het lukte niet ({0}).", antwoord.status));
		return inhoud.message;
	}

	function foutmelding(inhoud) {
		try {
			const berichten = JSON.parse(inhoud._server_messages || "[]").map((b) => JSON.parse(b).message);
			if (berichten.length) return berichten.join(" ").replace(/<[^>]+>/g, "");
		} catch {
			/* valt terug op de uitzondering */
		}
		return inhoud.exception ? String(inhoud.exception).split(":").slice(1).join(":").trim() : "";
	}

	// --- zonder bereik ------------------------------------------------------------------------------------------

	// Wat zonder bereik is gedaan, staat op de telefoon tot het verstuurd is.
	function bewaar_wacht() {
		onthoud.zet("wacht", JSON.stringify(stand.wacht));
	}

	function zet_in_wacht(functie, gegevens, naam) {
		stand.wacht.push({ functie, gegevens, naam });
		bewaar_wacht();
		stand.melding = { soort: "let-op", tekst: t("Geen bereik: bewaard op deze telefoon. Het wordt verstuurd zodra er weer verbinding is.") };
	}

	let stuurt = false;
	async function stuur_wacht() {
		if (stuurt || !stand.wacht.length) return;
		stuurt = true;
		let mislukt = 0;
		while (stand.wacht.length) {
			const eerste = stand.wacht[0];
			try {
				await roep(eerste.functie, eerste.gegevens, true);
			} catch (fout) {
				if (fout.geen_bereik) break;
				// De server weigert het (onbekende code, afgesloten telronde): dat lost opnieuw sturen niet op.
				mislukt += 1;
			}
			stand.wacht.shift();
			bewaar_wacht();
		}
		stuurt = false;
		if (!stand.wacht.length) stand.melding = mislukt ? { soort: "let-op", tekst: t("Verstuurd wat bewaard was; {0} kon niet verwerkt worden.", mislukt) } : { soort: "goed", tekst: t("Alles wat bewaard was, is verstuurd.") };
		teken();
	}
	window.addEventListener("online", stuur_wacht);

	// De telronde die loopt in het magazijn waar je staat.
	function telronde() {
		const b = stand.begin;
		return ((b && b.telrondes) || []).find((x) => x.magazijnen.includes(stand.magazijn)) || null;
	}

	// --- camera -------------------------------------------------------------------------------------------------

	const camera = { stroom: null, lezer: null, lus: 0, laatste: "", laatst_op: 0 };

	function zxing() {
		if (window.ZXing) return Promise.resolve(window.ZXing);
		return new Promise((klaar, mis) => {
			const s = document.createElement("script");
			s.src = ZXING;
			s.onload = () => klaar(window.ZXing);
			s.onerror = () => mis(new Error(t("De scanner kon niet geladen worden.")));
			document.head.appendChild(s);
		});
	}

	// Een QR-sticker van deze omgeving is een adres: /c/m/<magazijn> of /c/p/<artikel>. Geeft de soort en de naam.
	function sticker(code) {
		const m = /\/c\/([a-z])\/([^?#]+)/.exec(String(code));
		if (!m) return null;
		try {
			return { soort: m[1], naam: decodeURIComponent(m[2]) };
		} catch {
			return null;
		}
	}

	// De sticker op een magazijn of vak: daar sta je nu.
	function sta_in(naam) {
		if (!stand.begin || !stand.begin.magazijnen.some((x) => x.name === naam)) {
			stand.melding = { soort: "let-op", tekst: t("Dit magazijn staat niet in jouw lijst.") };
		} else {
			stand.magazijn = naam;
			onthoud.zet("magazijn", naam);
			stand.melding = null;
		}
		stand.gevonden = null;
		teken();
	}

	function gelezen(code) {
		// Dezelfde code blijft in beeld: niet twee keer achter elkaar verwerken.
		const nu = Date.now();
		if (code === camera.laatste && nu - camera.laatst_op < 2500) return;
		camera.laatste = code;
		camera.laatst_op = nu;
		if (navigator.vibrate) navigator.vibrate(60);
		// Uit zolang de kaart in beeld is: anders leest hij dezelfde doos nog een keer.
		const s = sticker(code);
		if (s && s.soort === "m") return sta_in(s.naam);
		stop_camera();
		zoek(s && s.soort === "p" ? s.naam : code);
	}

	async function start_camera() {
		if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
			stand.melding = { soort: "let-op", tekst: t("Deze browser geeft geen camera. Typ de code in.") };
			return teken();
		}
		stand.camera = stand.wil_camera = true;
		teken();
		const video = wortel.querySelector("video");
		try {
			if ("BarcodeDetector" in window) {
				camera.stroom = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
				video.srcObject = camera.stroom;
				await video.play();
				const kan = await window.BarcodeDetector.getSupportedFormats();
				const detector = new window.BarcodeDetector({ formats: SOORTEN.filter((s) => kan.includes(s)) });
				const kijk = async () => {
					if (!stand.camera) return;
					try {
						const codes = await detector.detect(video);
						if (codes.length) gelezen(codes[0].rawValue);
					} catch {
						/* een beeld dat niet te lezen is: volgende */
					}
					camera.lus = setTimeout(kijk, 250);
				};
				kijk();
			} else {
				const ZX = await zxing();
				camera.lezer = new ZX.BrowserMultiFormatReader();
				await camera.lezer.decodeFromConstraints({ video: { facingMode: { ideal: "environment" } }, audio: false }, video, (uitkomst) => {
					if (uitkomst) gelezen(uitkomst.getText());
				});
			}
		} catch (fout) {
			stop_camera();
			stand.wil_camera = false;
			const geweigerd = fout && (fout.name === "NotAllowedError" || fout.name === "SecurityError");
			stand.melding = { soort: "let-op", tekst: geweigerd ? t("De camera is niet toegestaan. Sta hem toe in de browser, of typ de code in.") : t("De camera start niet. Typ de code in.") };
			teken();
		}
	}

	function stop_camera() {
		stand.camera = false;
		clearTimeout(camera.lus);
		if (camera.lezer) {
			camera.lezer.reset();
			camera.lezer = null;
		}
		if (camera.stroom) {
			camera.stroom.getTracks().forEach((t) => t.stop());
			camera.stroom = null;
		}
	}

	// --- wat de gebruiker doet ----------------------------------------------------------------------------------

	async function zoek(code) {
		code = String(code || "").replace(/\s+/g, "");
		if (!code || stand.bezig) return;
		if (!stand.magazijn) {
			stand.melding = { soort: "let-op", tekst: t("Kies eerst het magazijn waar je staat.") };
			return teken();
		}
		stand.bezig = true;
		stand.melding = null;
		teken();
		try {
			if (stand.wijze === "levering") {
				const uit = await roep("magazijn.levering_zoek", { code, magazijn: stand.magazijn });
				stand.levering = uit.bestellingen.length ? { ...uit, kies: 0 } : null;
				if (!stand.levering) stand.melding = { soort: "let-op", tekst: t("Voor {0} staat geen bestelling open.", uit.naam) };
			} else {
				const wat = await roep("zoek", { code, magazijn: stand.magazijn });
				stand.gevonden = wat.gevonden ? wat : null;
				stand.onbekend = wat.gevonden ? null : { code, stap: "vraag" };
				stand.aantal = 1;
				stand.los = stand.erbij = false;
			}
		} catch (fout) {
			if (fout.geen_bereik && ["pak", "terug", "tel"].includes(stand.wijze)) {
				// Zonder bereik weten we niet wat het is; de code en het aantal zijn genoeg om het later te boeken.
				stand.gevonden = { code, zonder_bereik: true, product: null, artikel: { naam: t("Code {0}", code), eenheid: "" }, per_verpakking: 1, ligt: null };
				stand.aantal = 1;
				stand.los = stand.erbij = false;
			} else stand.melding = { soort: "fout", tekst: fout.message };
		}
		stand.bezig = false;
		teken();
	}

	async function boek() {
		const wat = stand.gevonden;
		if (!wat || stand.bezig) return;
		stand.bezig = true;
		teken();
		const basis = { code: wat.code, aantal: stand.aantal, magazijn: stand.magazijn, los: stand.los ? 1 : 0 };
		if (stand.wijze !== "pak" && stand.wijze !== "terug") {
			await boek_anders(wat, basis);
			stand.bezig = false;
			return teken();
		}
		const gegevens = { ...basis, project: stand.project || null, terug: stand.terug ? 1 : 0 };
		try {
			const uit = await roep("pak", gegevens, true);
			const hoeveel = getal(uit.aantal) + " " + uit.eenheid;
			stand.zojuist.unshift({ naam: uit.naam, hoeveel: (uit.terug ? "+" : "−") + hoeveel, geboekt: uit.geboekt });
			stand.zojuist = stand.zojuist.slice(0, 8);
			stand.melding = uit.geboekt
				? { soort: "goed", tekst: uit.terug ? t("Teruggelegd: {0} {1}. Er ligt nu {2} {3}.", hoeveel, uit.naam, getal(uit.ligt), uit.eenheid) : t("Gepakt: {0} {1}. Er ligt nu {2} {3}.", hoeveel, uit.naam, getal(uit.ligt), uit.eenheid) }
				: { soort: "let-op", tekst: uit.melding + " Je kunt gewoon verder." };
			stand.gevonden = null;
		} catch (fout) {
			if (fout.geen_bereik) {
				zet_in_wacht("pak", gegevens, wat.artikel.naam);
				stand.gevonden = null;
			} else stand.melding = { soort: "fout", tekst: fout.message };
		}
		stand.bezig = false;
		teken();
	}

	// Aanvragen, tellen en verplaatsen: dezelfde kaart, een andere boeking.
	async function boek_anders(wat, basis) {
		const zojuist = (naam, hoeveel, geboekt = true) => {
			stand.zojuist.unshift({ naam, hoeveel, geboekt });
			stand.zojuist = stand.zojuist.slice(0, 8);
		};
		let functie, gegevens;
		try {
			if (stand.wijze === "aanvraag") {
				const uit = await roep("magazijn.vraag_aan", { ...basis, project: stand.project || null }, true);
				zojuist(uit.naam, t("aangevraagd: {0} {1}", getal(uit.aantal), uit.eenheid));
				stand.melding = { soort: "goed", tekst: t("Aangevraagd: {0} {1} {2}. Er ligt {3}, onderweg is {4}.", getal(uit.aantal), uit.eenheid, uit.naam, getal(uit.ligt), getal(uit.onderweg)) };
			} else if (stand.wijze === "tel") {
				const ronde = telronde();
				if (!ronde) throw new Error(t("In dit magazijn loopt geen telronde."));
				functie = "magazijn.tel";
				gegevens = { ...basis, telronde: ronde.name, erbij: stand.erbij ? 1 : 0 };
				const uit = await roep(functie, gegevens, true);
				zojuist(uit.naam, t("geteld: {0} {1}", getal(uit.geteld_nu), uit.eenheid));
				stand.melding = { soort: "goed", tekst: t("Geteld: {0} {1} {2}. {3} van {4} artikelen geteld.", getal(uit.geteld_nu), uit.eenheid, uit.naam, uit.geteld, uit.te_tellen) };
			} else {
				if (!stand.naar) throw new Error(t("Kies het magazijn waar het heen gaat."));
				const uit = await roep("magazijn.verplaats", { ...basis, magazijn: undefined, van: stand.magazijn, naar: stand.naar }, true);
				zojuist(uit.naam, "→ " + getal(uit.aantal) + " " + uit.eenheid, uit.geboekt);
				stand.melding = uit.geboekt ? { soort: "goed", tekst: t("Verplaatst: {0} {1} {2}. Hier ligt nu {3}.", getal(uit.aantal), uit.eenheid, uit.naam, getal(uit.ligt)) } : { soort: "let-op", tekst: uit.melding };
			}
			stand.gevonden = null;
		} catch (fout) {
			if (fout.geen_bereik && functie) {
				zet_in_wacht(functie, gegevens, wat.artikel.naam);
				stand.gevonden = null;
			} else stand.melding = { soort: "fout", tekst: fout.message };
		}
	}

	async function ontvang() {
		const l = stand.levering;
		if (!l || stand.bezig) return;
		const bestelling = l.bestellingen[l.kies];
		const regels = bestelling.regels.map((r) => {
			const veld = wortel.querySelector(`[name="lev-${CSS.escape(r.regel)}"]`);
			return { regel: r.regel, aantal: veld ? parseFloat(veld.value.replace(",", ".")) || 0 : 0 };
		});
		stand.bezig = true;
		teken();
		try {
			const uit = await roep("magazijn.levering_boek", { inkooporder: bestelling.inkooporder, regels }, true);
			const verschil = uit.verschil.length ? " " + t("{0} regels wijken af van de bestelling.", uit.verschil.length) : "";
			stand.melding = uit.geboekt ? { soort: "goed", tekst: t("Levering aangenomen: {0} regels van {1}.", uit.regels, bestelling.leverancier) + verschil } : { soort: "let-op", tekst: uit.melding };
			stand.zojuist.unshift({ naam: bestelling.leverancier, hoeveel: t("{0} regels ontvangen", uit.regels), geboekt: uit.geboekt });
			stand.levering = null;
		} catch (fout) {
			stand.melding = { soort: "fout", tekst: fout.message };
		}
		stand.bezig = false;
		teken();
	}

	async function zoek_artikel(tekst) {
		const o = stand.onbekend;
		if (!o) return;
		o.zoektekst = tekst;
		o.artikelen = tekst.trim().length < 2 ? [] : await roep("zoek_artikel", { tekst }).catch(() => []);
		if (stand.onbekend === o && o.zoektekst === tekst) teken_keuzes();
	}

	async function maak_product() {
		const o = stand.onbekend;
		if (!o || stand.bezig) return;
		const veld = (naam) => (wortel.querySelector(`[name="${naam}"]`) || {}).value || "";
		const productnaam = veld("productnaam").trim();
		if (!productnaam) {
			stand.melding = { soort: "let-op", tekst: t("Geef het product een naam, zoals het op de verpakking staat.") };
			return teken();
		}
		if (!o.artikel && !veld("nieuw_artikel").trim()) {
			stand.melding = { soort: "let-op", tekst: t("Kies het artikel waar dit bij hoort, of geef het nieuwe artikel een naam.") };
			return teken();
		}
		Object.assign(o, { productnaam, per: veld("per"), nieuw_artikel: veld("nieuw_artikel") });
		stand.bezig = true;
		teken();
		try {
			await roep("nieuw_product", { ean: o.code, productnaam, artikel: o.artikel || null, nieuw_artikel: o.artikel ? null : veld("nieuw_artikel").trim(), aantal_per_verpakking: parseFloat(String(o.per).replace(",", ".")) || 1 }, true);
			stand.bezig = false;
			stand.onbekend = null;
			return zoek(o.code);
		} catch (fout) {
			stand.melding = { soort: "fout", tekst: fout.message };
		}
		stand.bezig = false;
		teken();
	}

	// --- tekenen ------------------------------------------------------------------------------------------------

	function kaart_gevonden(wat) {
		const stand_ = stand.terug ? "terug" : "pak";
		const doet = { pak: t("Pak"), terug: t("Leg terug"), aanvraag: t("Vraag aan"), tel: t("Geteld"), verplaats: t("Verplaats") }[stand.wijze];
		const andere = stand.begin.magazijnen.filter((m) => m.name !== stand.magazijn && m.bedrijf === (stand.begin.magazijnen.find((x) => x.name === stand.magazijn) || {}).bedrijf);
		const eenheid = esc(wat.artikel.eenheid);
		const verpakking = wat.product && wat.product.verpakking ? esc(wat.product.verpakking) : t("verpakking");
		const per = wat.per_verpakking;
		const hoeveel = stand.los || per === 1 ? stand.aantal : stand.aantal * per;
		return `
			<section class="mz-kaart" aria-live="polite">
				<div>
					<h2>${esc(wat.product ? wat.product.productnaam : wat.artikel.naam)}</h2>
					<p>${wat.product ? esc(wat.artikel.naam) + " · " : ""}${per !== 1 ? t("{0} {1} per {2}", getal(per), eenheid, verpakking) : t("per {0}", eenheid)}</p>
					${wat.ligt == null ? "" : `<p class="mz-ligt">${t("Er ligt {0} {1}", getal(wat.ligt), eenheid)}</p>`}
				</div>
				<div class="mz-aantal">
					<button type="button" data-doe="min" aria-label="${t("Eén minder")}">−</button>
					<input name="aantal" inputmode="decimal" value="${esc(String(stand.aantal).replace(".", ","))}" aria-label="Aantal" />
					<button type="button" data-doe="plus" aria-label="${t("Eén meer")}">+</button>
				</div>
				${per !== 1 ? `<label class="mz-los"><input type="checkbox" name="los" ${stand.los ? "checked" : ""} /> ${t("Los tellen (per {0})", eenheid)}</label>` : ""}
				${wat.zonder_bereik ? `<p class="mz-ligt">${t("Geen bereik: wat het is, zie je als het verstuurd is.")}</p>` : ""}
				${stand.wijze === "tel" ? `<label class="mz-los"><input type="checkbox" name="erbij" ${stand.erbij ? "checked" : ""} /> ${t("Komt bij wat al geteld is")}</label>` : ""}
				${
					stand.wijze === "verplaats"
						? `<label class="mz-veld">${t("Naar welk magazijn")}<select name="naar"><option value="">${t("Kies een magazijn")}</option>${andere.map((m) => `<option value="${esc(m.name)}" ${m.name === stand.naar ? "selected" : ""}>${esc(m.naam)}</option>`).join("")}</select></label>`
						: ""
				}
				<button type="button" class="mz-doe ${stand_}" data-doe="boek" ${stand.bezig ? "disabled" : ""}>${doet}: ${getal(hoeveel)} ${eenheid}</button>
				<button type="button" class="mz-knop" data-doe="weg">${t("Niet deze, verder scannen")}</button>
			</section>`;
	}

	// Een levering: de open regels van de bestelling, met wat er besteld is alvast ingevuld.
	function kaart_levering(l) {
		const bestelling = l.bestellingen[l.kies];
		return `
			<section class="mz-kaart" aria-live="polite">
				<div><h2>${esc(bestelling.leverancier)}</h2><p>${t("Bestelling {0}", esc(bestelling.inkooporder))}</p></div>
				${
					l.bestellingen.length > 1
						? `<div class="mz-keuzes">${l.bestellingen.map((b, n) => `<button type="button" data-bestelling="${n}" aria-pressed="${n === l.kies}">${esc(b.leverancier)}<br /><small>${esc(b.inkooporder)}</small></button>`).join("")}</div>`
						: ""
				}
				${bestelling.regels.map((r) => `<label class="mz-veld">${esc(r.naam)} <small>${t("besteld {0} {1}", getal(r.open), esc(r.eenheid))}</small><input name="lev-${esc(r.regel)}" inputmode="decimal" value="${esc(String(r.open).replace(".", ","))}" /></label>`).join("")}
				<button type="button" class="mz-doe terug" data-doe="ontvang" ${stand.bezig ? "disabled" : ""}>${t("Ontvangen")}</button>
				<button type="button" class="mz-knop" data-doe="weg">${t("Niet deze, verder scannen")}</button>
			</section>`;
	}

	function kaart_onbekend(o) {
		if (o.stap === "vraag") {
			return `
				<section class="mz-kaart" aria-live="polite">
					<div><h2>${t("Code niet herkend")}</h2><p>${esc(o.code)}</p></div>
					<div class="mz-rij">
						<button type="button" class="mz-knop vol" data-doe="weg">${t("Verder scannen")}</button>
						<button type="button" class="mz-knop" data-doe="nieuw">${t("Product aanmaken")}</button>
					</div>
				</section>`;
		}
		return `
			<section class="mz-kaart">
				<div><h2>${t("Nieuw product")}</h2><p>${t("Code {0}. Alleen als het echt in dit magazijn hoort.", esc(o.code))}</p></div>
				<label class="mz-veld">${t("Naam op de verpakking")}<input name="productnaam" value="${esc(o.productnaam || "")}" autocomplete="off" /></label>
				<label class="mz-veld">${t("Aantal per verpakking")}<input name="per" inputmode="decimal" value="${esc(o.per || "1")}" /></label>
				<label class="mz-veld">${t("Bij welk artikel hoort het")}<input name="zoek_artikel" value="${esc(o.zoektekst || "")}" placeholder="${t("Zoek op naam, bijvoorbeeld schroef 4x40")}" autocomplete="off" /></label>
				<div class="mz-keuzes" data-keuzes></div>
				<label class="mz-veld">${t("Staat het er niet bij: naam van het nieuwe artikel")}<input name="nieuw_artikel" value="${esc(o.nieuw_artikel || "")}" autocomplete="off" ${o.artikel ? "disabled" : ""} /></label>
				<div class="mz-rij">
					<button type="button" class="mz-knop" data-doe="weg">${t("Annuleren")}</button>
					<button type="button" class="mz-knop vol" data-doe="maak" ${stand.bezig ? "disabled" : ""}>${t("Aanmaken")}</button>
				</div>
			</section>`;
	}

	function teken_keuzes() {
		const vak = wortel.querySelector("[data-keuzes]");
		const o = stand.onbekend;
		if (!vak || !o) return;
		vak.innerHTML = (o.artikelen || [])
			.map((a) => `<button type="button" data-artikel="${esc(a.code)}" aria-pressed="${o.artikel === a.code}">${esc(a.naam)}<br /><small>${esc(a.code)} · ${esc(a.eenheid)}</small></button>`)
			.join("");
		const nieuw = wortel.querySelector('[name="nieuw_artikel"]');
		if (nieuw) nieuw.disabled = !!o.artikel;
	}

	function teken() {
		const b = stand.begin;
		if (!b) {
			wortel.innerHTML = `<div class="mz-leeg"><p>${t("Even geduld…")}</p></div>`;
			return;
		}
		if (!b.aan || !b.mag) {
			wortel.innerHTML = `
				<header class="mz-kop"><h1>${t("Magazijn")}</h1></header>
				<div class="mz-leeg">
					<h2>${b.aan ? t("Je hebt nog geen toegang tot het magazijn") : t("Het magazijn staat niet aan")}</h2>
					<p>${b.aan ? t("Vraag de beheerder om de rol Magazijnmedewerker.") : t("De module Voorraad en magazijn staat uit op deze omgeving. De beheerder zet haar aan in ERPNext, bij Voorraad en magazijn.")}</p>
					<p><a href="/">${t("Terug")}</a></p>
				</div>`;
			return;
		}
		const meer_bedrijven = new Set(b.magazijnen.map((m) => m.bedrijf)).size > 1;
		const optie = (waarde, tekst, gekozen) => `<option value="${esc(waarde)}" ${waarde === gekozen ? "selected" : ""}>${esc(tekst)}</option>`;
		const midden = stand.levering
			? kaart_levering(stand.levering)
			: stand.gevonden
			? kaart_gevonden(stand.gevonden)
			: stand.onbekend
				? kaart_onbekend(stand.onbekend)
				: `
					<div class="mz-beeld">
						${stand.camera ? `<video playsinline muted></video><div class="mz-richt"></div>` : `<div><button type="button" data-doe="camera">${t("Camera openen")}</button><p>${t("Richt op de streepjescode van de verpakking.")}</p></div>`}
					</div>
					<form class="mz-code" data-doe="typ">
						<input name="code" inputmode="numeric" autocomplete="off" placeholder="${t("Of typ de code")}" aria-label="${t("Code intypen")}" />
						<button class="mz-knop" ${stand.bezig ? "disabled" : ""}>${t("Zoek")}</button>
					</form>`;
		wortel.innerHTML = `
			<header class="mz-kop">
				<h1>${t("Magazijn")} <small>${esc(b.gebruiker)}</small></h1>
				<div class="mz-kies">
					<label>${t("Waar sta je")}
						<select name="magazijn">${optie("", t("Kies een magazijn"), stand.magazijn)}${b.magazijnen.map((m) => optie(m.name, m.naam + (m.projectnaam ? " · " + m.projectnaam : meer_bedrijven ? " · " + m.bedrijf : ""), stand.magazijn)).join("")}</select>
					</label>
					<label>${t("Voor welk project")}
						<select name="project">${optie("", t("Geen project"), stand.project)}${b.projecten.map((p) => optie(p.name, p.naam || p.name, stand.project)).join("")}</select>
					</label>
				</div>
			</header>
			<div class="mz-stand" role="group" aria-label="${t("Wat doe je")}">
				<button type="button" class="pak" data-doe="pakken" aria-pressed="${stand.wijze === "pak"}">${t("Pakken")}</button>
				<button type="button" class="terug" data-doe="terugleggen" aria-pressed="${stand.wijze === "terug"}">${t("Terugleggen")}</button>
			</div>
			<div class="mz-stand mz-meer" role="group" aria-label="${t("Wat doe je nog meer")}">
				<button type="button" data-wijze="aanvraag" aria-pressed="${stand.wijze === "aanvraag"}">${t("Aanvragen")}</button>
				<button type="button" data-wijze="levering" aria-pressed="${stand.wijze === "levering"}">${t("Levering")}</button>
				${telronde() ? `<button type="button" data-wijze="tel" aria-pressed="${stand.wijze === "tel"}">${t("Tellen")}</button>` : ""}
				<button type="button" data-wijze="verplaats" aria-pressed="${stand.wijze === "verplaats"}">${t("Verplaatsen")}</button>
			</div>
			<main class="mz-werk">
				${stand.wacht.length ? `<div class="mz-melding let-op" role="status">${t("{0} wachten op bereik.", stand.wacht.length)} <button type="button" class="mz-knop" data-doe="stuur">${t("Nu versturen")}</button></div>` : ""}
				${stand.melding ? `<div class="mz-melding ${stand.melding.soort}" role="status">${esc(stand.melding.tekst)}</div>` : ""}
				${midden}
				${
					stand.zojuist.length
						? `<section class="mz-zojuist"><h3>${t("Zojuist")}</h3><ul>${stand.zojuist.map((z) => `<li class="${z.geboekt ? "" : "niet"}"><span>${esc(z.naam)}${z.geboekt ? "" : " " + t("(niet geboekt)")}</span><span>${esc(z.hoeveel)}</span></li>`).join("")}</ul></section>`
						: ""
				}
			</main>`;
		if (stand.onbekend && stand.onbekend.stap === "nieuw") teken_keuzes();
		// Terug in het scanbeeld: de camera gaat weer aan als de gebruiker hem had aangezet.
		const scanbeeld = !stand.gevonden && !stand.onbekend && !stand.levering;
		if (scanbeeld && stand.wil_camera && !stand.camera && !stand.bezig) start_camera();
		else if (scanbeeld && stand.camera && camera.stroom) {
			// Tekenen vervangt het videobeeld: de camera loopt door op het nieuwe element.
			const video = wortel.querySelector("video");
			video.srcObject = camera.stroom;
			video.play().catch(() => {});
		}
	}

	function lees_aantal() {
		const veld = wortel.querySelector('[name="aantal"]');
		const n = veld ? parseFloat(veld.value.replace(",", ".")) : stand.aantal;
		// Bij tellen is nul ook een uitkomst: het schap is leeg.
		stand.aantal = n > 0 ? n : stand.wijze === "tel" && n === 0 ? 0 : 1;
	}

	// --- luisteren ----------------------------------------------------------------------------------------------

	wortel.addEventListener("click", (e) => {
		const artikel = e.target.closest("[data-artikel]");
		if (artikel && stand.onbekend) {
			stand.onbekend.artikel = stand.onbekend.artikel === artikel.dataset.artikel ? null : artikel.dataset.artikel;
			return teken_keuzes();
		}
		const bestelling = e.target.closest("[data-bestelling]");
		if (bestelling && stand.levering) {
			stand.levering.kies = +bestelling.dataset.bestelling;
			return teken();
		}
		const wijze = e.target.closest("[data-wijze]");
		if (wijze) {
			stand.wijze = wijze.dataset.wijze;
			stand.terug = false;
			stand.gevonden = stand.levering = stand.melding = null;
			return teken();
		}
		const knop = e.target.closest("[data-doe]");
		if (!knop || knop.tagName === "FORM") return;
		const doe = knop.dataset.doe;
		if (doe === "camera") return start_camera();
		if (doe === "pakken" || doe === "terugleggen") {
			lees_aantal();
			stand.terug = doe === "terugleggen";
			stand.wijze = stand.terug ? "terug" : "pak";
			stand.levering = null;
			return teken();
		}
		if (doe === "ontvang") return ontvang();
		if (doe === "stuur") return stuur_wacht();
		if (doe === "min" || doe === "plus") {
			lees_aantal();
			stand.aantal = Math.max(stand.wijze === "tel" ? 0 : 1, stand.aantal + (doe === "plus" ? 1 : -1));
			return teken();
		}
		if (doe === "boek") {
			lees_aantal();
			return boek();
		}
		if (doe === "weg") {
			stand.gevonden = stand.onbekend = stand.levering = stand.melding = null;
			return teken();
		}
		if (doe === "nieuw" && stand.onbekend) {
			stand.onbekend.stap = "nieuw";
			return teken();
		}
		if (doe === "maak") return maak_product();
	});

	wortel.addEventListener("submit", (e) => {
		e.preventDefault();
		const veld = e.target.querySelector('[name="code"]');
		if (veld) zoek(veld.value);
	});

	wortel.addEventListener("change", (e) => {
		const naam = e.target.name;
		if (naam === "magazijn" || naam === "project") {
			stand[naam] = e.target.value;
			onthoud.zet(naam, e.target.value);
			stand.gevonden = null;
			teken();
		} else if (naam === "los" || naam === "erbij") {
			lees_aantal();
			stand[naam] = e.target.checked;
			teken();
		} else if (naam === "naar") {
			lees_aantal();
			stand.naar = e.target.value;
			teken();
		} else if (naam === "aantal") {
			lees_aantal();
			teken();
		}
	});

	let wacht = 0;
	wortel.addEventListener("input", (e) => {
		if (e.target.name !== "zoek_artikel") return;
		clearTimeout(wacht);
		const tekst = e.target.value;
		wacht = setTimeout(() => zoek_artikel(tekst), 250);
	});

	// De camera uit als de app naar de achtergrond gaat: de telefoon houdt hem anders vast.
	document.addEventListener("visibilitychange", () => {
		if (document.hidden && stand.camera) {
			stop_camera();
			stand.wil_camera = false;
			teken();
		}
	});

	// --- begin --------------------------------------------------------------------------------------------------

	teken();
	roep("start")
		.then((begin) => {
			stand.begin = begin;
			try {
				stand.wacht = JSON.parse(onthoud.lees("wacht") || "[]");
			} catch {
				stand.wacht = [];
			}
			if (begin.aan && begin.mag) {
				stuur_wacht();
				const kent = (lijst, naam) => (lijst.some((x) => x.name === naam) ? naam : "");
				stand.magazijn = kent(begin.magazijnen, onthoud.lees("magazijn"));
				stand.project = kent(begin.projecten, onthoud.lees("project"));
				// Eén magazijn bij jouw project: dan sta je daar.
				if (!stand.magazijn && begin.magazijnen.length === 1) stand.magazijn = begin.magazijnen[0].name;
				// Met de camera van de telefoon een sticker gescand: /magazijn?m=<magazijn> of ?code=<artikel>.
				const vraag = new URLSearchParams(location.search);
				if (vraag.get("m")) sta_in(vraag.get("m"));
				if (vraag.get("code")) return zoek(vraag.get("code"));
			}
			teken();
		})
		.catch((fout) => {
			wortel.innerHTML = `<div class="mz-leeg"><h2>${t("De scanner start niet")}</h2><p>${esc(fout.message)}</p><p><a href="/magazijn">${t("Opnieuw proberen")}</a></p></div>`;
		});
})();
