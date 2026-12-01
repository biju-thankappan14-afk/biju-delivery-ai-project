"""Entry point for scheduled GitHub Actions jobs.
Daily job sends due-date reminders. Friday job also sends the weekly report.
"""
import os
from dotenv import load_dotenv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=False)

from src.automation import run_due_reminders, send_daily_action_summary, send_weekly_project_status

project = os.getenv("JIRA_PROJECT_KEY", "EFR").strip().upper()
print("Running DeliveryPilot automation for", project)
result = run_due_reminders(project)
print("Issues checked:", result["checked"])
print("Reminders sent:", len(result["sent"]))
print("Reminders skipped:", len(result["skipped"]))
for error in result["errors"]:
    print("REMINDER ERROR:", error)

recipient = os.getenv("PROJECT_MANAGER_EMAIL", "").strip()
if not recipient:
    raise RuntimeError("Set PROJECT_MANAGER_EMAIL to send the daily action summary")
daily_id = send_daily_action_summary(project, recipient)
print("Daily action summary sent. Gmail message ID:", daily_id)

if os.getenv("SEND_WEEKLY_REPORT", "false").lower() == "true":
    weekly_id = send_weekly_project_status(project, recipient)
    print("Weekly status email sent. Gmail message ID:", weekly_id)
