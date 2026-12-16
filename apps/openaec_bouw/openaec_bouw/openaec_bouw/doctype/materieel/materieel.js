// Materieel: uitgeven en terugnemen vanaf het formulier, de sticker afdrukken, en bovenaan de stand van de keuring.
frappe.ui.form.on("Materieel", {
	refresh(frm) {
		if (frm.is_new()) return;
		const roep = (methode, args = {}) => frappe.call({ method: `openaec_bouw.materieel.${methode}`, args: { materieel: frm.doc.name, ...args }, freeze: true }).then(() => frm.reload_doc());
		if (frm.doc.status === "Uitgegeven") {
			frm.add_custom_button(__("Terugnemen"), () => roep("neem_terug")).addClass("btn-primary");
		} else if (frm.doc.status === "Beschikbaar") {
			frm.add_custom_button(__("Uitgeven"), () =>
				frappe.prompt(
					[
						{ fieldname: "project", label: __("Project"), fieldtype: "Link", options: "Project" },
						{ fieldname: "medewerker", label: __("Medewerker"), fieldtype: "Link", options: "Employee" },
						{ fieldname: "klant", label: __("Verhuren aan klant"), fieldtype: "Link", options: "Customer" },
						{ fieldname: "datum", label: __("Vanaf"), fieldtype: "Date", default: frappe.datetime.get_today() },
					],
					(w) => roep("geef_uit", w),
					__("Uitgeven"),
					__("Uitgeven"),
				),
			).addClass("btn-primary");
		}
		frm.add_custom_button(__("Sticker afdrukken"), () => window.open(`/etiketten?soort=g&namen=${encodeURIComponent(frm.doc.name)}`));
		frm.add_custom_button(__("Uitgiftes"), () => frappe.set_route("List", "Materieeluitgifte", { materieel: frm.doc.name }));
		const k = frm.doc.keuring_status;
		if (k && k !== "Geldig") {
			const tot = frm.doc.keuring_tot ? " " + __("(tot {0})", [frappe.datetime.str_to_user(frm.doc.keuring_tot)]) : "";
			frm.dashboard.set_headline_alert(__("Keuring: {0}", [__(k)]) + tot, k === "Verloopt binnenkort" || k === "Niet gekeurd" ? "orange" : "red");
		}
	},
});
