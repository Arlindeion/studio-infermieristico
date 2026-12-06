"""Invoice recipient snapshot for individual bookings."""
import re

# Key, label, maximum length and HTML autocomplete token.
BILLING_FIELDS = (
    ('first_name', 'Nome', 100, 'given-name'),
    ('last_name', 'Cognome', 100, 'family-name'),
    ('tax_id', 'Codice fiscale o identificativo fiscale estero', 32, 'off'),
    ('street', 'Indirizzo (via o piazza e numero civico)', 200, 'address-line1'),
    ('postal_code', 'CAP o codice postale', 12, 'postal-code'),
    ('city', 'Comune', 120, 'address-level2'),
    ('province', 'Provincia (sigla) o regione estera', 100, 'address-level1'),
    ('country', 'Stato di residenza', 80, 'country-name'),
)


class BillingError(ValueError):
    def __init__(self, key, message):
        super().__init__(message)
        self.field = 'billing_' + key


def read_billing_details(form):
    result = {}
    for key, label, limit, _ in BILLING_FIELDS:
        value = form.get('billing_' + key, '').strip()
        if not value or len(value) > limit:
            raise BillingError(key, f'Dati di fatturazione: verifica il campo «{label}».')
        result[key] = value
    if result['country'].casefold() in {'italia', 'italy', 'it'}:
        if not re.fullmatch(r'[0-9]{5}', result['postal_code']):
            raise BillingError('postal_code', 'Inserisci un CAP italiano di cinque cifre.')
        if not re.fullmatch(r'[A-Za-z]{2}', result['province']):
            raise BillingError('province', 'Inserisci la sigla della provincia italiana.')
        result['province'] = result['province'].upper()
        result['tax_id'] = result['tax_id'].upper()
        if not re.fullmatch(r'(?:[A-Z0-9]{16}|[0-9]{11})', result['tax_id']):
            raise BillingError('tax_id', 'Verifica il formato del codice fiscale italiano.')
    return result
