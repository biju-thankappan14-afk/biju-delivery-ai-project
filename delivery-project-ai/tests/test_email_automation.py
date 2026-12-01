import os
from datetime import date


def test_assignee_email_map_requires_json(monkeypatch):
    from src.automation import _assignee_email_map
    monkeypatch.setenv("JIRA_ASSIGNEE_EMAIL_MAP", '{"abc":"owner@example.com"}')
    assert _assignee_email_map() == {"abc": "owner@example.com"}


def test_assignee_email_map_rejects_invalid_json(monkeypatch):
    from src.automation import _assignee_email_map
    monkeypatch.setenv("JIRA_ASSIGNEE_EMAIL_MAP", "not-json")
    try:
        _assignee_email_map()
    except RuntimeError as exc:
        assert "valid JSON" in str(exc)
    else:
        raise AssertionError("Expected invalid JSON to be rejected")


def test_gmail_scope_is_send_only():
    from src.email_service import GMAIL_SEND_SCOPE
    assert GMAIL_SEND_SCOPE == "https://www.googleapis.com/auth/gmail.send"
