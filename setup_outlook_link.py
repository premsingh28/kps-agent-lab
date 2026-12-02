"""Show your institute Outlook calendar in KPS Agent (read-only), without IT approval.

1. Open https://outlook.office.com -> Settings (gear) -> Calendar -> Shared calendars
2. Under "Publish a calendar": choose Calendar + "Can view all details" -> Publish
3. Copy the ICS link, run this script and paste it (typing is hidden).
Keep the link private: anyone who has it can see your calendar.
"""
from getpass import getpass

import requests

import secrets_util

url = getpass("Paste your Outlook ICS link (hidden): ").strip()
if not url.startswith("https://") or ".ics" not in url:
    raise SystemExit("That doesn't look like an ICS link (it should start with https:// and contain .ics).")
r = requests.get(url, timeout=30)
if r.status_code != 200 or b"BEGIN:VCALENDAR" not in r.content[:200]:
    raise SystemExit(f"Could not read the calendar (HTTP {r.status_code}). Check the link.")
print("Calendar link works:", r.content.count(b"BEGIN:VEVENT"), "events found.")
secrets_util.update({"OUTLOOK_ICS_URL": url})
print("Outlook (view only) is connected. Refresh KPS Agent.")
