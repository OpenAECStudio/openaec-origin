"""De velden van Z gaan van het bedrijf af vóórdat de fixtures lopen (0.14.3).

`neem_z_over` staat ook in `after_migrate`, maar dat is op een omgeving met Y en Z te laat: het vastleggen van de
fixtures komt eerder, en elk eigen veld dat daar op het bedrijf wordt bewaard, laat Frappe de tabel bijwerken. Die
heeft dan geen ruimte voor een kolom erbij ("Row size too large") en de migratie stopt voordat `after_migrate` loopt.
Deze patch draait na het synchroniseren van de doctypes (Bedrijfsinstellingen bestaat dan) en vóór de fixtures.

Op een omgeving zonder die kolommen doet hij niets.
"""

from openaec_bouw import bedrijfsinstellingen


def execute():
	bedrijfsinstellingen.neem_z_over()
