"""Pure tests of the exact old-to-new endpoint allowlist."""

import pytest

from endpoint_contract import BLUEPRINT_ROUTES, LEGACY_ENDPOINTS, legacy_endpoint


EXPECTED = {
    'public_pages.da_dove_parto': ('da_dove_parto', '/da-dove-parto'),
    'public_pages.homepage': ('homepage', '/'),
    'public_pages.chi_siamo': ('chi_siamo', '/chi-sono'),
    'public_pages.faq': ('faq', '/faq'),
    'public_pages.prestazioni': ('prestazioni', '/prestazioni-infermieristiche'),
    'public_pages.prima_della_nascita': ('prima_della_nascita', '/corso-accompagnamento-nascita'),
    'public_pages.prima_della_nascita_legacy': ('prima_della_nascita_legacy', '/prima-della-nascita'),
    'public_pages.consulenze_online': ('consulenze_online', '/consulenze-online'),
    'public_pages.privacy': ('privacy', '/privacy'),
    'public_pages.condizioni_iscrizione_corsi': ('condizioni_iscrizione_corsi', '/condizioni-iscrizione-corsi'),
    'public_pages.condizioni_consulenza_sonno': ('condizioni_consulenza_sonno', '/condizioni-consulenza-sonno'),
    'booking_confirmations.richiesta_azienda_conferma': ('richiesta_azienda_conferma', '/aziende-e-gruppi/conferma'),
    'booking_confirmations.course_interest_confirmation': ('course_interest_confirmation', '/iscrizione-corsi/interesse/conferma'),
    'booking_confirmations.conferma_iscrizione_corso': ('conferma_iscrizione_corso', '/iscrizione-corsi/conferma'),
    'booking_confirmations.conferma_iscrizione_accompagnamento': ('conferma_iscrizione_accompagnamento', '/iscrizione-accompagnamento/conferma'),
    'booking_confirmations.conferma_call_sonno': ('conferma_call_sonno', '/prenota-call-sonno/conferma'),
    'booking_confirmations.conferma': ('conferma', '/conferma'),
}


@pytest.mark.parametrize('endpoint, expected', EXPECTED.items())
def test_legacy_endpoint_is_preserved(endpoint, expected):
    assert legacy_endpoint(endpoint) == expected[0]
    assert legacy_endpoint(expected[0]) == expected[0]


@pytest.mark.parametrize('endpoint', [
    None, '', 'static', 'login', 'admin', 'prenota', 'prenota_call_sonno',
    'showcase.interest', 'nexi_course_sandbox.notification',
    'unknown.homepage', 'public_pages.prenota', 'booking_confirmations.admin',
])
def test_unrelated_or_unknown_endpoint_is_not_normalized(endpoint):
    assert legacy_endpoint(endpoint) == endpoint


def test_manifest_contains_exactly_original_unique_paths_and_names():
    actual = {
        f'{group}.{name}': (name, path)
        for group, routes in BLUEPRINT_ROUTES.items()
        for name, path in routes
    }
    assert actual == EXPECTED
    assert dict(LEGACY_ENDPOINTS) == {key: value[0] for key, value in EXPECTED.items()}
    assert len({path for _, path in actual.values()}) == len(actual)
    assert len({name for name, _ in actual.values()}) == len(actual)
