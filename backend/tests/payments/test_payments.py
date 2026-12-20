from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4
import pytest
from fastapi import HTTPException
from app.integrations import payment as gateway
from app.modules.payments import service


@pytest.fixture
def payment():
    return SimpleNamespace(id=uuid4(), job_id=uuid4(), amount_poisha=102000, status='pending', aggregator_session_id='NOK-test-order', idempotency_key='NOK-local-order')


def valid(payment):
    return {'sp_code': '1000', 'order_id': payment.aggregator_session_id, 'customer_order_id': payment.idempotency_key, 'amount': '1020.00', 'currency': 'BDT', 'method': 'bkash'}


@pytest.mark.parametrize('field,value', [('amount', '1'), ('amount', 'NaN'), ('currency', 'USD'), ('order_id', 'forged'), ('customer_order_id', 'another-job'), ('sp_code', '1001')])
def test_rejects_unverified_funding(payment, field, value):
    data = {**valid(payment), field: value}
    assert not gateway.verified(data, payment)


def test_accepts_validated_repeat(payment):
    assert gateway.verified(valid(payment), payment)
    assert gateway.verified({**valid(payment), 'sp_code': 1000}, payment)


@pytest.mark.parametrize('succeeded', [True, False])
def test_duplicate_or_forged_callback_does_not_post_money(monkeypatch, payment, succeeded):
    payment.status = 'succeeded' if succeeded else 'pending'
    db = MagicMock()
    db.get.return_value = payment
    db.scalar.side_effect = [payment, SimpleNamespace(id=payment.job_id), payment]
    monkeypatch.setattr(gateway, 'validate', lambda _: valid(payment) if succeeded else {**valid(payment), 'amount': '1'})
    transfer = MagicMock()
    monkeypatch.setattr(service, 'transfer', transfer)
    service.process(db, {'order_id': payment.aggregator_session_id})
    transfer.assert_not_called()
    db.commit.assert_called_once()
    assert payment.status == ('succeeded' if succeeded else 'pending')


def test_unknown_reference_rejected():
    with pytest.raises(HTTPException) as exc:
        service.process(MagicMock(), {'order_id': ''})
    assert exc.value.status_code == 400


def test_verified_payment_funds_job_and_creates_receipt(monkeypatch, payment):
    payment.client_user_id, payment.escrow_id = uuid4(), uuid4()
    payment.escrow_amount_poisha, payment.gateway_charge_poisha = 100000, 2000
    job = SimpleNamespace(id=payment.job_id, status='posted')
    escrow = SimpleNamespace(status='pending_funding')
    db = MagicMock()
    db.get.return_value = payment
    db.scalar.side_effect = [payment, job, payment, escrow, None]
    monkeypatch.setattr(gateway, 'validate', lambda _: valid(payment))
    monkeypatch.setattr(service, 'account', lambda *args, **kwargs: object())
    transfer = MagicMock(return_value=uuid4())
    monkeypatch.setattr(service, 'transfer', transfer)
    service.process(db, {'order_id': payment.aggregator_session_id})
    assert job.status == 'funded'
    assert escrow.held_poisha == escrow.deposited_poisha == 100000
    assert payment.status == 'succeeded'
    assert [call.args[2] for call in transfer.call_args_list] == ['DEPOSIT', 'GATEWAY_CHARGE', 'HOLD']
    assert [call.args[-1] for call in transfer.call_args_list] == [102000, 2000, 100000]
    assert db.add.call_args.args[0].kind == 'client_payment'
    db.commit.assert_called_once()


@pytest.mark.parametrize('code,status', [('1001', 'failed'), ('1002', 'cancelled')])
def test_authoritative_failure_allows_retry(monkeypatch, payment, code, status):
    db = MagicMock()
    db.scalar.side_effect = [payment, SimpleNamespace(id=payment.job_id), payment]
    monkeypatch.setattr(gateway, 'validate', lambda _: {**valid(payment), 'sp_code': code})
    service.process(db, {'order_id': payment.aggregator_session_id})
    assert payment.status == status
    db.commit.assert_called_once()


@pytest.mark.parametrize('url,expected', [
    ('https://sandbox.securepay.shurjopayment.com/spaycheckout/?token=test', True),
    ('https://sandbox.shurjopayment.com/checkout', True),
    ('https://sandbox.shurjopayment.com.evil.test/checkout', False),
    ('http://sandbox.shurjopayment.com/checkout', False),
    ('https://evil.test', False),
])
def test_checkout_redirect_restricted_to_sandbox(url, expected):
    assert gateway.checkout_url_valid(url) is expected


def test_verification_uses_authenticated_server_request(monkeypatch):
    monkeypatch.setattr(gateway, 'authenticate', lambda: {'token': 'test-token'})
    request = MagicMock(return_value=[{'order_id': 'other'}, {'order_id': 'expected', 'sp_code': '1000'}])
    monkeypatch.setattr(gateway, 'request', request)
    assert gateway.validate('expected')['sp_code'] == '1000'
    request.assert_called_once_with('/verification', {'order_id': 'expected'}, 'test-token')


def test_initiation_sends_local_reference_and_return_url(monkeypatch, payment):
    from app.core.config import settings
    user = SimpleNamespace(full_name='Test Client', email='test@example.com', mobile_e164='+8801700000000')
    result = {'checkout_url': 'https://sandbox.securepay.shurjopayment.com/checkout', 'sp_order_id': 'NOK-order'}
    request = MagicMock(return_value=result)
    monkeypatch.setattr(gateway, 'request', request)
    assert gateway.initiate(payment, user, {'token': 'token', 'store_id': 1}, '127.0.0.1') == result
    path, data, token = request.call_args.args
    assert path == '/secret-pay'
    assert data['order_id'] == gateway.merchant_order_id(payment)
    assert data['amount'] == '1020.00'
    assert data['return_url'] == settings.PAYMENT_BACKEND_URL + '/payments/return'
    assert token == 'token'
