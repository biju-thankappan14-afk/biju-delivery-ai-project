"""Approval-gated Jira Cloud write operations for DeliveryPilot AI.

All Jira mutations are executed only after a user explicitly approves a
persisted action in the Streamlit UI. Existing Jira workflows are discovered
from each issue; no workflow statuses or transition IDs are hard-coded.
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from requests.auth import HTTPBasicAuth

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "deliverypilot.db"


def _config():
    base_url = os.getenv("JIRA_URL", "").strip().rstrip("/")
    email = os.getenv("ATLASSIAN_EMAIL", "").strip()
    token = os.getenv("ATLASSIAN_API_TOKEN", "").strip()
    if not all((base_url, email, token)):
        raise RuntimeError(
            "Jira configuration missing. Set JIRA_URL, ATLASSIAN_EMAIL and "
            "ATLASSIAN_API_TOKEN in the .env file beside app.py."
        )
    return base_url, HTTPBasicAuth(email, token)


def _request(method: str, path: str, **kwargs):
    base_url, auth = _config()
    headers = kwargs.pop("headers", {})
    headers.setdefault("Accept", "application/json")
    response = requests.request(
        method, f"{base_url}{path}", auth=auth, headers=headers,
        timeout=35, **kwargs
    )
    if not response.ok:
        try:
            detail = response.json()
        except ValueError:
            detail = response.text[:800]
        raise RuntimeError(f"Jira API {response.status_code}: {detail}")
    if response.status_code == 204 or not response.content:
        return None
    return response.json()


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_write_storage():
    with _connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS jira_approval_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action_type TEXT NOT NULL,
            project_key TEXT NOT NULL,
            issue_key TEXT,
            payload_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending approval',
            created_at TEXT NOT NULL,
            decided_at TEXT,
            result_json TEXT
        )""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_jira_approval_status ON jira_approval_queue(status, created_at)")


def get_issue_types(project_key: str) -> list[dict[str, str]]:
    data = _request("GET", f"/rest/api/3/issue/createmeta/{project_key}/issuetypes",
                    params={"maxResults": 100})
    values = data.get("issueTypes", data.get("values", [])) if isinstance(data, dict) else []
    return [{"id": str(item.get("id", "")), "name": item.get("name", "")}
            for item in values if item.get("id") and item.get("name")]


def search_assignable_users(project_key: str, query: str, max_results: int = 20) -> list[dict[str, str]]:
    if not query.strip():
        return []
    data = _request(
        "GET", "/rest/api/3/user/assignable/search",
        params={"project": project_key, "query": query.strip(), "maxResults": max_results}
    )
    return [
        {"account_id": u.get("accountId", ""),
         "display_name": u.get("displayName", "Unknown user"),
         "email": u.get("emailAddress", "")}
        for u in data if u.get("accountId")
    ]


def get_issue_transitions(issue_key: str) -> list[dict[str, str]]:
    data = _request("GET", f"/rest/api/3/issue/{issue_key}/transitions")
    return [{"id": str(t.get("id", "")), "name": t.get("name", ""),
             "to_status": (t.get("to") or {}).get("name", "")}
            for t in data.get("transitions", []) if t.get("id")]


def queue_action(action_type: str, project_key: str, payload: dict[str, Any], issue_key: str | None = None) -> int:
    init_write_storage()
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _connect() as con:
        cur = con.execute(
            "INSERT INTO jira_approval_queue(action_type,project_key,issue_key,payload_json,status,created_at) VALUES(?,?,?,?,?,?)",
            (action_type, project_key.upper(), issue_key, json.dumps(payload), "Pending approval", created_at)
        )
        return int(cur.lastrowid)


def list_approval_actions(status: str | None = "Pending approval") -> list[dict[str, Any]]:
    init_write_storage()
    with _connect() as con:
        if status:
            rows = con.execute("SELECT * FROM jira_approval_queue WHERE status=? ORDER BY id DESC", (status,)).fetchall()
        else:
            rows = con.execute("SELECT * FROM jira_approval_queue ORDER BY id DESC LIMIT 100").fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["payload"] = json.loads(item.pop("payload_json"))
        item["result"] = json.loads(item["result_json"]) if item.get("result_json") else None
        result.append(item)
    return result


def reject_action(action_id: int):
    with _connect() as con:
        con.execute("UPDATE jira_approval_queue SET status='Rejected', decided_at=? WHERE id=? AND status='Pending approval'",
                    (datetime.now(timezone.utc).isoformat(timespec="seconds"), action_id))


def _adf(text: str) -> dict:
    paragraphs = []
    for line in (text or "").splitlines() or [""]:
        paragraphs.append({"type": "paragraph", "content": ([{"type": "text", "text": line}] if line else [])})
    return {"type": "doc", "version": 1, "content": paragraphs}


def _create_issue(payload: dict[str, Any]) -> dict[str, Any]:
    fields = {
        "project": {"key": payload["project_key"]},
        "summary": payload["summary"].strip(),
        "description": _adf(payload.get("description", "")),
        "issuetype": {"id": str(payload["issue_type_id"])},
    }
    if payload.get("due_date"):
        fields["duedate"] = payload["due_date"]
    if payload.get("priority_id"):
        fields["priority"] = {"id": str(payload["priority_id"])}
    created = _request("POST", "/rest/api/3/issue", json={"fields": fields},
                       headers={"Accept": "application/json", "Content-Type": "application/json"})
    issue_key = created["key"]
    assignment_warning = None
    if payload.get("assignee_account_id"):
        try:
            _request("PUT", f"/rest/api/3/issue/{issue_key}/assignee",
                     json={"accountId": payload["assignee_account_id"]},
                     headers={"Content-Type": "application/json"})
        except Exception as exc:  # issue exists; report assignment separately
            assignment_warning = str(exc)
    return {"issue_key": issue_key, "issue_url": f"{_config()[0]}/browse/{issue_key}",
            "assignment_warning": assignment_warning}


def _execute_transition(issue_key: str, transition_id: str):
    _request("POST", f"/rest/api/3/issue/{issue_key}/transitions",
             json={"transition": {"id": str(transition_id)}},
             headers={"Content-Type": "application/json"})
    return {"issue_key": issue_key, "transition_id": str(transition_id)}


def _execute_escalation(issue_key: str, payload: dict[str, Any]):
    comment = payload.get("comment", "").strip()
    if comment:
        _request("POST", f"/rest/api/3/issue/{issue_key}/comment",
                 json={"body": _adf(comment)},
                 headers={"Content-Type": "application/json"})
    assignment_warning = None
    if payload.get("assignee_account_id"):
        try:
            _request("PUT", f"/rest/api/3/issue/{issue_key}/assignee",
                     json={"accountId": payload["assignee_account_id"]},
                     headers={"Content-Type": "application/json"})
        except Exception as exc:
            assignment_warning = str(exc)
    return {"issue_key": issue_key, "comment_added": bool(comment),
            "assignment_warning": assignment_warning}


def approve_action(action_id: int) -> dict[str, Any]:
    """Atomically claim and execute one pending action after explicit approval."""
    init_write_storage()
    # Claim first so repeated clicks or concurrent sessions cannot execute the
    # same queued action twice.
    with _connect() as con:
        cur = con.execute(
            "UPDATE jira_approval_queue SET status='Executing' "
            "WHERE id=? AND status='Pending approval'", (action_id,)
        )
        if cur.rowcount != 1:
            row = con.execute("SELECT status FROM jira_approval_queue WHERE id=?", (action_id,)).fetchone()
            if not row:
                raise ValueError("Approval request not found.")
            raise ValueError(f"This request is already {row['status'].lower()}.")
        row = con.execute("SELECT * FROM jira_approval_queue WHERE id=?", (action_id,)).fetchone()

    payload = json.loads(row["payload_json"])
    action_type = row["action_type"]
    try:
        if action_type == "create_issue":
            result = _create_issue(payload)
            status = "Completed" if not result.get("assignment_warning") else "Completed with warning"
        elif action_type == "transition":
            result = _execute_transition(row["issue_key"], payload["transition_id"])
            status = "Completed"
        elif action_type == "escalation":
            result = _execute_escalation(row["issue_key"], payload)
            status = "Completed with warning" if result.get("assignment_warning") else "Completed"
        else:
            raise ValueError(f"Unsupported approval action: {action_type}")
    except Exception as exc:
        with _connect() as con:
            con.execute(
                "UPDATE jira_approval_queue SET status='Failed', decided_at=?, result_json=? WHERE id=? AND status='Executing'",
                (datetime.now(timezone.utc).isoformat(timespec="seconds"), json.dumps({"error": str(exc)}), action_id)
            )
        raise

    with _connect() as con:
        con.execute(
            "UPDATE jira_approval_queue SET status=?, decided_at=?, result_json=? WHERE id=? AND status='Executing'",
            (status, datetime.now(timezone.utc).isoformat(timespec="seconds"), json.dumps(result), action_id)
        )
    return result
