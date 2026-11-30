"""Read-only Jira Cloud synchronisation for DeliveryPilot AI."""
import os
import sqlite3
from datetime import datetime, date
from pathlib import Path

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


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_jira_storage():
    with _connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS jira_issues (
            issue_key TEXT PRIMARY KEY,
            project_key TEXT NOT NULL,
            summary TEXT,
            issue_type TEXT,
            status TEXT,
            status_category TEXT,
            priority TEXT,
            assignee TEXT,
            assignee_account_id TEXT,
            due_date TEXT,
            updated TEXT,
            created TEXT,
            jira_url TEXT,
            synced_at TEXT NOT NULL
        )""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_jira_project ON jira_issues(project_key)")


def test_jira_connection():
    base_url, auth = _config()
    response = requests.get(
        f"{base_url}/rest/api/3/myself", auth=auth,
        headers={"Accept": "application/json"}, timeout=25
    )
    if response.status_code != 200:
        raise RuntimeError(f"Jira connection failed ({response.status_code}): {response.text[:400]}")
    return response.json()


def fetch_jira_issues(project_key: str, page_size: int = 100):
    """Fetch all visible project issues using Jira enhanced JQL pagination."""
    base_url, auth = _config()
    project_key = project_key.strip().upper()
    if not project_key or any(ch in project_key for ch in '"\\\n\r'):
        raise ValueError("Enter a valid Jira project key.")

    endpoint = f"{base_url}/rest/api/3/search/jql"
    next_token = None
    results = []
    while True:
        payload = {
            "jql": f'project = "{project_key}" ORDER BY updated DESC',
            "maxResults": min(max(int(page_size), 1), 100),
            "fields": [
                "summary", "status", "assignee", "priority", "duedate",
                "issuetype", "updated", "created"
            ],
        }
        if next_token:
            payload["nextPageToken"] = next_token
        response = requests.post(
            endpoint, auth=auth,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            json=payload, timeout=60
        )
        if response.status_code != 200:
            raise RuntimeError(f"Jira issue search failed ({response.status_code}): {response.text[:600]}")
        data = response.json()
        batch = data.get("issues", [])
        results.extend(batch)
        next_token = data.get("nextPageToken")
        if not next_token or not batch:
            break
    return results


def sync_jira_project(project_key: str):
    init_jira_storage()
    base_url, _ = _config()
    issues = fetch_jira_issues(project_key)
    synced_at = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    rows = []
    for issue in issues:
        fields = issue.get("fields") or {}
        status = fields.get("status") or {}
        status_category = status.get("statusCategory") or {}
        priority = fields.get("priority") or {}
        issue_type = fields.get("issuetype") or {}
        assignee = fields.get("assignee") or {}
        key = issue.get("key")
        rows.append((
            key, project_key.upper(), fields.get("summary", ""), issue_type.get("name", "Unknown"),
            status.get("name", "Unknown"), status_category.get("key", ""),
            priority.get("name", "Unprioritised"), assignee.get("displayName", "Unassigned"),
            assignee.get("accountId", ""), fields.get("duedate"), fields.get("updated"),
            fields.get("created"), f"{base_url}/browse/{key}", synced_at
        ))
    with _connect() as con:
        con.executemany("""INSERT INTO jira_issues (
            issue_key, project_key, summary, issue_type, status, status_category,
            priority, assignee, assignee_account_id, due_date, updated, created,
            jira_url, synced_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(issue_key) DO UPDATE SET
            project_key=excluded.project_key, summary=excluded.summary,
            issue_type=excluded.issue_type, status=excluded.status,
            status_category=excluded.status_category, priority=excluded.priority,
            assignee=excluded.assignee, assignee_account_id=excluded.assignee_account_id,
            due_date=excluded.due_date, updated=excluded.updated, created=excluded.created,
            jira_url=excluded.jira_url, synced_at=excluded.synced_at""", rows)
    return len(rows), synced_at


def get_jira_issues(project_key: str):
    init_jira_storage()
    with _connect() as con:
        rows = con.execute(
            "SELECT * FROM jira_issues WHERE project_key=? ORDER BY updated DESC",
            (project_key.strip().upper(),)
        ).fetchall()
    return [dict(row) for row in rows]


def jira_metrics(issues):
    today = date.today().isoformat()
    done = [i for i in issues if (i.get("status_category") or "").lower() == "done"]
    overdue = [i for i in issues if i.get("due_date") and i["due_date"] < today
               and (i.get("status_category") or "").lower() != "done"]
    open_issues = [i for i in issues if (i.get("status_category") or "").lower() != "done"]
    return {
        "total": len(issues), "done": len(done), "open": len(open_issues),
        "overdue": len(overdue),
        "completion_pct": round(len(done) / len(issues) * 100) if issues else 0,
        "last_synced": max((i.get("synced_at", "") for i in issues), default=""),
    }
