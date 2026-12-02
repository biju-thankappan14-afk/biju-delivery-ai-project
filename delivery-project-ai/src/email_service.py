"""SMTP email sender for DeliveryPilot AI.

Uses Gmail SMTP with an App Password (or another compatible SMTP server).
The public send_email() interface is retained for reminders, escalations and reports.
"""
from __future__ import annotations

import os
import smtplib
import uuid
from email.message import EmailMessage
from typing import Iterable


def _setting(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def email_is_configured() -> bool:
    """Return True when the minimum SMTP settings are present."""
    return all(_setting(key) for key in ("SMTP_USERNAME", "SMTP_PASSWORD"))


def _smtp_connection():
    host = _setting("SMTP_HOST", "smtp.gmail.com")
    port_text = _setting("SMTP_PORT", "587")
    try:
        port = int(port_text)
    except ValueError as exc:
        raise RuntimeError("SMTP_PORT must be a valid port number, usually 587 or 465.") from exc

    username = _setting("SMTP_USERNAME")
    password = _setting("SMTP_PASSWORD")
    if not username or not password:
        raise RuntimeError(
            "Email is not configured. Set SMTP_USERNAME and SMTP_PASSWORD "
            "in your local .env file or Streamlit Cloud Secrets."
        )

    timeout = 25
    try:
        if port == 465:
            server = smtplib.SMTP_SSL(host, port, timeout=timeout)
            server.ehlo()
        else:
            server = smtplib.SMTP(host, port, timeout=timeout)
            server.ehlo()
            server.starttls()
            server.ehlo()
        server.login(username, password)
        return server
    except Exception:
        # Do not include credentials or AUTH payloads in raised errors.
        raise


def send_email(
    to: str | Iterable[str],
    subject: str,
    body: str,
    cc: str | Iterable[str] | None = None,
) -> str:
    recipients = [to] if isinstance(to, str) else list(to)
    recipients = [item.strip() for item in recipients if item and item.strip()]
    if not recipients:
        raise ValueError("At least one recipient email address is required.")

    message = EmailMessage()
    sender = _setting("SMTP_FROM_EMAIL") or _setting("SMTP_USERNAME")
    if not sender:
        raise RuntimeError("Set SMTP_FROM_EMAIL or SMTP_USERNAME in your email settings.")
    message["From"] = sender
    message["To"] = ", ".join(recipients)

    if cc:
        cc_items = [cc] if isinstance(cc, str) else list(cc)
        clean_cc = [item.strip() for item in cc_items if item and item.strip()]
        if clean_cc:
            message["Cc"] = ", ".join(clean_cc)
            recipients.extend(clean_cc)

    message["Subject"] = subject
    message.set_content(body)

    server = _smtp_connection()
    try:
        server.send_message(message, from_addr=sender, to_addrs=recipients)
    finally:
        try:
            server.quit()
        except Exception:
            server.close()
    # SMTP has no message ID response equivalent to Gmail API's message ID.
    return f"smtp-{uuid.uuid4().hex[:12]}"


def test_gmail_connection() -> str:
    """Backward-compatible function name used by the existing Streamlit UI.

    Tests SMTP authentication and returns the configured sender address.
    """
    server = _smtp_connection()
    try:
        return _setting("SMTP_FROM_EMAIL") or _setting("SMTP_USERNAME")
    finally:
        try:
            server.quit()
        except Exception:
            server.close()


def test_email_connection() -> str:
    """Preferred provider-neutral alias."""
    return test_gmail_connection()
