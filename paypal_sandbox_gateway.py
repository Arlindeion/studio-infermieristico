"""PayPal Orders v2 transport restricted to the sandbox host."""

import base64
from decimal import Decimal, InvalidOperation
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


SANDBOX_API = 'https://api-m.sandbox.paypal.com'
ORDER_ID = re.compile(r'^[A-Z0-9]{10,30}$')


class PayPalError(Exception):
    def __init__(self, status=None):
        super().__init__('PayPal sandbox request failed')
        self.status = status


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def amount_in_cents(value):
    try:
        if not isinstance(value, str):
            raise PayPalError()
        amount = Decimal(value)
        if not amount.is_finite() or amount <= 0 or amount * 100 != int(amount * 100):
            raise PayPalError()
        return int(amount * 100)
    except (InvalidOperation, TypeError, ValueError, OverflowError):
        raise PayPalError() from None


class PayPalSandboxClient:
    def __init__(self, client_id, client_secret):
        if not client_id or not client_secret:
            raise PayPalError()
        self.client_id = client_id
        self.client_secret = client_secret

    def _request(self, method, path, body=None, headers=None):
        request = Request(SANDBOX_API + path, data=body, method=method, headers={
            'Accept': 'application/json', **(headers or {}),
        })
        try:
            with build_opener(NoRedirect()).open(request, timeout=15) as response:
                raw = response.read(262145)
            if len(raw) > 262144:
                raise PayPalError()
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise PayPalError()
            return result
        except HTTPError as error:
            raise PayPalError(error.code) from None
        except (URLError, TimeoutError, OSError, ValueError):
            raise PayPalError() from None

    def authenticate(self):
        credentials = base64.b64encode(f'{self.client_id}:{self.client_secret}'.encode()).decode()
        result = self._request('POST', '/v1/oauth2/token', b'grant_type=client_credentials', {
            'Authorization': 'Basic ' + credentials,
            'Content-Type': 'application/x-www-form-urlencoded',
        })
        token = result.get('access_token')
        if not isinstance(token, str) or not token:
            raise PayPalError()
        return token

    def _order_request(self, method, path, payload=None, request_id=None):
        headers = {
            'Authorization': 'Bearer ' + self.authenticate(),
            'Content-Type': 'application/json', 'Prefer': 'return=representation',
        }
        if request_id:
            headers['PayPal-Request-Id'] = request_id
        body = json.dumps(payload).encode() if payload is not None else None
        return self._request(method, path, body, headers)

    def create_order(self, reference, cents, origin, checkout_path):
        return self._order_request('POST', '/v2/checkout/orders', {
            'intent': 'CAPTURE',
            'purchase_units': [{
                'reference_id': reference, 'custom_id': reference,
                'description': 'Prova consulenza sonno',
                'amount': {'currency_code': 'EUR', 'value': f'{cents // 100}.{cents % 100:02d}'},
            }],
            'payment_source': {'paypal': {'experience_context': {
                'locale': 'it-IT', 'shipping_preference': 'NO_SHIPPING',
                'user_action': 'PAY_NOW',
                'return_url': origin + checkout_path + '?returned=1',
                'cancel_url': origin + checkout_path,
            }}},
        }, reference + '-create')

    def get_order(self, order_id):
        if not isinstance(order_id, str) or not ORDER_ID.fullmatch(order_id):
            raise PayPalError()
        return self._order_request('GET', '/v2/checkout/orders/' + order_id)

    def capture_order(self, order_id, reference):
        if not isinstance(order_id, str) or not ORDER_ID.fullmatch(order_id):
            raise PayPalError()
        return self._order_request('POST', '/v2/checkout/orders/' + order_id + '/capture', {}, reference + '-capture')
