"""Optional SMTP and Twilio delivery for in-app notifications."""

import base64
import logging
import os
import smtplib
from email.message import EmailMessage
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from backend.database import get_connection

logger = logging.getLogger(__name__)
DELIVERY_TIMEOUT_SECONDS = 10


def _send_email(recipient: str, title: str, message: str) -> None:
    host = os.environ.get("SCHOOL_BORROWING_SMTP_HOST")
    if not host:
        logger.warning("SMTP delivery is disabled; configure SCHOOL_BORROWING_SMTP_HOST.")
        return

    sender = os.environ.get("SCHOOL_BORROWING_SMTP_FROM")
    if not sender:
        logger.error("SMTP is configured but SCHOOL_BORROWING_SMTP_FROM is missing.")
        return

    try:
        port = int(os.environ.get("SCHOOL_BORROWING_SMTP_PORT", "587"))
    except ValueError:
        logger.error("SMTP delivery is disabled; SCHOOL_BORROWING_SMTP_PORT must be an integer.")
        return

    username = os.environ.get("SCHOOL_BORROWING_SMTP_USERNAME")
    password = os.environ.get("SCHOOL_BORROWING_SMTP_PASSWORD")
    if bool(username) != bool(password):
        logger.error("SMTP login requires both username and password.")
        return
    use_ssl = os.environ.get("SCHOOL_BORROWING_SMTP_USE_SSL", "").lower() in (
        "1", "true", "yes",
    )
    default_tls = "false" if use_ssl else "true"
    use_tls = os.environ.get("SCHOOL_BORROWING_SMTP_USE_TLS", default_tls).lower() in (
        "1", "true", "yes",
    )
    if use_ssl and use_tls:
        logger.error(
            "SMTP delivery is disabled; enable only one of SMTP SSL or STARTTLS."
        )
        return
    if not (use_ssl or use_tls):
        logger.error("SMTP delivery requires SSL or STARTTLS.")
        return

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
    except (OSError, smtplib.SMTPException):
        logger.exception("Could not deliver notification email.")


def _send_sms(recipient: str, title: str, message: str) -> None:
    account_sid = os.environ.get("SCHOOL_BORROWING_TWILIO_ACCOUNT_SID")
    auth_token = os.environ.get("SCHOOL_BORROWING_TWILIO_AUTH_TOKEN")
    from_number = os.environ.get("SCHOOL_BORROWING_TWILIO_FROM_NUMBER")
    if not account_sid and not auth_token and not from_number:
        logger.warning("SMS delivery is disabled; configure Twilio credentials.")
        return
    if not account_sid or not auth_token or not from_number:
        logger.error(
            "SMS delivery is disabled; configure the Twilio account SID, auth token, "
            "and sender number together."
        )
        return
    if not recipient.startswith("+") or not recipient[1:].isdigit():
        logger.warning("SMS skipped because the user's number is not in E.164 format.")
        return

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
    except HTTPError as error:
        logger.error("Twilio rejected an SMS notification with HTTP %s.", error.code)
    except (URLError, TimeoutError, OSError):
        logger.exception("Could not deliver notification SMS.")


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
