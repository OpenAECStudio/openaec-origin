// Meetpunt: de grafiek van de laatste dagen, en hoe een sensor of gebouwbeheersysteem waarden instuurt.
frappe.ui.form.on("Meetpunt", {
	refresh(frm) {
		if (frm.is_new()) return;
		const kleur = { "In orde": "green", "Te laag": "red", "Te hoog": "red", Stil: "orange", "Geen waarde": "gray" }[frm.doc.status];
		frm.dashboard.set_headline_alert(
			frm.doc.laatste_op ? __("{0} {1}, gemeten {2}", [format_number(frm.doc.laatste_waarde, null, 1), frm.doc.eenheid || "", frappe.datetime.prettyDate(frm.doc.laatste_op)]) : __("Er is nog geen waarde binnengekomen."),
			kleur,
		);
		frm.add_custom_button(__("Zo stuur je waarden in"), () =>
			frappe.msgprint({
				title: __("Waarden insturen"),
				message: `<p>${__("Stuur een POST naar dit adres, met de sleutel van dit meetpunt:")}</p>
					<pre>${frappe.utils.escape_html(`${window.location.origin}/api/method/openaec_bouw.meetpunten.meet\n\n{"sleutel": "${frm.doc.sleutel}", "waarde": 21.4}`)}</pre>
					<p class="text-muted">${__("Wie de sleutel heeft, kan alleen dit meetpunt vullen. Een reeks in één keer gaat naar meet_reeks, met waarden als lijst van tijd en waarde.")}</p>`,
			}),
		);
		const teken = (dagen) =>
			frappe.call({ method: "openaec_bouw.meetpunten.reeks", args: { meetpunt: frm.doc.name, dagen } }).then((r) => {
				const d = r.message;
				const $vak = frm.dashboard.add_section("", __("Laatste {0} dagen", [dagen]));
				if (!d.punten.length) return $vak.html(`<div class="text-muted">${__("Geen waarden in deze periode.")}</div>`);
				const grenzen = [];
				if (frm.doc.bewaak_onder) grenzen.push({ label: __("Ondergrens"), value: frm.doc.ondergrens });
				if (frm.doc.bewaak_boven) grenzen.push({ label: __("Bovengrens"), value: frm.doc.bovengrens });
				$vak.html(`<div class="text-muted">${__("{0} waarden; laagste {1}, hoogste {2}, gemiddeld {3}", [d.aantal, d.min, d.max, d.gemiddeld])}</div><div class="meetpunt-grafiek"></div>`);
				new frappe.Chart($vak.find(".meetpunt-grafiek")[0], {
					type: "line",
					height: 240,
					data: { labels: d.punten.map((p) => frappe.datetime.str_to_user(p.tijd).slice(0, 16)), datasets: [{ name: frm.doc.eenheid || frm.doc.grootheid, values: d.punten.map((p) => p.waarde) }], yMarkers: grenzen },
					lineOptions: { hideDots: 1, regionFill: 1 },
					axisOptions: { xIsSeries: 1 },
				});
			});
		teken(7);
	},
});
