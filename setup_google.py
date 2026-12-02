"""Step 2: connect Google Calendar (+ create the PhD log Google Sheet).

Needs google_client_secret.json in this folder (README, part B, explains how to get it).
Opens your browser once to sign in; saves a refresh token in .streamlit/secrets.toml.
"""
import json
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

import secrets_util
from agent.google_cal import SCOPES

SECRET_FILE = Path(__file__).resolve().parent / "google_client_secret.json"
if not SECRET_FILE.exists():
    raise SystemExit("google_client_secret.json not found in this folder. See README part B.")

flow = InstalledAppFlow.from_client_secrets_file(str(SECRET_FILE), SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
info = json.loads(SECRET_FILE.read_text())
info = info.get("installed") or info.get("web")

values = {
    "GOOGLE_CLIENT_ID": info["client_id"],
    "GOOGLE_CLIENT_SECRET": info["client_secret"],
    "GOOGLE_REFRESH_TOKEN": creds.refresh_token,
}

if not secrets_util.load().get("PHD_SHEET_ID"):
    sheets = build("sheets", "v4", credentials=creds, cache_discovery=False)
    sheet = sheets.spreadsheets().create(body={
        "properties": {"title": "PhD Progress Log"},
        "sheets": [{"properties": {"title": "Log"}}],
    }).execute()
    sheets.spreadsheets().values().update(
        spreadsheetId=sheet["spreadsheetId"], range="Log!A1:D1", valueInputOption="RAW",
        body={"values": [["Date", "Time", "Project", "Entry"]]},
    ).execute()
    values["PHD_SHEET_ID"] = sheet["spreadsheetId"]
    print("Created Google Sheet 'PhD Progress Log':", sheet["spreadsheetUrl"])

cal = build("calendar", "v3", credentials=creds, cache_discovery=False)
print("Connected to calendar:", cal.calendars().get(calendarId="primary").execute().get("summary"))
secrets_util.update(values)
print("Google is connected.")
