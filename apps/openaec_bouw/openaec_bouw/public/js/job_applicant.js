// Werving: op de sollicitant per competentie van de functie de score (waar iemand sterk en zwak is), wat nog niet
// beoordeeld is, de open vervolgacties met bij wie ze liggen, en de assessments; een knop voor een nieuw assessment.
frappe.ui.form.on("Job Applicant", {
	refresh(frm) {
		const veld = frm.get_field("xyz_profiel_html");
		if (!veld) return;
		if (frm.is_new()) return veld.$wrapper.empty();
		if (frappe.model.can_create("Assessment")) frm.add_custom_button(__("Assessment"), () => frappe.new_doc("Assessment", { sollicitant: frm.doc.name }), __("Maken"));
		frappe.call({ method: "openaec_bouw.werving.profiel", args: { sollicitant: frm.doc.name } }).then((r) => veld.$wrapper.html(tekenen(r.message || {})));
	},
});

function tekenen(p) {
	const esc = frappe.utils.escape_html;
	const kleur = (score) => (score >= 70 ? "var(--green-500)" : score >= 50 ? "var(--orange-500)" : "var(--red-500)");
	const balk = (c) => `<tr>
		<td style="width:35%">${esc(c.competentie)}</td>
		<td><div style="background:var(--gray-200);border-radius:4px;height:10px"><div style="width:${Math.min(100, c.score)}%;background:${kleur(c.score)};border-radius:4px;height:10px"></div></div></td>
		<td class="text-right" style="width:12%">${c.score}%</td>
		<td class="text-muted small" style="width:18%">${c.aantal === 1 ? __("1 score") : __("{0} scores", [c.aantal])}</td></tr>`;
	let html = "";
	if (!p.functie) html += `<p class="text-muted">${__("Geen functie: kies een functie of een vacature met een functie om de match te zien.")}</p>`;
	else if (!p.totaal) html += `<p class="text-muted">${__("Functie {0} heeft nog geen competenties; zet ze bij de functie onder Vaardigheden.", [esc(p.functie)])}</p>`;
	if ((p.competenties || []).length) html += `<table class="table table-sm" style="margin-bottom:8px">${p.competenties.map(balk).join("")}</table>`;
	if ((p.niet_beoordeeld || []).length) html += `<p><b>${__("Nog niet beoordeeld")}:</b> ${p.niet_beoordeeld.map(esc).join(", ")}</p>`;
	if ((p.buiten_profiel || []).length) html += `<p class="text-muted small">${__("Ook beoordeeld, buiten het functieprofiel")}: ${p.buiten_profiel.map((c) => `${esc(c.competentie)} ${c.score}%`).join(", ")}</p>`;
	if ((p.acties || []).length) {
		html += `<p style="margin-top:12px"><b>${__("Open vervolgacties")}</b></p><ul>`;
		html += p.acties.map((a) => `<li><a href="/desk/interview/${encodeURIComponent(a.gesprek)}">${esc(a.actie)}</a> · ${esc(a.wie_naam || a.wie)}${a.uiterlijk ? " · " + __("uiterlijk {0}", [frappe.datetime.str_to_user(a.uiterlijk)]) : ""}</li>`).join("");
		html += "</ul>";
	}
	if ((p.assessments || []).length) {
		html += `<p style="margin-top:12px"><b>${__("Assessments")}</b></p><ul>`;
		html += p.assessments.map((a) => `<li><a href="/desk/assessment/${encodeURIComponent(a.name)}">${esc(__(a.soort))}</a> · ${frappe.datetime.str_to_user(a.datum)} · ${a.uitslag ? esc(__(a.uitslag)) : __("nog geen uitslag")}${a.docstatus === 0 ? " (" + __("concept") + ")" : ""}</li>`).join("");
		html += "</ul>";
	}
	return html || `<p class="text-muted">${__("Nog geen beoordelingen.")}</p>`;
}
