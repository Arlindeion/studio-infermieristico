"""Explicit endpoint compatibility for routes migrated to native Blueprints."""

from types import MappingProxyType

PUBLIC_PAGE_ROUTES = (
    ('da_dove_parto', '/da-dove-parto'),
    ('homepage', '/'),
    ('chi_siamo', '/chi-sono'),
    ('faq', '/faq'),
    ('prestazioni', '/prestazioni-infermieristiche'),
    ('prima_della_nascita', '/corso-accompagnamento-nascita'),
    ('prima_della_nascita_legacy', '/prima-della-nascita'),
    ('consulenze_online', '/consulenze-online'),
    ('privacy', '/privacy'),
    ('condizioni_iscrizione_corsi', '/condizioni-iscrizione-corsi'),
    ('condizioni_consulenza_sonno', '/condizioni-consulenza-sonno'),
)
CONFIRMATION_ROUTES = (
    ('richiesta_azienda_conferma', '/aziende-e-gruppi/conferma'),
    ('course_interest_confirmation', '/iscrizione-corsi/interesse/conferma'),
    ('conferma_iscrizione_corso', '/iscrizione-corsi/conferma'),
    ('conferma_iscrizione_accompagnamento', '/iscrizione-accompagnamento/conferma'),
    ('conferma_call_sonno', '/prenota-call-sonno/conferma'),
    ('conferma', '/conferma'),
)

BLUEPRINT_ROUTES = MappingProxyType({
    'public_pages': PUBLIC_PAGE_ROUTES,
    'booking_confirmations': CONFIRMATION_ROUTES,
})
LEGACY_ENDPOINTS = MappingProxyType({
    f'{blueprint}.{name}': name
    for blueprint, routes in BLUEPRINT_ROUTES.items()
    for name, _ in routes
})


def legacy_endpoint(endpoint: str | None) -> str | None:
    """Normalize only explicitly migrated endpoints, never arbitrary prefixes."""
    return LEGACY_ENDPOINTS.get(endpoint, endpoint)
