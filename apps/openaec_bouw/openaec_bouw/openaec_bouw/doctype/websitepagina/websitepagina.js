// Websitepagina: waar de pagina staat, en of de website van het bedrijf te zien is.
frappe.ui.form.on("Websitepagina", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.bedrijf) return;
		frappe.call({ method: "openaec_bouw.website.adres_van", args: { bedrijf: frm.doc.bedrijf } }).then((r) => {
			const w = r.message;
			if (!w.aan || !w.adres) return frm.dashboard.set_headline_alert(__("De website van {0} staat uit. Zet haar aan in de Bedrijfsinstellingen, onder Website.", [frm.doc.bedrijf]), "orange");
			const adres = w.adres + (frm.doc.voorpagina ? "" : "/" + frm.doc.adres);
			if (!frm.doc.gepubliceerd) return frm.dashboard.set_headline_alert(__("Deze pagina is nog niet gepubliceerd; een bezoeker ziet haar niet."), "orange");
			frm.add_custom_button(__("Bekijken"), () => window.open(adres));
			frm.dashboard.set_headline_alert(__("Te zien op {0}", [`<a href="${adres}" target="_blank">${frappe.utils.escape_html(adres)}</a>`]), "green");
		});
	},
});
