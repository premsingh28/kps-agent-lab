"""Read-only Outlook calendar from a published calendar link (.ics).

Used when the institute does not allow app registration. Outlook on the web ->
Settings -> Calendar -> Shared calendars -> Publish a calendar -> ICS link.
New Outlook/Teams meetings are made through pre-filled forms (see forms.py).
"""
import re
import time as _time
from datetime import datetime, time

import requests

from . import config
from .timeutil import tz

_cache = {}  # one entry per calendar link, so different people never share a calendar
TEAMS_RE = re.compile(r"https://teams\.microsoft\.com/l/meetup-join/[^\s<>\"]+")


def is_configured():
    return bool(config.get("OUTLOOK_ICS_URL"))


def _calendar():
    url = config.get("OUTLOOK_ICS_URL")
    hit = _cache.get(url)
    if hit and _time.time() - hit[0] < 60:
        return hit[1]
    import icalendar

    r = requests.get(url, timeout=30)
    r.raise_for_status()
    cal = icalendar.Calendar.from_ical(r.content)
    _cache[url] = (_time.time(), cal)
    return cal


def _as_dt(value):
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=tz()), False
    return datetime.combine(value, time.min, tz()), True  # a date = all-day


def day_link(dt):
    d = dt.astimezone(tz())
    return f"https://outlook.office.com/calendar/view/day/{d.year}/{d.month}/{d.day}"


def list_events(start, end):
    import recurring_ical_events

    out = []
    for ev in recurring_ical_events.of(_calendar()).between(start, end):
        if str(ev.get("STATUS", "")).upper() == "CANCELLED":
            continue
        s, all_day = _as_dt(ev.get("DTSTART").dt)
        e = _as_dt(ev.get("DTEND").dt)[0] if ev.get("DTEND") else s
        text = f"{ev.get('DESCRIPTION', '')} {ev.get('LOCATION', '')} {ev.get('X-MICROSOFT-SKYPETEAMSMEETINGURL', '')}"
        teams = TEAMS_RE.search(text)
        out.append({
            "calendar": "outlook",
            "id": str(ev.get("UID", "")),
            "title": str(ev.get("SUMMARY", "Busy")),
            "start": s,
            "end": e,
            "all_day": all_day,
            "location": str(ev.get("LOCATION", "")),
            "meeting_link": teams.group(0) if teams else "",
            "link": day_link(s),
            "attendees": [],
        })
    return out


def _read_only(*args, **kwargs):
    raise RuntimeError("Outlook is connected read-only. Open the event in Outlook to change it.")


create_event = update_event = delete_event = _read_only
