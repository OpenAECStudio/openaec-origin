// Handboekpagina: bekijken op het intranet, een nieuwe versie uitbrengen en zien wie nog niet las.
frappe.ui.form.on("Handboekpagina", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.gepubliceerd) {
			frm.add_custom_button(__("Bekijk op het intranet"), () => window.open(`/intranet/h/${encodeURIComponent(frm.doc.name)}`, "_blank"));
		}
		if (!frm.doc.verplicht) return;
		frm.add_custom_button(__("Nieuwe versie"), () =>
			frappe.confirm(__("Een nieuwe versie uitbrengen? Iedereen die de pagina las, bevestigt dan opnieuw."), () =>
				frappe.call({ method: "openaec_bouw.handboek.nieuwe_versie", args: { naam: frm.doc.name }, freeze: true }).then(() => frm.reload_doc()),
			),
		);
		frm.add_custom_button(__("Wie las nog niet"), () =>
			frappe.call({ method: "openaec_bouw.handboek.nog_niet_gelezen", args: { naam: frm.doc.name } }).then((r) => {
				const mensen = r.message || [];
				frappe.msgprint({
					title: __("Nog niet gelezen: {0}", [mensen.length]),
					message: mensen.length ? mensen.map((m) => `${frappe.utils.escape_html(m.naam)} <small>${frappe.utils.escape_html(m.bedrijf)}</small>`).join("<br>") : __("Iedereen heeft deze versie gelezen."),
				});
			}),
		);
	},
});
