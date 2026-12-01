"""Run locally once to obtain a Gmail API refresh token for the app.
Download an OAuth Desktop app client JSON from Google Cloud Console first.
"""
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]

if __name__ == "__main__":
    flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    print("\nCopy these values into Streamlit Secrets; do not commit them to GitHub:\n")
    print("GMAIL_CLIENT_ID =", creds.client_id)
    print("GMAIL_CLIENT_SECRET =", creds.client_secret)
    print("GMAIL_REFRESH_TOKEN =", creds.refresh_token)
    print("GMAIL_SENDER =", creds.client_id and "me")
