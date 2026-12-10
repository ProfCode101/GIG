"""Sends email through Brevo's transactional HTTP API (no SMTP).

Set EMAIL_DEBUG_CONSOLE=true to print emails in the server window instead of sending them.
Logs never contain the API key or an OTP code: on a failed send only the HTTP status and
Brevo's error body are logged.
"""

import html as html_lib
import logging
from typing import Literal

import httpx

from app.core.config import settings

logger = logging.getLogger("uvicorn.error")

BREVO_SEND_URL = "https://api.brevo.com/v3/smtp/email"
TIMEOUT_SECONDS = 10.0
_MAX_LOGGED_BODY = 500

OtpPurpose = Literal["verify_email", "reset_password"]


class EmailError(Exception):
    """Base class for email problems. Messages are safe to log (no codes, no keys)."""


class EmailConfigError(EmailError):
    """Brevo settings are missing from .env."""


class EmailSendError(EmailError):
    """Brevo refused the email, failed, or did not answer in time."""


def check_email_config() -> None:
    """Raise a clear error if real sending is on but its settings are missing."""
    if settings.EMAIL_DEBUG_CONSOLE:
        return
    missing = [name for name in ("BREVO_API_KEY", "MAIL_FROM") if not getattr(settings, name)]
    if missing:
        raise EmailConfigError(
            f"Email is not configured: set {' and '.join(missing)} in backend/.env "
            "(or EMAIL_DEBUG_CONSOLE=true to print emails instead of sending them)."
        )


def send_email(to: str, subject: str, text: str, html: str | None = None) -> None:
    """Send one email. Raises EmailConfigError or EmailSendError on failure."""
    check_email_config()

    if settings.EMAIL_DEBUG_CONSOLE:
        logger.warning("[DEV EMAIL to %s] %s\n%s", to, subject, text)
        return

    payload = {
        "sender": {"email": settings.MAIL_FROM, **({"name": settings.MAIL_FROM_NAME} if settings.MAIL_FROM_NAME else {})},
        "to": [{"email": to}],
        "subject": subject,
        "textContent": text,
        "htmlContent": html if html is not None else f"<pre>{html_lib.escape(text)}</pre>",
    }
    headers = {
        "api-key": settings.BREVO_API_KEY,
        "accept": "application/json",
        "content-type": "application/json",
    }

    try:
        response = httpx.post(BREVO_SEND_URL, json=payload, headers=headers, timeout=TIMEOUT_SECONDS)
    except httpx.TimeoutException as exc:
        logger.error("Brevo email send timed out after %ss", TIMEOUT_SECONDS)
        raise EmailSendError("Email provider timed out") from exc
    except httpx.HTTPError as exc:
        logger.error("Brevo email send failed: %s", type(exc).__name__)
        raise EmailSendError("Email provider unreachable") from exc

    if response.status_code >= 400:
        body = response.text[:_MAX_LOGGED_BODY]
        if response.status_code == 429:
            logger.error("Brevo rate limit reached (daily sending limit?): status=429 body=%s", body)
        else:
            logger.error("Brevo email send failed: status=%s body=%s", response.status_code, body)
        raise EmailSendError(f"Email provider returned {response.status_code}")


_OTP_TEXT = {
    "verify_email": (
        "Verify your GIG email address",
        "Your GIG email verification code is {code}.",
        "If you did not create a GIG account, you can ignore this email.",
    ),
    "reset_password": (
        "Your GIG password reset code",
        "Your GIG password reset code is {code}.",
        "If you did not ask to reset your password, ignore this email. Your password will not change.",
    ),
}


def build_otp_email(otp: str, purpose: OtpPurpose, ttl_minutes: int = 10) -> tuple[str, str, str]:
    """Return (subject, text, html) for an OTP email."""
    subject, line, footer = _OTP_TEXT[purpose]
    text = f"{line.format(code=otp)}\nIt expires in {ttl_minutes} minutes.\n\n{footer}"
    html = (
        '<div style="font-family:Arial,sans-serif;color:#063830;max-width:480px">'
        f"<p>{html_lib.escape(line.format(code='').rstrip(' .'))}:</p>"
        f'<p style="font-size:28px;font-weight:bold;letter-spacing:6px">{html_lib.escape(otp)}</p>'
        f"<p>It expires in {ttl_minutes} minutes.</p>"
        f'<p style="color:#526d65;font-size:12px">{html_lib.escape(footer)}</p>'
        "</div>"
    )
    return subject, text, html


def send_otp_email(to: str, otp: str, purpose: OtpPurpose, ttl_minutes: int = 10) -> bool:
    """Send an OTP email. Safe to run as a background task: never raises, returns success.

    The failure (status and Brevo's error body) is already logged by send_email.
    """
    subject, text, html = build_otp_email(otp, purpose, ttl_minutes)
    try:
        send_email(to, subject, text, html)
        return True
    except EmailConfigError as exc:
        logger.error("%s", exc)
    except EmailSendError:
        pass
    return False


def send_notice_email(to: str, subject: str, text: str) -> bool:
    """Send a plain notice (e.g. 'your password changed'). Never raises."""
    try:
        send_email(to, subject, text)
        return True
    except EmailConfigError as exc:
        logger.error("%s", exc)
    except EmailSendError:
        pass
    return False
