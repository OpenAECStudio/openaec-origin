// Weekstaat: een nieuwe week begint met de regels van de vorige; indienen, goedkeuren, afkeuren en heropenen.
frappe.ui.form.on("Weekstaat", {
	onload(frm) {
		if (!frm.is_new() || frm.doc.medewerker) return;
		frappe.call({ method: "openaec_bouw.uren.voorstel" }).then((r) => {
			const v = r.message || {};
			if (!v.medewerker) return;
			frm.set_value("medewerker", v.medewerker);
			frm.set_value("week_van", v.week_van);
			if (!(frm.doc.regels || []).length) {
				for (const regel of v.regels || []) frm.add_child("regels", regel);
				frm.refresh_field("regels");
			}
		});
	},
	refresh(frm) {
		if (frm.is_new()) return;
		const stap = (methode, args = {}) => frappe.call({ method: `openaec_bouw.uren.${methode}`, args: { naam: frm.doc.name, ...args }, freeze: true }).then(() => frm.reload_doc());
		const status = frm.doc.status;
		if (status === "Concept" || status === "Afgekeurd") {
			frm.add_custom_button(__("Indienen"), () => (frm.is_dirty() ? frm.save().then(() => stap("indien")) : stap("indien"))).addClass("btn-primary");
		}
		if (status === "Ingediend") {
			frm.add_custom_button(__("Goedkeuren"), () => stap("keur_goed")).addClass("btn-primary");
			frm.add_custom_button(__("Afkeuren"), () =>
				frappe.prompt([{ fieldname: "reden", label: __("Wat moet er anders"), fieldtype: "Small Text", reqd: 1 }], (w) => stap("keur_af", w), __("Afkeuren"), __("Afkeuren")),
			);
		}
		if (status === "Ingediend" || status === "Goedgekeurd") {
			frm.add_custom_button(__("Heropenen"), () => frappe.confirm(__("De weekstaat gaat terug naar concept. Een urenstaat die erbij hoort, vervalt."), () => stap("heropen")));
			frm.disable_save();
		}
		ritten_en_onkosten(frm);
		if (status === "Afgekeurd" && frm.doc.reden) {
			frm.dashboard.set_headline_alert(__("Afgekeurd: {0}", [frappe.utils.escape_html(frm.doc.reden)]), "red");
		} else if (frm.doc.contracturen) {
			const v = frm.doc.verschil;
			frm.dashboard.set_headline_alert(
				v === 0 ? __("De week klopt met het rooster") : v > 0 ? __("{0} uur meer dan het rooster", [format_number(v, null, 2)]) : __("{0} uur minder dan het rooster", [format_number(-v, null, 2)]),
				v === 0 ? "green" : "orange",
			);
		}
	},
});

// De ritten en onkosten van de week: een overzicht, en toevoegen zolang de week nog open is.
function ritten_en_onkosten(frm) {
	const open = frm.doc.status === "Concept" || frm.doc.status === "Afgekeurd";
	frappe.call({ method: "openaec_bouw.uren.bij_week", args: { naam: frm.doc.name } }).then((r) => {
		const v = r.message || {};
		const esc = frappe.utils.escape_html;
		const rij = (x, km) =>
			`<tr><td>${frappe.datetime.str_to_user(x.datum)}</td><td><a href="/desk/${frappe.router.slug(x.doctype)}/${encodeURIComponent(x.name)}">${esc(x.omschrijving || x.name)}</a></td>` +
			`<td>${esc(x.project || "")}</td><td class="text-right">${km ? format_number(x.kilometers, null, 1) + " km" : ""}</td><td class="text-right">${format_currency(x.bedrag)}</td><td>${esc(__(x.status))}</td></tr>`;
		const rijen = [...(v.ritten || []).map((x) => rij(x, true)), ...(v.kosten || []).map((x) => rij(x, false))];
		frm.get_field("overzicht_vergoeding").$wrapper.html(
			rijen.length
				? `<table class="table table-bordered table-sm"><thead><tr><th>${__("Datum")}</th><th>${__("Rit of kosten")}</th><th>${__("Project")}</th><th></th><th class="text-right">${__("Bedrag")}</th><th>${__("Status")}</th></tr></thead><tbody>${rijen.join("")}</tbody></table>`
				: `<p class="text-muted">${__("Deze week staan er geen ritten of onkosten.")}</p>`,
		);
		if (!open) return;
		const groep = __("Kilometers en onkosten");
		const dag = frappe.datetime.get_today() >= frm.doc.week_van && frappe.datetime.get_today() <= frappe.datetime.add_days(frm.doc.week_van, 6) ? frappe.datetime.get_today() : frm.doc.week_van;
		frm.add_custom_button(
			__("Rit toevoegen"),
			() => (v.via_reisaanvraag ? frappe.set_route("List", "Travel Request", { employee: frm.doc.medewerker }) : frappe.new_doc("Kilometerregistratie", { employee: frm.doc.medewerker, datum: dag, tarief_per_km: v.tarief })),
			groep,
		);
		frm.add_custom_button(__("Onkosten toevoegen"), () => frappe.new_doc("Onkosten", { employee: frm.doc.medewerker, datum: dag }), groep);
	});
}
