import os
import requests
from dotenv import load_dotenv
from requests.auth import HTTPBasicAuth

load_dotenv(".env", override=True)

jira_url = os.getenv("JIRA_URL", "").rstrip("/")
email = os.getenv("ATLASSIAN_EMAIL")
token = os.getenv("ATLASSIAN_API_TOKEN")

if not all([jira_url, email, token]):
    print("Missing Jira configuration in .env")
    raise SystemExit(1)

response = requests.get(
    f"{jira_url}/rest/api/3/myself",
    auth=HTTPBasicAuth(email, token),
    headers={"Accept": "application/json"},
    timeout=20
)

if response.status_code == 200:
    user = response.json()
    print("Jira connection successful!")
    print("Connected account:", user.get("displayName"))
else:
    print("Connection failed:", response.status_code)
    print(response.text[:500])