// De kopjes in de werkruimte Bouwbedrijf staan als tekst in de indeling; Frappe vertaalt die niet. Hier wel: de
// werkruimte is in het Nederlands geschreven en volgt de taal van de gebruiker, net als de rest van de app.
(() => {
	const KOPPEN = { Vandaag: __("Vandaag"), "Administratie en stamgegevens": __("Administratie en stamgegevens") };
	function vertaal() {
		document.querySelectorAll(".layout-main-section .ce-header b, .layout-main-section .ce-header .h4").forEach((kop) => {
			const tekst = kop.childElementCount ? null : kop.textContent.trim();
			if (tekst && KOPPEN[tekst] && KOPPEN[tekst] !== tekst) kop.textContent = KOPPEN[tekst];
		});
	}
	// De werkruimte tekent zichzelf na het wisselen van pagina; een paar keer kijken is genoeg.
	frappe.router.on("change", () => [300, 900, 2000, 4000].forEach((wacht) => setTimeout(vertaal, wacht)));
})();
