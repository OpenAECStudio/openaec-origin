// Woningtype: de repository op de Git-server, met het moedermodel en de lagen van de opties (woning.zorg_voor_repo).
frappe.ui.form.on("Woningtype", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.model_repo) return;
		frm.add_custom_button(__("Repository op de Git-server"), () =>
			frappe.call({ method: "openaec_bouw.woning.zorg_voor_repo", args: { woningtype: frm.doc.name }, freeze: true }).then((r) => {
				const u = r.message || {};
				if (u.overgeslagen) return frappe.msgprint(__(u.overgeslagen));
				const regels = Object.entries(u.bestanden || {}).map(([pad, stand]) => `<li>${frappe.utils.escape_html(pad)}: ${__(stand)}</li>`);
				frappe.msgprint({
					title: u.aangemaakt ? __("Repository aangemaakt") : __("Repository bijgewerkt"),
					message: `<p>${frappe.utils.escape_html(u.repo)}</p>${regels.length ? `<ul>${regels.join("")}</ul>` : `<p>${__("Geen bestanden om te zetten: zet een model bij het type of een laag bij een optie.")}</p>`}`,
				});
			}),
		);
	},
});
