"""Step 1: set your app password and Gemini key (typing is hidden)."""
from getpass import getpass

import secrets_util

print("=== PhD Assistant - basic setup ===\n")
values = {}
pw = getpass("Choose a password for the website (hidden): ").strip()
if pw:
    values["APP_PASSWORD"] = pw
key = getpass("Paste your Gemini API key from aistudio.google.com (hidden, Enter to skip): ").strip()
if key:
    values["GEMINI_API_KEY"] = key
current = secrets_util.load()
values.setdefault("BRAIN", current.get("BRAIN", "gemini"))
values.setdefault("GEMINI_MODEL", current.get("GEMINI_MODEL", "gemini-3.5-flash-lite"))
values.setdefault("TIMEZONE", current.get("TIMEZONE", "Asia/Kolkata"))
values.setdefault("DEFAULT_CALENDAR", current.get("DEFAULT_CALENDAR", "google"))
secrets_util.update(values)

print("\nOptional: add contacts so you can say 'meeting with my advisor'.")
contacts = {}
while True:
    name = input("Contact name (Enter to finish): ").strip()
    if not name:
        break
    email = input(f"Email for {name}: ").strip()
    if "@" in email:
        contacts[name] = email
if contacts:
    secrets_util.update({"contacts": contacts})
print("\nDone. Next: python setup_google.py  and  python setup_microsoft.py")
