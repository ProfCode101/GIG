"""Sends text messages. DEVELOPMENT STAND-IN: it only prints the message in the server window."""

import logging

logger = logging.getLogger("uvicorn.error")


def send_sms(phone: str, message: str) -> None:
    logger.warning("[DEV SMS to %s] %s", phone, message)