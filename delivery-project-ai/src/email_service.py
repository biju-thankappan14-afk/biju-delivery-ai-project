"""Gmail API sender for DeliveryPilot AI using OAuth refresh-token credentials."""
from __future__ import annotations

import base64
import os
from email.message import EmailMessage
from typing import Iterable

GMAIL_SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"


def _setting(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def gmail_service():
    required = ["GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN"]
    missing = [key for key in required if not _setting(key)]
    if missing:
        raise RuntimeError("Missing Gmail OAuth settings: " + ", ".join(missing))

    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError("Gmail dependencies are missing. Run: pip install -r requirements.txt") from exc

    credentials = Credentials(
        token=None,
        refresh_token=_setting("GMAIL_REFRESH_TOKEN"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=_setting("GMAIL_CLIENT_ID"),
        client_secret=_setting("GMAIL_CLIENT_SECRET"),
        scopes=[GMAIL_SEND_SCOPE],
    )
    return build("gmail", "v1", credentials=credentials, cache_discovery=False)


def send_email(to: str | Iterable[str], subject: str, body: str,
               cc: str | Iterable[str] | None = None) -> str:
    recipients = [to] if isinstance(to, str) else list(to)
    recipients = [item.strip() for item in recipients if item and item.strip()]
    if not recipients:
        raise ValueError("At least one recipient email address is required.")

    message = EmailMessage()
    sender = _setting("GMAIL_SENDER") or "me"
    if sender != "me":
        message["From"] = sender
    message["To"] = ", ".join(recipients)
    if cc:
        cc_items = [cc] if isinstance(cc, str) else list(cc)
        message["Cc"] = ", ".join(x.strip() for x in cc_items if x and x.strip())
    message["Subject"] = subject
    message.set_content(body)

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
    try:
        result = gmail_service().users().messages().send(
            userId="me", body={"raw": raw}
        ).execute()
    except Exception as exc:
        raise RuntimeError(f"Gmail API send failed: {exc}") from exc
    return result.get("id", "sent")


def test_gmail_connection() -> str:
    profile = gmail_service().users().getProfile(userId="me").execute()
    return profile.get("emailAddress", "Gmail account connected")
