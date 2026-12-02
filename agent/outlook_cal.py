"""Outlook calendar + Microsoft Teams meetings through Microsoft Graph."""
import time

import requests

from . import config
from .timeutil import parse_utc_naive, to_utc_naive

GRAPH = "https://graph.microsoft.com/v1.0"
SCOPES = ["Calendars.ReadWrite", "User.Read"]

# Microsoft gives a new refresh token on every refresh; keep the newest in memory.
_state = {"access_token": None, "expires": 0, "refresh_token": None}


def is_configured():
    return bool(config.get("MS_CLIENT_ID") and config.get("MS_REFRESH_TOKEN"))


def _token():
    if _state["access_token"] and time.time() < _state["expires"] - 120:
        return _state["access_token"]
    import msal

    app = msal.PublicClientApplication(
        config.get("MS_CLIENT_ID"),
        authority=f"https://login.microsoftonline.com/{config.get('MS_TENANT', 'organizations')}",
    )
    rt = _state["refresh_token"] or config.get("MS_REFRESH_TOKEN")
    result = app.acquire_token_by_refresh_token(rt, scopes=SCOPES)
    if "access_token" not in result:
        raise RuntimeError(
            "Microsoft sign-in expired or was refused. Run setup_microsoft.py again. "
            f"Details: {result.get('error_description', result.get('error'))}"
        )
    _state.update(
        access_token=result["access_token"],
        expires=time.time() + int(result.get("expires_in", 3600)),
        refresh_token=result.get("refresh_token", rt),
    )
    return _state["access_token"]


def _call(method, path, **kwargs):
    headers = {
        "Authorization": f"Bearer {_token()}",
        "Prefer": 'outlook.timezone="UTC"',
        "Content-Type": "application/json",
    }
    r = requests.request(method, GRAPH + path, headers=headers, timeout=30, **kwargs)
    if r.status_code >= 400:
        raise RuntimeError(f"Outlook error {r.status_code}: {r.text[:300]}")
    return r.json() if r.content else {}


def _event(item):
    online = item.get("onlineMeeting") or {}
    return {
        "calendar": "outlook",
        "id": item["id"],
        "title": item.get("subject") or "(no title)",
        "start": parse_utc_naive(item["start"]["dateTime"]),
        "end": parse_utc_naive(item["end"]["dateTime"]),
        "all_day": item.get("isAllDay", False),
        "location": (item.get("location") or {}).get("displayName", ""),
        "meeting_link": online.get("joinUrl", ""),
        "link": item.get("webLink", ""),
        "attendees": [a["emailAddress"].get("address") for a in item.get("attendees", [])],
    }


def list_events(start, end):
    data = _call(
        "GET",
        "/me/calendarView",
        params={
            "startDateTime": to_utc_naive(start) + "Z",
            "endDateTime": to_utc_naive(end) + "Z",
            "$select": "subject,start,end,isAllDay,location,onlineMeeting,attendees,isCancelled,webLink",
            "$orderby": "start/dateTime",
            "$top": "100",
        },
    )
    return [_event(i) for i in data.get("value", []) if not i.get("isCancelled")]


def create_event(title, start, end, attendees=None, description="", location="", online_meeting=False):
    body = {
        "subject": title,
        "body": {"contentType": "text", "content": description or ""},
        "start": {"dateTime": to_utc_naive(start), "timeZone": "UTC"},
        "end": {"dateTime": to_utc_naive(end), "timeZone": "UTC"},
        "attendees": [{"emailAddress": {"address": a}, "type": "required"} for a in attendees or []],
    }
    if location:
        body["location"] = {"displayName": location}
    if online_meeting:
        body["isOnlineMeeting"] = True
        body["onlineMeetingProvider"] = "teamsForBusiness"
    item = _call("POST", "/me/events", json=body)
    return {
        "id": item["id"],
        "link": item.get("webLink", ""),
        "meeting_link": (item.get("onlineMeeting") or {}).get("joinUrl", ""),
    }


def update_event(event_id, start=None, end=None, title=None):
    body = {}
    if start:
        body["start"] = {"dateTime": to_utc_naive(start), "timeZone": "UTC"}
    if end:
        body["end"] = {"dateTime": to_utc_naive(end), "timeZone": "UTC"}
    if title:
        body["subject"] = title
    item = _call("PATCH", f"/me/events/{event_id}", json=body)
    return {"id": item["id"], "link": item.get("webLink", "")}


def delete_event(event_id):
    _call("DELETE", f"/me/events/{event_id}")
    return {"deleted": event_id}
