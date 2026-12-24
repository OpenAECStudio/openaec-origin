// Goedkeuring op het formulier: akkoord vragen, goedkeuren of afwijzen, met de stappen van de stroom en het spoor.
// De soorten documenten komen van de server (goedkeuring.SOORTEN); het werk doet openaec_bouw.goedkeuring, dat zonder
// stroom terugvalt op de grenzen in de Bedrijfsinstellingen. De stappen en de knoppen staan bovenaan het formulier, groot
// genoeg voor een duim; het spoor staat als tabel bij de velden van de goedkeuring.
(() => {
	const soorten = (frappe.boot && frappe.boot.xyz_goedkeuring_soorten) || ["Purchase Order", "Purchase Invoice"];
	const kleur = { "Akkoord nodig": "orange", "Wacht op akkoord": "blue", Goedgekeurd: "green", Afgekeurd: "red" };
	const e = (tekst) => frappe.utils.escape_html(tekst == null ? "" : String(tekst));

	function spoor(frm, s, knoppen) {
		const veld = frm.fields_dict.xyz_akkoord_spoor;
		if (!veld) return;
		const merk = { klaar: "✓", nu: "●", later: "○" };
		const stappen = (s.stappen || [])
			.map((st) => {
				const wie = (st.wie || []).join(", ") || __("niemand aangewezen");
				const vervangers = (st.vervangers || []).length ? " · " + __("vervanger: {0}", [st.vervangers.join(", ")]) : "";
				return `<div style="padding:2px 0;${st.stand === "nu" ? "font-weight:600" : ""}">${merk[st.stand] || ""} ${e(st.naam)}: ${e(wie)}${e(vervangers)}</div>`;
			})
			.join("");
		const regels = (s.spoor || [])
			.map((r) => {
				const wie = e(r.door_naam || r.door) + (r.namens ? " " + e(__("(voor {0})", [r.namens_naam || r.namens])) : "");
				const bedrag = r.bedrag ? format_currency(r.bedrag) : "";
				return `<tr><td>${e(frappe.datetime.str_to_user(r.op))}</td><td>${e(__(r.besluit))}</td><td>${e(r.stap_naam)}</td><td>${wie}</td><td class="text-right">${e(bedrag)}</td><td>${e(r.opmerking)}</td></tr>`;
			})
			.join("");
		const kop = [__("Op"), __("Besluit"), __("Stap"), __("Door"), __("Bedrag (zonder btw)"), __("Opmerking")].map((k) => `<th>${e(k)}</th>`).join("");
		// De stappen en de knoppen staan bovenaan het formulier (ook op een telefoon direct in beeld); het spoor als tabel
		// staat verderop, bij de velden van de goedkeuring.
		const kop_stroom = s.stroom ? `<div class="text-muted small">${e(__("Goedkeuringsstroom"))}: ${e(s.stroom)}${s.vier_ogen ? " · " + e(__("Vier ogen")) : ""}</div>` : "";
		frm.$wrapper.find(".xyz-akkoord-boven").remove();
		if (stappen || knoppen.length) {
			const boven = $(`<div class="xyz-akkoord-boven border-bottom" style="padding:10px var(--padding-md, 15px)">${kop_stroom}${stappen}<div class="xyz-akkoord-knoppen" style="display:flex;flex-wrap:wrap;gap:8px;margin-top:10px"></div></div>`);
			const balk = boven.find(".xyz-akkoord-knoppen");
			for (const [tekst, actie, soort] of knoppen) $(`<button type="button" class="btn btn-${soort} btn-md" style="min-height:44px;flex:1 1 140px">${e(tekst)}</button>`).on("click", actie).appendTo(balk);
			if (!knoppen.length) balk.remove();
			// Direct onder de melding bovenaan het formulier, boven de tabbladen.
			frm.layout.wrapper.find(".form-message-container").first().after(boven);
		}
		veld.$wrapper.html(regels ? `<div style="overflow-x:auto"><table class="table table-bordered table-sm small" style="margin:0"><thead><tr>${kop}</tr></thead><tbody>${regels}</tbody></table></div>` : "");
	}

	for (const soort of soorten) {
		frappe.ui.form.on(soort, {
			refresh(frm) {
				const status = frm.doc.xyz_akkoord_status;
				if (frm.fields_dict.xyz_akkoord_spoor) frm.fields_dict.xyz_akkoord_spoor.$wrapper.empty();
				frm.$wrapper.find(".xyz-akkoord-boven").remove();
				if (frm.is_new() || !status || status === "Niet nodig") return;
				const roep = (functie, args) =>
					frappe.call({ method: `openaec_bouw.goedkeuring.${functie}`, args: { doctype: frm.doctype, naam: frm.doc.name, ...args }, freeze: true }).then(() => frm.reload_doc());
				frappe.call({ method: "openaec_bouw.goedkeuring.stand", args: { doctype: frm.doctype, naam: frm.doc.name } }).then((r) => {
					const s = r.message || {};
					const knoppen = [];
					if (frm.doc.docstatus === 0 && s.nodig) {
						const wie = e(s.van_naam || __("niemand: vul de stap aan of stel een budgethouder in"));
						const tekst = {
							"Akkoord nodig": __("Dit document heeft akkoord nodig van {0} voordat het ingediend kan worden.", [wie]),
							"Wacht op akkoord": __("Wacht op het akkoord van {0}.", [wie]),
							Goedgekeurd: __("Goedgekeurd; het document kan ingediend worden."),
							Afgekeurd: __("Afgekeurd: {0}", [e(s.opmerking || "")]),
						}[s.status];
						frm.set_intro(tekst + (s.mag_keuren && s.namens_naam ? " " + __("Je tekent als vervanger van {0}.", [e(s.namens_naam)]) : ""), kleur[s.status]);
						if (s.mag_vragen) knoppen.push([__("Akkoord vragen"), () => roep("vraag"), "default"]);
						if (s.mag_keuren && s.status !== "Goedgekeurd") {
							knoppen.push([__("Goedkeuren"), () => roep("keur", { akkoord: 1 }), "primary"]);
							knoppen.push([
								__("Afwijzen"),
								() => frappe.prompt({ fieldname: "opmerking", fieldtype: "Small Text", label: __("Waarom"), reqd: 1 }, (v) => roep("keur", { akkoord: 0, opmerking: v.opmerking }), __("Afwijzen")),
								"danger",
							]);
						}
						for (const [tekst_knop, actie] of knoppen) frm.add_custom_button(tekst_knop, actie, __("Goedkeuring"));
					}
					spoor(frm, s, knoppen);
				});
			},
		});
	}
})();
