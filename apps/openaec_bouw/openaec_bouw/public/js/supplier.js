// Onderaanneming: bij een onderaannemer bovenaan wat er in het dossier ontbreekt (ketenaansprakelijkheid).
// Magazijn: de prijslijst van de leverancier inlezen (csv of Excel), eerst op proef.
frappe.ui.form.on("Supplier", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frappe.user.has_role(["Purchase User", "Purchase Manager", "Stock Manager", "System Manager"])) frm.add_custom_button(__("Prijslijst inlezen"), () => prijslijst(frm));
		if (!frm.doc.xyz_onderaannemer) return;
		frappe.call({ method: "openaec_bouw.onderaanneming.dossier_van", args: { leverancier: frm.doc.name } }).then((r) => {
			const d = r.message;
			if (!d) return;
			frm.dashboard.set_headline_alert(
				d.compleet ? __("Dossier onderaanneming compleet; verklaring geldig tot {0}", [frappe.datetime.str_to_user(d.verklaring_tot)]) : d.ontbreekt.join(" · "),
				d.compleet ? "green" : "orange",
			);
		});
	},
});

function prijslijst(frm) {
	const lees = (waarden, proef) => frappe.call({ method: "openaec_bouw.magazijn.lees_prijslijst", args: { leverancier: frm.doc.name, bestand: waarden.bestand, nieuwe_artikelen: waarden.nieuwe_artikelen ? 1 : 0, proef: proef ? 1 : 0 }, freeze: true }).then((r) => r.message);
	const tel = (u) => __("{0} regels: {1} prijzen bijgewerkt, {2} ongewijzigd, {3} nieuw, {4} onbekend, {5} zonder prijs.", [u.regels, u.bijgewerkt, u.ongewijzigd, u.nieuw, u.onbekend, u.zonder_prijs]);
	const d = new frappe.ui.Dialog({
		title: __("Prijslijst inlezen"),
		fields: [
			{ fieldname: "bestand", label: __("Bestand (csv of Excel)"), fieldtype: "Attach", reqd: 1, description: __("De eerste regel bevat de kolomnamen: een prijs per verpakking, en een EAN-code of het artikelnummer van de leverancier.") },
			{ fieldname: "nieuwe_artikelen", label: __("Wat nog niet bekend is, aanmaken als artikel en product"), fieldtype: "Check" },
			{ fieldname: "uitkomst", fieldtype: "HTML" },
		],
		primary_action_label: __("Eerst op proef"),
		primary_action: (waarden) =>
			lees(waarden, true).then((u) => {
				const esc = frappe.utils.escape_html;
				const rijen = u.voorbeeld.map((v) => `<tr><td>${esc(v.naam)}</td><td class="text-right">${format_currency(v.was)}</td><td class="text-right">${format_currency(v.wordt)}</td></tr>`).join("");
				d.get_field("uitkomst").$wrapper.html(`<p>${tel(u)}</p>${rijen ? `<table class="table table-sm"><thead><tr><th>${__("Product")}</th><th class="text-right">${__("Was")}</th><th class="text-right">${__("Wordt")}</th></tr></thead><tbody>${rijen}</tbody></table>` : ""}`);
				d.set_secondary_action_label(__("Inlezen"));
				d.set_secondary_action(() =>
					lees(d.get_values(), false).then((klaar) => {
						d.hide();
						frappe.msgprint({ title: __("Prijslijst ingelezen"), indicator: "green", message: tel(klaar) });
					}),
				);
			}),
	});
	d.show();
}
