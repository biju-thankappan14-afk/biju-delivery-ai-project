
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/calendar"
]

if __name__ == "__main__":
    flow = InstalledAppFlow.from_client_secrets_file(
        "credentials.json",
        SCOPES
    )

    credentials = flow.run_local_server(
        port=0,
        access_type="offline",
        prompt="consent"
    )

    print("\nGoogle Calendar authorization successful!")
    print("GOOGLE_CLIENT_ID =", credentials.client_id)
    print("GOOGLE_CLIENT_SECRET =", credentials.client_secret)
    print("GOOGLE_REFRESH_TOKEN =", credentials.refresh_token)

    if not credentials.refresh_token:
        print("\nWARNING: No refresh token was returned.")
        print("Re-authorize with consent to obtain offline access.")
