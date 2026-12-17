// Websitevariant: beginnen met het sjabloon van de app, en hoe de Git-server na een push publiceert.
frappe.ui.form.on("Websitevariant", {
	refresh(frm) {
		frm.add_custom_button(__("Begin met het standaardsjabloon"), () =>
			frappe.call({ method: "openaec_bouw.website.standaardsjabloon" }).then((r) => {
				const zet = () => {
					frm.set_value("sjabloon", r.message.sjabloon);
					frm.set_value("stijl", r.message.stijl);
				};
				if (frm.doc.sjabloon) frappe.confirm(__("Het sjabloon en de stijl die er nu staan, worden vervangen."), zet);
				else zet();
			}),
		);
		if (frm.is_new()) return;
		if (frm.doc.melding) frm.dashboard.set_headline_alert(frappe.utils.escape_html(frm.doc.melding), "red");
		frm.add_custom_button(__("Zo publiceer je"), () =>
			frappe.msgprint({
				title: __("Publiceren na een push"),
				message: `<p>${__("Laat de Git-server na een push een POST sturen naar dit adres, met het sjabloon, de stijl en de sleutel van deze variant:")}</p>
					<pre>${frappe.utils.escape_html(`${window.location.origin}/api/method/openaec_bouw.website.publiceer\n\n{"sleutel": "${frm.doc.sleutel}", "sjabloon": "<inhoud van pagina.html>", "stijl": "<inhoud van stijl.css>", "versie": "<commit>"}`)}</pre>
					<p class="text-muted">${__("Een sjabloon dat een fout geeft, wordt geweigerd; de vorige versie blijft staan. Het sjabloon kan geen scripts draaien en ziet alleen de gegevens van de pagina.")}</p>`,
			}),
		);
	},
});
