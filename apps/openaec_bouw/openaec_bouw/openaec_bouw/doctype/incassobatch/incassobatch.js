// Incassobatch: het bestand voor de bank maken, de betalingen boeken als de bank heeft geïnd, en een storno verwerken.
frappe.ui.form.on("Incassobatch", {
	refresh(frm) {
		if (frm.is_new()) return;
		const roep = (functie, args) => frappe.call({ method: `openaec_bouw.incasso.${functie}`, args: { naam: frm.doc.name, ...args }, freeze: true });
		const status = frm.doc.status;
		if (status !== "Concept") frm.disable_save();
		if (status === "Concept" || status === "Aangeboden") {
			frm.add_custom_button(status === "Concept" ? __("Bestand voor de bank maken") : __("Bestand opnieuw ophalen"), () =>
				roep("bestand").then((r) => {
					const adres = URL.createObjectURL(new Blob([r.message.inhoud], { type: "application/xml" }));
					const link = document.createElement("a");
					link.href = adres;
					link.download = r.message.naam;
					document.body.appendChild(link);
					link.click();
					link.remove();
					URL.revokeObjectURL(adres);
					frappe.show_alert({ message: __("{0} incasso's, samen {1}. Bied het bestand aan bij je bank.", [r.message.aantal, format_currency(r.message.totaal, "EUR")]), indicator: "green" });
					frm.reload_doc();
				}),
			).addClass(status === "Concept" ? "btn-primary" : "");
			frm.add_custom_button(__("Laten vervallen"), () => frappe.confirm(__("De batch vervalt en de facturen kunnen in een nieuwe batch."), () => roep("vervalt").then(() => frm.reload_doc())));
		}
		if (status === "Aangeboden") {
			frm.add_custom_button(__("De bank heeft geïnd: betalingen boeken"), () =>
				frappe.confirm(__("Per factuur wordt de betaling geboekt op de incassodatum."), () => roep("verwerk").then(() => frm.reload_doc())),
			).addClass("btn-primary");
		}
		if (status === "Verwerkt" && frm.doc.regels.some((r) => r.status === "Geïnd")) {
			frm.add_custom_button(__("Storno verwerken"), () =>
				frappe.prompt(
					[
						{ fieldname: "factuur", label: __("Verkoopfactuur"), fieldtype: "Select", reqd: 1, options: frm.doc.regels.filter((r) => r.status === "Geïnd").map((r) => r.factuur) },
						{ fieldname: "reden", label: __("Reden van de storno"), fieldtype: "Data" },
					],
					(w) => roep("storneer", w).then(() => frm.reload_doc()),
					__("Storno verwerken"),
					__("Storneren"),
				),
			);
		}
	},
});
