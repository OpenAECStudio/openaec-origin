// Projectbewaking: de cijfers opnieuw ophalen, en bovenaan of het project binnen het budget blijft.
frappe.ui.form.on("Projectbewaking", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Concept") {
			frm.add_custom_button(__("Cijfers ophalen"), () => frm.save());
		}
		const over = frm.doc.afwijking_totaal;
		if (frm.doc.budget_totaal) {
			frm.dashboard.set_headline_alert(
				over < 0 ? __("De prognose gaat {0} over het budget", [format_currency(-over)]) : __("De prognose blijft {0} binnen het budget", [format_currency(over)]),
				over < 0 ? "red" : "green",
			);
		}
	},
});
