"""Server-side verification of PayPal payments (REST v1 Payments API, used by checkout.js)."""
import base64
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from decimal import Decimal, InvalidOperation

from django.conf import settings

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 10


class PayPalError(Exception):
    """PayPal could not be reached or returned an error."""


def _request(url, headers, data=None):
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except (urllib.error.URLError, ValueError) as exc:
        raise PayPalError(str(exc)) from exc


def _access_token():
    if not settings.PAYPAL_CLIENT_ID or not settings.PAYPAL_CLIENT_SECRET:
        raise PayPalError('PAYPAL_CLIENT_ID / PAYPAL_CLIENT_SECRET are not configured')
    credentials = f'{settings.PAYPAL_CLIENT_ID}:{settings.PAYPAL_CLIENT_SECRET}'.encode()
    body = _request(
        f'{settings.PAYPAL_API_BASE}/v1/oauth2/token',
        headers={
            'Authorization': 'Basic ' + base64.b64encode(credentials).decode(),
            'Content-Type': 'application/x-www-form-urlencoded',
        },
        data=b'grant_type=client_credentials',
    )
    token = body.get('access_token')
    if not token:
        raise PayPalError('No access_token in PayPal response')
    return token


def fetch_payment(payment_id):
    token = _access_token()
    return _request(
        f'{settings.PAYPAL_API_BASE}/v1/payments/payment/{urllib.parse.quote(payment_id, safe="")}',
        headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'},
    )


def payment_matches_order(payment, order):
    """True only if the PayPal payment is approved and pays exactly this order in USD."""
    if not isinstance(payment, dict) or payment.get('state') != 'approved':
        return False
    for tx in payment.get('transactions') or []:
        amount = tx.get('amount') or {}
        try:
            total = Decimal(str(amount.get('total')))
        except (InvalidOperation, TypeError):
            continue
        if (total == order.price
                and amount.get('currency') == 'USD'
                and str(tx.get('custom')) == str(order.pk)):
            return True
    return False


def verify_payment(payment_id, order):
    """Fetch the payment from PayPal and check it against the order. Raises PayPalError on API failure."""
    payment = fetch_payment(payment_id)
    ok = payment_matches_order(payment, order)
    if not ok:
        logger.warning('PayPal payment %s does not match order %s', payment_id, order.pk)
    return ok
