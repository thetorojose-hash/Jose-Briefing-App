"""
Run this ONCE on your computer to get your Google Calendar refresh token.
You only need to do this one time — the refresh token lasts forever.

Instructions:
  1. Install dependencies: pip install google-auth-oauthlib
  2. Put your Google client_id and client_secret below (from Google Cloud Console)
  3. Run: python get_google_token.py
  4. A browser window will open — log in with your Google account and allow access
  5. Copy the printed tokens into Railway as environment variables
"""

import json
from google_auth_oauthlib.flow import InstalledAppFlow

CLIENT_ID = "DONE"
CLIENT_SECRET = "DONE"

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]

client_config = {
    "installed": {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "redirect_uris": ["urn:ietf:wg:oauth:2.0:oob", "http://localhost"],
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
}

flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
creds = flow.run_local_server(port=0)

print("\n" + "=" * 60)
print("Copy these into Railway as Environment Variables:")
print("=" * 60)
print(f"\nGOOGLE_CLIENT_ID = {CLIENT_ID}")
print(f"GOOGLE_CLIENT_SECRET = {CLIENT_SECRET}")
print(f"GOOGLE_ACCESS_TOKEN = {creds.token}")
print(f"GOOGLE_REFRESH_TOKEN = {creds.refresh_token}")
print("\n" + "=" * 60)
print("Done! You can now deploy to Railway.")
