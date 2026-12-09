"""Brevo email client. Brevo is never called: httpx.post is replaced by a fake."""

import logging

import httpx
import pytest

from app.core.config import settings
from app.integrations import email_client

API_KEY = "xkeysib-test-key-should-never-be-logged"
OTP = "731904"


@pytest.fixture(autouse=True)
def brevo_settings(monkeypatch):
    monkeypatch.setattr(settings, "BREVO_API_KEY", API_KEY)
    monkeypatch.setattr(settings, "MAIL_FROM", "sender@example.com")
    monkeypatch.setattr(settings, "MAIL_FROM_NAME", "GIG")
    monkeypatch.setattr(settings, "EMAIL_DEBUG_CONSOLE", False)


@pytest.fixture
def fake_post(monkeypatch):
    """Replace httpx.post. Set .response or .error to choose what 'Brevo' does."""

    class FakePost:
        calls: list[dict] = []
        response = httpx.Response(201, json={"messageId": "<abc@smtp-relay.brevo.com>"})
        error: Exception | None = None

        def __call__(self, url, **kwargs):
            self.calls.append({"url": url, **kwargs})
            if self.error is not None:
                raise self.error
            return self.response

    fake = FakePost()
    fake.calls = []
    monkeypatch.setattr(email_client.httpx, "post", fake)
    return fake


def _assert_nothing_secret_logged(caplog):
    for record in caplog.records:
        text = record.getMessage()
        assert API_KEY not in text
        assert OTP not in text


def test_payload_shape(fake_post):
    assert email_client.send_otp_email("user@example.com", OTP, "verify_email") is True

    [call] = fake_post.calls
    assert call["url"] == "https://api.brevo.com/v3/smtp/email"
    assert call["headers"]["api-key"] == API_KEY
    assert call["timeout"] == 10
    payload = call["json"]
    assert payload["sender"] == {"email": "sender@example.com", "name": "GIG"}
    assert payload["to"] == [{"email": "user@example.com"}]
    assert payload["subject"] == "Verify your GIG email address"
    assert OTP in payload["textContent"]
    assert OTP in payload["htmlContent"]
    assert "10 minutes" in payload["textContent"]


def test_reset_email_uses_reset_wording(fake_post):
    email_client.send_otp_email("user@example.com", OTP, "reset_password")
    payload = fake_post.calls[0]["json"]
    assert payload["subject"] == "Your GIG password reset code"
    assert "password reset code is " + OTP in payload["textContent"]


def test_send_email_without_html_escapes_text(fake_post):
    email_client.send_email("user@example.com", "Hi", "a < b")
    assert fake_post.calls[0]["json"]["htmlContent"] == "<pre>a &lt; b</pre>"


@pytest.mark.parametrize("status", [400, 401, 429, 500, 503])
def test_error_status_is_logged_without_secrets(fake_post, caplog, status):
    fake_post.response = httpx.Response(status, json={"code": "some_error", "message": "boom"})
    caplog.set_level(logging.ERROR, logger="uvicorn.error")

    with pytest.raises(email_client.EmailSendError):
        email_client.send_email("user@example.com", "Code", f"Your code is {OTP}")
    assert email_client.send_otp_email("user@example.com", OTP, "verify_email") is False

    logged = caplog.text
    assert str(status) in logged
    assert "boom" in logged  # Brevo's error body is logged
    _assert_nothing_secret_logged(caplog)


def test_timeout_is_handled(fake_post, caplog):
    fake_post.error = httpx.ReadTimeout("timed out")
    caplog.set_level(logging.ERROR, logger="uvicorn.error")

    with pytest.raises(email_client.EmailSendError):
        email_client.send_email("user@example.com", "Code", OTP)
    assert email_client.send_otp_email("user@example.com", OTP, "reset_password") is False
    assert "timed out" in caplog.text
    _assert_nothing_secret_logged(caplog)


def test_connection_error_is_handled(fake_post):
    fake_post.error = httpx.ConnectError("no route")
    assert email_client.send_otp_email("user@example.com", OTP, "verify_email") is False


@pytest.mark.parametrize("missing", ["BREVO_API_KEY", "MAIL_FROM"])
def test_missing_config_is_a_clear_error(monkeypatch, fake_post, missing):
    monkeypatch.setattr(settings, missing, None)
    with pytest.raises(email_client.EmailConfigError, match=missing):
        email_client.send_email("user@example.com", "Hi", "text")
    assert fake_post.calls == []


def test_debug_console_prints_instead_of_sending(monkeypatch, fake_post, caplog):
    monkeypatch.setattr(settings, "EMAIL_DEBUG_CONSOLE", True)
    monkeypatch.setattr(settings, "BREVO_API_KEY", None)  # not needed in debug mode
    caplog.set_level(logging.WARNING, logger="uvicorn.error")

    assert email_client.send_otp_email("user@example.com", OTP, "verify_email") is True
    assert fake_post.calls == []
    assert OTP in caplog.text and "user@example.com" in caplog.text
