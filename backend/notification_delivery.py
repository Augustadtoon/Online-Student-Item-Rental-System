"""Optional SMTP and Twilio delivery for in-app notifications."""

import base64
import logging
import os
import smtplib
from email.message import EmailMessage
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import streamlit as st

from backend.database import get_connection

logger = logging.getLogger(__name__)
DELIVERY_TIMEOUT_SECONDS = 10


def _setting(name: str, default: str = "") -> str:
    """Read a delivery setting from environment variables or Streamlit secrets."""
    value = os.environ.get(name)
    if value is None:
        try:
            value = st.secrets.get(name)
        except Exception:
            value = None
    return str(value if value is not None else default).strip()


def _gmail_settings() -> tuple[str, str]:
    """Return the configured Gmail sender and app password, if available."""
    return _setting("SCHOOL_BORROWING_GMAIL_ADDRESS"), _setting(
        "SCHOOL_BORROWING_GMAIL_APP_PASSWORD"
    )


def is_smtp_configured() -> bool:
    """Return True when SMTP email delivery has the required settings configured."""
    gmail_address, gmail_app_password = _gmail_settings()
    return bool(
        (gmail_address and gmail_app_password)
        or (_setting("SCHOOL_BORROWING_SMTP_HOST") and _setting("SCHOOL_BORROWING_SMTP_FROM"))
    )


def send_password_reset_email(recipient: str, full_name: str, code: str) -> bool:
    """Send a password-reset verification code to the user's Gmail/email if SMTP is active."""
    if not is_smtp_configured() or not recipient.strip():
        return False
    subject = "School Item Borrowing System — Password Reset Code"
    body = (
        f"Hello {full_name},\n\n"
        f"Your password reset verification code is: {code}\n\n"
        "This code expires in 15 minutes. If you did not request a password reset, "
        "you can ignore this email.\n"
    )
    return _send_email(recipient.strip(), subject, body)


def _send_email(recipient: str, title: str, message: str) -> bool:
    gmail_address, gmail_app_password = _gmail_settings()
    gmail_mode = bool(gmail_address and gmail_app_password)
    host = _setting("SCHOOL_BORROWING_SMTP_HOST", "smtp.gmail.com" if gmail_mode else "")
    if not host:
        logger.warning(
            "Email delivery is disabled; configure Gmail app-password settings "
            "or SCHOOL_BORROWING_SMTP_* settings."
        )
        return False

    sender = _setting("SCHOOL_BORROWING_SMTP_FROM", gmail_address)
    if not sender:
        logger.error("SMTP is configured but SCHOOL_BORROWING_SMTP_FROM is missing.")
        return False

    try:
        port = int(_setting("SCHOOL_BORROWING_SMTP_PORT", "587"))
    except ValueError:
        logger.error("SMTP delivery is disabled; SCHOOL_BORROWING_SMTP_PORT must be an integer.")
        return False

    username = _setting("SCHOOL_BORROWING_SMTP_USERNAME", gmail_address)
    password = _setting("SCHOOL_BORROWING_SMTP_PASSWORD", gmail_app_password)
    if bool(username) != bool(password):
        logger.error("SMTP login requires both username and password.")
        return False
    use_ssl = _setting("SCHOOL_BORROWING_SMTP_USE_SSL").lower() in (
        "1", "true", "yes",
    )
    default_tls = "false" if use_ssl else "true"
    use_tls = _setting("SCHOOL_BORROWING_SMTP_USE_TLS", default_tls).lower() in (
        "1", "true", "yes",
    )
    if use_ssl and use_tls:
        logger.error(
            "SMTP delivery is disabled; enable only one of SMTP SSL or STARTTLS."
        )
        return False
    if not (use_ssl or use_tls):
        logger.error("SMTP delivery requires SSL or STARTTLS.")
        return False

    email = EmailMessage()
    email["Subject"] = title
    email["From"] = sender
    email["To"] = recipient
    email.set_content(message)

    try:
        smtp_class = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
        with smtp_class(
            host,
            port,
            timeout=DELIVERY_TIMEOUT_SECONDS,
        ) as client:
            if use_tls:
                client.starttls()
            if username and password:
                client.login(username, password)
            client.send_message(email)
        return True
    except (OSError, smtplib.SMTPException):
        logger.exception("Could not deliver notification email.")
        return False


def is_sms_configured() -> bool:
    return all(_setting(name) for name in (
        "SCHOOL_BORROWING_TWILIO_ACCOUNT_SID",
        "SCHOOL_BORROWING_TWILIO_AUTH_TOKEN",
        "SCHOOL_BORROWING_TWILIO_FROM_NUMBER",
    ))


def send_password_reset_sms(recipient: str, full_name: str, code: str) -> bool:
    """Send a password-reset verification code by SMS when Twilio is configured."""
    return _send_sms(
        recipient.strip(),
        "SchoolBorrow password reset code",
        f"Hello {full_name}, your verification code is {code}. It expires in 15 minutes.",
    )


def _send_sms(recipient: str, title: str, message: str) -> bool:
    account_sid = _setting("SCHOOL_BORROWING_TWILIO_ACCOUNT_SID")
    auth_token = _setting("SCHOOL_BORROWING_TWILIO_AUTH_TOKEN")
    from_number = _setting("SCHOOL_BORROWING_TWILIO_FROM_NUMBER")
    if recipient.startswith("09") and len(recipient) == 11:
        recipient = "+63" + recipient[1:]
    if not account_sid and not auth_token and not from_number:
        logger.warning("SMS delivery is disabled; configure Twilio credentials.")
        return False
    if not account_sid or not auth_token or not from_number:
        logger.error(
            "SMS delivery is disabled; configure the Twilio account SID, auth token, "
            "and sender number together."
        )
        return False
    if not recipient.startswith("+") or not recipient[1:].isdigit():
        logger.warning("SMS skipped because the user's number is not in E.164 format.")
        return False

    payload = urlencode({
        "To": recipient,
        "From": from_number,
        "Body": f"{title}: {message}",
    }).encode("utf-8")
    authorization = base64.b64encode(
        f"{account_sid}:{auth_token}".encode("utf-8")
    ).decode("ascii")
    request = Request(
        f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json",
        data=payload,
        headers={
            "Authorization": f"Basic {authorization}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=DELIVERY_TIMEOUT_SECONDS) as response:
            if response.status < 200 or response.status >= 300:
                logger.error("Twilio rejected an SMS notification with HTTP %s.", response.status)
                return False
            return True
    except HTTPError as error:
        logger.error("Twilio rejected an SMS notification with HTTP %s.", error.code)
    except (URLError, TimeoutError, OSError):
        logger.exception("Could not deliver notification SMS.")
    return False


def deliver_notification(user_id: int, title: str, message: str) -> None:
    """Deliver a notification to the user's configured email and phone channels."""
    conn = get_connection()
    try:
        user = conn.execute(
            "SELECT email, contact_number FROM users WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()

    if user is None:
        logger.warning("External notification delivery skipped for a missing user.")
        return

    email = (user["email"] or "").strip()
    phone = (user["contact_number"] or "").strip()
    if email:
        _send_email(email, title, message)
    elif os.environ.get("SCHOOL_BORROWING_SMTP_HOST"):
        logger.warning("Email notification skipped because the user has no email address.")

    if phone:
        _send_sms(phone, title, message)
    elif any(os.environ.get(name) for name in (
        "SCHOOL_BORROWING_TWILIO_ACCOUNT_SID",
        "SCHOOL_BORROWING_TWILIO_AUTH_TOKEN",
        "SCHOOL_BORROWING_TWILIO_FROM_NUMBER",
    )):
        logger.warning("SMS notification skipped because the user has no phone number.")
