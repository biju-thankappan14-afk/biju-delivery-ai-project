import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import jira_write


def test_jira_action_is_queued_until_approved(tmp_path, monkeypatch):
    monkeypatch.setattr(jira_write, "DB_PATH", tmp_path / "test.db")
    calls = []

    def fake_create(payload):
        calls.append(payload)
        return {"issue_key": "EFR-999", "issue_url": "https://example.atlassian.net/browse/EFR-999", "assignment_warning": None}

    monkeypatch.setattr(jira_write, "_create_issue", fake_create)
    request_id = jira_write.queue_action(
        "create_issue", "EFR", {"summary": "Test approved ticket", "project_key": "EFR"}
    )

    assert calls == []
    pending = jira_write.list_approval_actions("Pending approval")
    assert len(pending) == 1
    assert pending[0]["id"] == request_id

    result = jira_write.approve_action(request_id)
    assert result["issue_key"] == "EFR-999"
    assert len(calls) == 1
    assert jira_write.list_approval_actions("Pending approval") == []


def test_rejected_action_is_not_executable(tmp_path, monkeypatch):
    monkeypatch.setattr(jira_write, "DB_PATH", tmp_path / "test.db")
    request_id = jira_write.queue_action("transition", "EFR", {"transition_id": "31"}, "EFR-1")
    jira_write.reject_action(request_id)

    try:
        jira_write.approve_action(request_id)
    except ValueError as exc:
        assert "rejected" in str(exc).lower()
    else:
        raise AssertionError("Rejected action must not execute")
