"""Who is using the app right now.

Owner mode (default): one person, settings from secrets (your private KPS Agent).
Public mode (PUBLIC_MODE = true): anyone signs in with Google (st.login); everything is per person:
their calendar (their access token), their PhD log sheet, their Gemini key and Outlook link — the last
three are saved in a hidden app-only file in THEIR Google Drive, never on our side.
"""
import json
import time

try:
    import streamlit as st
except ImportError:  # running outside the website (e.g. the notification timer)
    st = None

USER_SETTING_KEYS = ("GEMINI_API_KEY", "OUTLOOK_ICS_URL", "PHD_SHEET_ID")


def _secret(key, default=None):
    try:
        return st.secrets.get(key, default)
    except Exception:
        return default


def public_mode():
    if st is None:
        return False
    return str(_secret("PUBLIC_MODE", "false")).lower() in ("1", "true", "yes")


def logged_in():
    try:
        return bool(st.user.is_logged_in)
    except Exception:
        return False


def user_key():
    """Identifies whose data is shown; used in every cache key so people never see each other's data."""
    if not public_mode():
        return "owner"
    return (st.user.get("email") or st.user.get("sub") or "anonymous") if logged_in() else "anonymous"


def access_token():
    if not (public_mode() and logged_in()):
        return None
    try:
        return st.user.tokens.get("access")
    except Exception:
        return None


def token_expired():
    """Google access tokens last ~1 hour after sign-in."""
    try:
        issued = int(st.user.get("iat") or 0)
    except Exception:
        issued = 0
    return bool(issued) and time.time() > issued + 3300


def settings():
    return st.session_state.setdefault("user_settings", {})


def get(key, default=None):
    return settings().get(key, default)


# ---------------------------------------------------------- Drive app-data storage (per person)
_FILE = "kps_settings.json"


def _drive():
    from googleapiclient.discovery import build

    from . import google_cal
    return build("drive", "v3", credentials=google_cal._creds(), cache_discovery=False)


def load_from_drive():
    drive = _drive()
    found = drive.files().list(spaces="appDataFolder", q=f"name='{_FILE}'", fields="files(id)").execute()
    files = found.get("files", [])
    if not files:
        return {}
    data = drive.files().get_media(fileId=files[0]["id"]).execute()
    return json.loads(data.decode("utf-8") or "{}")


def save(updates):
    """Update this person's settings and store them in their own Drive (hidden app folder)."""
    from googleapiclient.http import MediaInMemoryUpload

    s = settings()
    s.update({k: v for k, v in updates.items() if k in USER_SETTING_KEYS})
    for k in [k for k, v in s.items() if not v]:
        s.pop(k)
    drive = _drive()
    body = json.dumps(s).encode("utf-8")
    media = MediaInMemoryUpload(body, mimetype="application/json")
    found = drive.files().list(spaces="appDataFolder", q=f"name='{_FILE}'", fields="files(id)").execute()
    files = found.get("files", [])
    if files:
        drive.files().update(fileId=files[0]["id"], media_body=media).execute()
    else:
        drive.files().create(body={"name": _FILE, "parents": ["appDataFolder"]}, media_body=media).execute()


def ensure_log_sheet():
    """Find (or create) the person's 'PhD Progress Log' sheet in their Drive."""
    if get("PHD_SHEET_ID"):
        return get("PHD_SHEET_ID")
    from googleapiclient.discovery import build

    from . import google_cal
    drive = _drive()
    found = drive.files().list(
        q="name='PhD Progress Log' and mimeType='application/vnd.google-apps.spreadsheet' and trashed=false",
        fields="files(id)").execute().get("files", [])
    if found:
        sheet_id = found[0]["id"]
    else:
        sheets = build("sheets", "v4", credentials=google_cal._creds(), cache_discovery=False)
        sheet = sheets.spreadsheets().create(body={"properties": {"title": "PhD Progress Log"},
                                                   "sheets": [{"properties": {"title": "Log"}}]}).execute()
        sheet_id = sheet["spreadsheetId"]
        sheets.spreadsheets().values().update(spreadsheetId=sheet_id, range="Log!A1:D1", valueInputOption="RAW",
                                              body={"values": [["Date", "Time", "Project", "Entry"]]}).execute()
    save({"PHD_SHEET_ID": sheet_id})
    return sheet_id


def start():
    """Run once per browser session after sign-in: load the person's saved settings."""
    if st.session_state.get("user_ready") == user_key():
        return
    st.session_state["user_settings"] = {}
    try:
        st.session_state["user_settings"] = load_from_drive()
        ensure_log_sheet()
    except Exception as e:
        st.session_state["user_setup_error"] = str(e)[:300]
    st.session_state["user_ready"] = user_key()
