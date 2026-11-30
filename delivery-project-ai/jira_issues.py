
import os
import requests
from dotenv import load_dotenv
from requests.auth import HTTPBasicAuth

load_dotenv(".env", override=True)

jira_url = os.getenv("JIRA_URL", "").rstrip("/")
email = os.getenv("ATLASSIAN_EMAIL")
token = os.getenv("ATLASSIAN_API_TOKEN")

if not all([jira_url, email, token]):
    raise SystemExit("Missing Jira configuration in .env")

project_key = input("Enter your Jira project key: ").strip().upper()

if not project_key:
    raise SystemExit("Project key is required.")

url = f"{jira_url}/rest/api/3/search/jql"

auth = HTTPBasicAuth(email, token)

headers = {
    "Accept": "application/json",
    "Content-Type": "application/json"
}

all_issues = []
next_page_token = None

print(f"\nFetching issues for project: {project_key}")

while True:
    payload = {
        "jql": f'project = "{project_key}" ORDER BY updated DESC',
        "maxResults": 100,
        "fields": [
            "summary",
            "status",
            "assignee",
            "priority",
            "duedate",
            "issuetype",
            "updated"
        ]
    }

    if next_page_token:
        payload["nextPageToken"] = next_page_token

    response = requests.post(
        url,
        auth=auth,
        headers=headers,
        json=payload,
        timeout=30
    )

    if response.status_code != 200:
        print("Jira API error:", response.status_code)
        print(response.text[:1000])
        break

    data = response.json()
    issues = data.get("issues", [])
    all_issues.extend(issues)

    next_page_token = data.get("nextPageToken")

    if not next_page_token:
        break

print(f"\nTotal issues retrieved: {len(all_issues)}\n")

for issue in all_issues:
    fields = issue.get("fields", {})

    assignee = fields.get("assignee")
    assignee_name = (
        assignee.get("displayName", "Unassigned")
        if assignee else "Unassigned"
    )

    status = fields.get("status") or {}
    priority = fields.get("priority") or {}
    issue_type = fields.get("issuetype") or {}

    print("-" * 65)
    print("Issue:", issue.get("key"))
    print("Type:", issue_type.get("name", "N/A"))
    print("Summary:", fields.get("summary", ""))
    print("Status:", status.get("name", "N/A"))
    print("Priority:", priority.get("name", "N/A"))
    print("Assignee:", assignee_name)
    print("Due date:", fields.get("duedate") or "Not set")

print("\nJira issue retrieval completed.")
