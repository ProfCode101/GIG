"""shurjoPay sandbox adapter; shared test credentials require no merchant account."""
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from app.core.config import settings

BASE = 'https://sandbox.shurjopayment.com/api'


def request(path, data, token=None):
    try:
        headers = {'Accept': 'application/json'}
        if token:
            headers['Authorization'] = f'Bearer {token}'
        with httpx.Client(timeout=25) as client:
            response = client.post(BASE + path, json=data, headers=headers)
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, 'shurjoPay sandbox is unavailable; check payment status before retrying') from None


def authenticate():
    result = request('/get_token', {'username': settings.SHURJOPAY_USERNAME, 'password': settings.SHURJOPAY_PASSWORD})
    if not isinstance(result, dict) or not result.get('token') or not result.get('store_id'):
        raise HTTPException(502, 'Could not authenticate with shurjoPay sandbox')
    return result


def merchant_order_id(payment):
    return f'{settings.SHURJOPAY_PREFIX}{payment.id.hex}'


def checkout_url_valid(url):
    if not isinstance(url, str):
        return False
    parsed = urlsplit(url)
    return (parsed.scheme == 'https' and parsed.hostname in {
        'sandbox.shurjopayment.com', 'sandbox.securepay.shurjopayment.com'
    } and not parsed.username and not parsed.password and parsed.port in {None, 443})


def initiate(payment, user, auth, client_ip):
    callback = settings.PAYMENT_BACKEND_URL + '/payments/return'
    result = request('/secret-pay', {
        'prefix': settings.SHURJOPAY_PREFIX, 'token': auth['token'], 'store_id': auth['store_id'],
        'return_url': callback, 'cancel_url': callback,
        'amount': f'{Decimal(payment.amount_poisha) / 100:.2f}', 'currency': 'BDT',
        'order_id': merchant_order_id(payment), 'customer_name': user.full_name,
        'customer_email': user.email, 'customer_phone': user.mobile_e164,
        'customer_address': 'Dhaka', 'customer_city': 'Dhaka', 'customer_country': 'BD',
        'client_ip': client_ip,
    }, auth['token'])
    if (not isinstance(result, dict) or not checkout_url_valid(result.get('checkout_url'))
            or not isinstance(result.get('sp_order_id'), str) or not result['sp_order_id']):
        raise HTTPException(502, 'Sandbox checkout could not be started')
    return result


def validate(order_id):
    auth = authenticate()
    result = request('/verification', {'order_id': order_id}, auth['token'])
    if not isinstance(result, list):
        raise HTTPException(502, 'Invalid shurjoPay verification response')
    return next((row for row in result if isinstance(row, dict) and row.get('order_id') == order_id), {})


def matches(data, payment):
    try:
        amount = Decimal(str(data['amount'])) * 100
        return (data.get('order_id') == payment.aggregator_session_id
                and data.get('customer_order_id') == payment.idempotency_key
                and data.get('currency') == 'BDT'
                and amount.is_finite() and amount == payment.amount_poisha)
    except (KeyError, InvalidOperation, ValueError):
        return False


def verified(data, payment):
    return matches(data, payment) and str(data.get('sp_code')) == '1000'
