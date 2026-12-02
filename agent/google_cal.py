"""Google Calendar (and Google Sheets for the PhD log) using a saved refresh token."""
import uuid

from . import config
from .timeutil import parse, tz

SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    # Only files this app creates (the PhD log sheet), not your whole Drive.
    "https://www.googleapis.com/auth/drive.file",
]


def is_configured():
    from . import session

    if session.public_mode():
        return bool(session.access_token())
    return all(config.get(k) for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN"))


def _creds():
    from google.oauth2.credentials import Credentials

    from . import session

    if session.public_mode():  # the signed-in person's own token from Google sign-in
        return Credentials(token=session.access_token())
    return Credentials(
        token=None,
        refresh_token=config.get("GOOGLE_REFRESH_TOKEN"),
        client_id=config.get("GOOGLE_CLIENT_ID"),
        client_secret=config.get("GOOGLE_CLIENT_SECRET"),
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )


def service(name="calendar", version="v3"):
    from googleapiclient.discovery import build

    return build(name, version, credentials=_creds(), cache_discovery=False)


def _event(item):
    s, e = item["start"], item["end"]
    all_day = "date" in s
    start = parse(s.get("dateTime") or s["date"])
    end = parse(e.get("dateTime") or e["date"])
    return {
        "calendar": "google",
        "id": item["id"],
        "title": item.get("summary", "(no title)"),
        "start": start,
        "end": end,
        "all_day": all_day,
        "location": item.get("location", ""),
        "meeting_link": item.get("hangoutLink", ""),
        "link": item.get("htmlLink", ""),
        "attendees": [a.get("email") for a in item.get("attendees", [])],
        "timetable": (item.get("extendedProperties", {}).get("private", {}).get("kps") == "timetable"),
    }


def list_events(start, end):
    items = (
        service()
        .events()
        .list(
            calendarId="primary",
            timeMin=start.isoformat(),
            timeMax=end.isoformat(),
            singleEvents=True,
            orderBy="startTime",
            maxResults=100,
        )
        .execute()
        .get("items", [])
    )
    return [_event(i) for i in items if i.get("status") != "cancelled"]


RRULES = {"daily": "RRULE:FREQ=DAILY", "weekdays": "RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR",
          "weekly": "RRULE:FREQ=WEEKLY", "monthly": "RRULE:FREQ=MONTHLY"}


def create_event(title, start, end, attendees=None, description="", location="", online_meeting=False,
                 repeat=None, repeat_until=None):
    body = {
        "summary": title,
        "description": description,
        "location": location,
        "start": {"dateTime": start.isoformat(), "timeZone": str(tz())},
        "end": {"dateTime": end.isoformat(), "timeZone": str(tz())},
        "attendees": [{"email": a} for a in attendees or []],
        # Phone/laptop alert before the meeting (Google Calendar app notification).
        "reminders": {"useDefault": False, "overrides": [
            {"method": "popup", "minutes": int(config.get("REMINDER_MINUTES", 15))}]},
    }
    if repeat in RRULES:
        rule = RRULES[repeat]
        if repeat_until:  # last date, inclusive
            rule += ";UNTIL=" + repeat_until.strftime("%Y%m%dT235959Z")
        body["recurrence"] = [rule]
    if online_meeting:
        body["conferenceData"] = {
            "createRequest": {"requestId": uuid.uuid4().hex, "conferenceSolutionKey": {"type": "hangoutsMeet"}}
        }
    item = (
        service()
        .events()
        .insert(
            calendarId="primary",
            body=body,
            conferenceDataVersion=1,
            sendUpdates="all" if attendees else "none",
        )
        .execute()
    )
    return {"id": item["id"], "link": item.get("htmlLink", ""), "meeting_link": item.get("hangoutLink", "")}


def update_event(event_id, start=None, end=None, title=None):
    body = {}
    if start:
        body["start"] = {"dateTime": start.isoformat(), "timeZone": str(tz())}
    if end:
        body["end"] = {"dateTime": end.isoformat(), "timeZone": str(tz())}
    if title:
        body["summary"] = title
    item = service().events().patch(calendarId="primary", eventId=event_id, body=body, sendUpdates="all").execute()
    return {"id": item["id"], "link": item.get("htmlLink", "")}


def delete_event(event_id):
    service().events().delete(calendarId="primary", eventId=event_id, sendUpdates="all").execute()
    return {"deleted": event_id}
