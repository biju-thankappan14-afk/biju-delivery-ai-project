
import os
import requests
from dotenv import load_dotenv
from requests.auth import HTTPBasicAuth

load_dotenv(".env", override=True)

jira_url = os.getenv("JIRA_URL", "").rstrip("/")
email = os.getenv("ATLASSIAN_EMAIL")
token = os.getenv("ATLASSIAN_API_TOKEN")

response = requests.get(
    f"{jira_url}/rest/api/3/project/search",
    auth=HTTPBasicAuth(email, token),
    headers={"Accept": "application/json"},
    params={"maxResults": 100},
    timeout=30
)

if response.status_code == 200:
    projects = response.json().get("values", [])

    print("\nYOUR JIRA PROJECTS\n")

    for project in projects:
        print(
            f"Name: {project.get('name')} | "
            f"Key: {project.get('key')} | "
            f"ID: {project.get('id')}"
        )
else:
    print("Error:", response.status_code)
    print(response.text[:500])
