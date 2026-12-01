"""Jira due-date reminders and weekly status email automation.

Automatic reminders are deduplicated with marker comments on the Jira issue.
Escalation emails remain approval-gated in the Streamlit UI.
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta, timezone
from typing import Any

import requests
from requests.auth import HTTPBasicAuth

from src.email_service import send_email
from src.jira_integration import fetch_jira_issues


def _jira_config():
    base = os.getenv("JIRA_URL", "").strip().rstrip("/")
    email = os.getenv("ATLASSIAN_EMAIL", "").strip()
    token = os.getenv("ATLASSIAN_API_TOKEN", "").strip()
    if not all([base, email, token]):
        raise RuntimeError("Missing JIRA_URL, ATLASSIAN_EMAIL or ATLASSIAN_API_TOKEN")
    return base, HTTPBasicAuth(email, token)


def _adf_text(node: Any) -> str:
    if isinstance(node, dict):
        own = node.get("text", "")
        return str(own) + "".join(_adf_text(v) for v in node.values() if isinstance(v, (dict, list)))
    if isinstance(node, list):
        return "".join(_adf_text(v) for v in node)
    return ""


def _issue_comments(issue_key: str) -> list[str]:
    base, auth = _jira_config()
    response = requests.get(
        f"{base}/rest/api/3/issue/{issue_key}/comment",
        auth=auth, params={"maxResults": 100},
        headers={"Accept": "application/json"}, timeout=30,
    )
    if not response.ok:
        raise RuntimeError(f"Could not inspect Jira comments for {issue_key}: {response.status_code} {response.text[:300]}")
    return [_adf_text(item.get("body", {})) for item in response.json().get("comments", [])]


def _add_issue_comment(issue_key: str, text: str) -> None:
    base, auth = _jira_config()
    body = {"type": "doc", "version": 1, "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}]}
    response = requests.post(
        f"{base}/rest/api/3/issue/{issue_key}/comment", auth=auth,
        json={"body": body}, headers={"Accept": "application/json", "Content-Type": "application/json"},
        timeout=30,
    )
    if not response.ok:
        raise RuntimeError(f"Could not add reminder audit comment to {issue_key}: {response.status_code} {response.text[:300]}")


def _assignee_email_map() -> dict[str, str]:
    raw = os.getenv("JIRA_ASSIGNEE_EMAIL_MAP", "{}").strip() or "{}"
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("JIRA_ASSIGNEE_EMAIL_MAP must be valid JSON mapping Jira accountId values to email addresses") from exc
    if not isinstance(parsed, dict):
        raise RuntimeError("JIRA_ASSIGNEE_EMAIL_MAP must be a JSON object")
    return {str(k): str(v) for k, v in parsed.items() if k and v}


def _assignee_account_id(issue: dict) -> str:
    fields = issue.get("fields") or {}
    assignee = fields.get("assignee") or {}
    return str(assignee.get("accountId", ""))


def _issue_summary(issue: dict) -> tuple[str, str, str, str, str]:
    fields = issue.get("fields") or {}
    status = fields.get("status") or {}
    assignee = fields.get("assignee") or {}
    priority = fields.get("priority") or {}
    return (
        str(fields.get("summary", "(no summary)")),
        str(status.get("name", "Unknown")),
        str(assignee.get("displayName", "Unassigned")),
        str(priority.get("name", "Unprioritised")),
        str(fields.get("duedate", "")),
    )


def run_due_reminders(project_key: str, today: date | None = None) -> dict[str, Any]:
    """Send one reminder for each configured assignee and due-date window.

    Windows: due in 3 days, due today, or 1 day overdue. A Jira comment marker
    prevents duplicate sends for the same issue/window. Only assigned users with
    an explicit email mapping receive automatic reminders.
    """
    today = today or date.today()
    email_map = _assignee_email_map()
    issues = fetch_jira_issues(project_key)
    sent, skipped, errors = [], [], []

    for issue in issues:
        fields = issue.get("fields") or {}
        status = fields.get("status") or {}
        category = (status.get("statusCategory") or {}).get("key", "").lower()
        if category == "done":
            continue
        summary, status_name, assignee_name, priority, due_text = _issue_summary(issue)
        if not due_text:
            continue
        try:
            due = date.fromisoformat(due_text[:10])
        except ValueError:
            continue
        days = (due - today).days
        if days == 3:
            window = "due-in-3-days"
            subject_prefix = "Upcoming action due in 3 days"
        elif days == 0:
            window = "due-today"
            subject_prefix = "Action due today"
        elif days == -1:
            window = "1-day-overdue"
            subject_prefix = "Action overdue by 1 day"
        else:
            continue

        issue_key = issue.get("key", "")
        account_id = _assignee_account_id(issue)
        recipient = email_map.get(account_id)
        if not recipient:
            skipped.append({"issue": issue_key, "reason": "No email mapping for Jira assignee"})
            continue
        marker = f"[DeliveryPilot-AUTO-REMINDER:{window}:{today.isoformat()}]"
        try:
            if any(marker in comment for comment in _issue_comments(issue_key)):
                skipped.append({"issue": issue_key, "reason": "Reminder already sent for this window"})
                continue
            issue_url = f"{os.getenv('JIRA_URL', '').rstrip('/')}/browse/{issue_key}"
            body = (
                f"Hello {assignee_name},\n\n"
                f"This is an automated DeliveryPilot reminder for your Jira action.\n\n"
                f"Project: {project_key}\nIssue: {issue_key} – {summary}\n"
                f"Status: {status_name}\nPriority: {priority}\nDue date: {due_text}\n"
                f"Jira: {issue_url}\n\n"
                "Please update the Jira issue with the latest status or revised due date.\n\n"
                "Regards,\nDeliveryPilot AI\n\n"
                f"{marker}"
            )
            message_id = send_email(recipient, f"{subject_prefix}: {issue_key}", body)
            _add_issue_comment(issue_key, f"{marker} Email reminder sent at {datetime.now(timezone.utc).isoformat(timespec='seconds')}. Gmail message ID: {message_id}")
            sent.append({"issue": issue_key, "recipient": recipient, "message_id": message_id})
        except Exception as exc:
            errors.append({"issue": issue_key, "error": str(exc)})

    return {"project": project_key, "checked": len(issues), "sent": sent, "skipped": skipped, "errors": errors}



def send_daily_action_summary(project_key: str, recipient: str) -> str:
    """Send the project manager a daily digest of due and overdue Jira actions."""
    issues = fetch_jira_issues(project_key)
    today = date.today()
    due_soon, due_today, overdue = [], [], []
    for issue in issues:
        fields = issue.get("fields") or {}
        status = fields.get("status") or {}
        if ((status.get("statusCategory") or {}).get("key", "").lower() == "done"):
            continue
        due_text = fields.get("duedate")
        if not due_text:
            continue
        try:
            due = date.fromisoformat(due_text[:10])
        except ValueError:
            continue
        item = (issue.get("key", ""), fields.get("summary", ""),
                (fields.get("assignee") or {}).get("displayName", "Unassigned"), due_text)
        if due == today + timedelta(days=3):
            due_soon.append(item)
        elif due == today:
            due_today.append(item)
        elif due < today:
            overdue.append(item)

    lines = [
        f"Daily action summary – {project_key}", "", f"Date: {today.isoformat()}",
        f"Due in 3 days: {len(due_soon)}", f"Due today: {len(due_today)}",
        f"Overdue: {len(overdue)}", "",
    ]
    for heading, items in [("Due in 3 days", due_soon), ("Due today", due_today), ("Overdue actions", overdue)]:
        lines.append(heading + ":")
        if not items:
            lines.append("- None")
        for key, summary, owner, due in items[:20]:
            lines.append(f"- {key}: {summary} | Owner: {owner} | Due: {due}")
        lines.append("")
    lines.append("Source: Jira issues visible to the configured DeliveryPilot integration account.")
    return send_email(recipient, f"Daily action summary – {project_key} – {today.isoformat()}", "\n".join(lines))

def send_weekly_project_status(project_key: str, recipient: str) -> str:
    """Send a concise weekly status email based on current Jira issues."""
    issues = fetch_jira_issues(project_key)
    total = len(issues)
    done = 0
    overdue = []
    status_counts: dict[str, int] = {}
    today = date.today()
    for issue in issues:
        fields = issue.get("fields") or {}
        status = fields.get("status") or {}
        status_name = str(status.get("name", "Unknown"))
        status_counts[status_name] = status_counts.get(status_name, 0) + 1
        category = (status.get("statusCategory") or {}).get("key", "").lower()
        if category == "done":
            done += 1
        due = fields.get("duedate")
        if due and category != "done":
            try:
                if date.fromisoformat(due[:10]) < today:
                    overdue.append(issue)
            except ValueError:
                pass

    lines = [
        f"Weekly Jira delivery status – {project_key}", "",
        f"Report date: {today.isoformat()}",
        f"Total issues: {total}",
        f"Completed issues: {done}",
        f"Open issues: {total - done}",
        f"Overdue issues: {len(overdue)}", "",
        "Issue status breakdown:",
    ]
    lines.extend([f"- {name}: {count}" for name, count in sorted(status_counts.items())])
    lines.extend(["", "Top overdue items:"])
    for issue in overdue[:10]:
        fields = issue.get("fields") or {}
        assignee = fields.get("assignee") or {}
        lines.append(f"- {issue.get('key')}: {fields.get('summary', '')} | Due {fields.get('duedate')} | {assignee.get('displayName', 'Unassigned')}")
    lines.extend(["", "This report was generated from the Jira issues visible to the configured integration account."])
    return send_email(recipient, f"Weekly project status – {project_key} – {today.isoformat()}", "\n".join(lines))
