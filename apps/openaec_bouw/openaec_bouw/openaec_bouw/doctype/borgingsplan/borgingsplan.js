// Borgingsplan: de stand bovenaan, en de stappen van het plan als knoppen.
const roep = (frm, methode, melding, args = {}) =>
	frappe.call({ method: `openaec_bouw.borging.${methode}`, args: { plan: frm.doc.name, ...args }, freeze: true }).then((r) => {
		frappe.show_alert({ message: melding(r.message || {}), indicator: "green" });
		frm.reload_doc();
		return r.message;
	});

frappe.ui.form.on("Borgingsplan", {
	refresh(frm) {
		if (frm.is_new()) return;
		const plan = __("Plan");
		frm.add_custom_button(__("Uit de bibliotheek"), () => roep(frm, "vul_uit_bibliotheek", (m) => __("{0} risico's en {1} momenten toegevoegd", [m.risicos, m.momenten])), plan);
		frm.add_custom_button(__("Taken maken"), () => roep(frm, "maak_taken", (m) => __("{0} taken gemaakt", [m.gemaakt])), plan);
		frm.add_custom_button(__("Momenten"), () => frappe.set_route("List", "Borgingsmoment", { plan: frm.doc.name }), plan);
		frm.add_custom_button(__("Afwijkingen"), () => frappe.set_route("List", "Borgingsafwijking", { plan: frm.doc.name }), plan);
		const model = __("Model");
		frm.add_custom_button(__("Bouwdelen koppelen"), () => roep(frm, "uit_model", (m) => __("{0} elementen gelezen, {1} momenten gekoppeld", [m.elementen, m.momenten_gekoppeld])), model);
		frm.add_custom_button(__("Borgingslaag maken"), () => roep(frm, "maak_borgingslaag", (m) => __("Laag met {0} bouwdelen gemaakt", [m.elementen])), model);
		frm.add_custom_button(__("In 3D"), () => frappe.set_route("borging-3d", frm.doc.name), model);
		const dossier = __("Dossiers");
		frm.add_custom_button(__("Dossiers samenstellen"), () => roep(frm, "maak_dossiers", () => __("Dossiers en zip gemaakt")), dossier);
		frm.add_custom_button(__("Link voor de borger"), () =>
			frappe.confirm(__("Mag de borger via de link ook uitgevoerde momenten goedkeuren of afkeuren? Kies Nee voor alleen lezen."),
				() => roep(frm, "maak_borger_link", (m) => __("Geldig tot {0}; de link staat op het klembord", [m.tot]), { beoordelen: 1 }).then((m) => m && frappe.utils.copy_to_clipboard(m.link)),
				() => roep(frm, "maak_borger_link", (m) => __("Leeslink geldig tot {0}; de link staat op het klembord", [m.tot]), { beoordelen: 0 }).then((m) => m && frappe.utils.copy_to_clipboard(m.link))),
			dossier);

		const d = frm.doc;
		if (d.momenten) {
			const kleur = d.afwijkingen_open || d.te_laat ? "orange" : d.klaar_voor_gereedmelding ? "green" : "blue";
			frm.dashboard.add_comment(
				__("{0} van {1} momenten gedaan ({2}%), {3} te laat, {4} open afwijkingen", [d.gedaan, d.momenten, d.voortgang, d.te_laat, d.afwijkingen_open]) +
					(d.klaar_voor_gereedmelding ? " · " + __("klaar voor de gereedmelding") : ""), kleur, true);
		}
		if (!d.bouwmelding_compleet && d.bouwmelding_ontbreekt && d.status === "Concept")
			frm.dashboard.add_comment(__("Voor de bouwmelding ontbreekt nog: {0}", [d.bouwmelding_ontbreekt.split("\n").join(", ")]), "red", true);
		if (!d.wkb) frm.dashboard.add_comment(d.wkb_reden || "", "yellow", true);
	},
});
