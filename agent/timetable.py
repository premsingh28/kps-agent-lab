"""Weekly timetable / daily routine.

Saved as a "Timetable" tab inside the person's own "PhD Progress Log" Google Sheet, and turned into
repeating Google Calendar events. Every event KPS Agent makes for the timetable is tagged
(extendedProperties.private.kps = "timetable"), so "Add to calendar" can replace them cleanly and
"Remove" deletes only timetable events — never other meetings.
"""
from datetime import date, datetime, time, timedelta

from . import config, google_cal
from .timeutil import now, tz

DAYS = {  # label -> (RRULE BYDAY list, weekday numbers)
    "Every day": (None, [0, 1, 2, 3, 4, 5, 6]),
    "Weekdays (Mon–Fri)": ("MO,TU,WE,TH,FR", [0, 1, 2, 3, 4]),
    "Weekends": ("SA,SU", [5, 6]),
    "Mon, Wed, Fri": ("MO,WE,FR", [0, 2, 4]),
    "Tue, Thu": ("TU,TH", [1, 3]),
    "Mon": ("MO", [0]), "Tue": ("TU", [1]), "Wed": ("WE", [2]), "Thu": ("TH", [3]),
    "Fri": ("FR", [4]), "Sat": ("SA", [5]), "Sun": ("SU", [6]),
}
DAY_OPTIONS = list(DAYS)
TAB = "Timetable"
HEADER = ["Activity", "Days", "Start", "End", "Alert"]
TAG = {"kps": "timetable"}

EXAMPLE = [
    {"Activity": "Morning walk / exercise", "Days": "Every day", "Start": time(7, 0), "End": time(7, 30), "Alert": False},
    {"Activity": "Research work (lab)", "Days": "Weekdays (Mon–Fri)", "Start": time(9, 30), "End": time(13, 0), "Alert": True},
    {"Activity": "Lunch", "Days": "Every day", "Start": time(13, 0), "End": time(14, 0), "Alert": False},
    {"Activity": "Writing / analysis", "Days": "Weekdays (Mon–Fri)", "Start": time(14, 0), "End": time(17, 0), "Alert": True},
    {"Activity": "Plan tomorrow + PhD log", "Days": "Weekdays (Mon–Fri)", "Start": time(17, 0), "End": time(17, 30), "Alert": False},
]


def _t(value):
    if isinstance(value, time):
        return value
    if isinstance(value, datetime):
        return value.time()
    try:
        return time.fromisoformat(str(value).strip()[:5])
    except ValueError:
        return None


def clean(rows):
    """Keep only complete, valid rows."""
    out = []
    for r in rows or []:
        act = str(r.get("Activity") or "").strip()
        s, e = _t(r.get("Start")), _t(r.get("End"))
        days = r.get("Days") if r.get("Days") in DAYS else None
        if act and s and e and days and e > s:
            out.append({"Activity": act, "Days": days, "Start": s, "End": e, "Alert": bool(r.get("Alert"))})
    return out


# ------------------------------------------------------------------ storage (person's own sheet)
def _sheets():
    return google_cal.service("sheets", "v4")


def _sheet_id():
    sid = config.get("PHD_SHEET_ID")
    if not sid:
        raise RuntimeError("Your PhD Progress Log sheet isn't set up yet.")
    return sid


def _ensure_tab():
    sid = _sheet_id()
    meta = _sheets().spreadsheets().get(spreadsheetId=sid, fields="sheets.properties.title").execute()
    if TAB not in [s["properties"]["title"] for s in meta.get("sheets", [])]:
        _sheets().spreadsheets().batchUpdate(
            spreadsheetId=sid, body={"requests": [{"addSheet": {"properties": {"title": TAB}}}]}).execute()
    return sid


def load():
    """Saved timetable rows, or [] if none yet."""
    sid = _ensure_tab()
    values = _sheets().spreadsheets().values().get(spreadsheetId=sid, range=f"{TAB}!A1:E200").execute().get("values", [])
    rows = []
    for v in values[1:]:
        v = list(v) + [""] * (5 - len(v))
        rows.append({"Activity": v[0], "Days": v[1], "Start": _t(v[2]), "End": _t(v[3]),
                     "Alert": str(v[4]).strip().lower() in ("yes", "true", "1")})
    return clean(rows)


def save(rows):
    rows = clean(rows)
    sid = _ensure_tab()
    body = [HEADER] + [[r["Activity"], r["Days"], r["Start"].strftime("%H:%M"), r["End"].strftime("%H:%M"),
                        "yes" if r["Alert"] else "no"] for r in rows]
    _sheets().spreadsheets().values().clear(spreadsheetId=sid, range=f"{TAB}!A1:E200").execute()
    _sheets().spreadsheets().values().update(spreadsheetId=sid, range=f"{TAB}!A1", valueInputOption="RAW",
                                             body={"values": body}).execute()
    return rows


# ------------------------------------------------------------------ calendar
def _first_day(weekdays, start_from):
    for i in range(7):
        d = start_from + timedelta(days=i)
        if d.weekday() in weekdays:
            return d
    return start_from


def _body(row, start_from):
    byday, weekdays = DAYS[row["Days"]]
    day = _first_day(weekdays, start_from)
    s = datetime.combine(day, row["Start"], tz())
    e = datetime.combine(day, row["End"], tz())
    rule = "RRULE:FREQ=DAILY" if byday is None else f"RRULE:FREQ=WEEKLY;BYDAY={byday}"
    minutes = int(config.get("REMINDER_MINUTES", 15))
    url = app_url()
    return {
        "summary": row["Activity"],
        "location": url,  # tapping the reminder shows this link → opens KPS Agent
        "description": f"📲 Open KPS Agent: {url}\n\nFrom your KPS Agent timetable (edit it in KPS Agent → Plan).",
        "start": {"dateTime": s.isoformat(), "timeZone": str(tz())},
        "end": {"dateTime": e.isoformat(), "timeZone": str(tz())},
        "recurrence": [rule],
        "reminders": {"useDefault": False,
                      "overrides": [{"method": "popup", "minutes": minutes}] if row["Alert"] else []},
        "transparency": "opaque",
        "colorId": "7",  # peacock / teal in Google Calendar
        "extendedProperties": {"private": dict(TAG)},
    }


def app_url():
    from . import session

    default = "https://kps-agent-lab.streamlit.app" if session.public_mode() else "https://kps-agent.streamlit.app"
    return str(config.get("APP_URL", default))


def _checkin_body(start_from):
    """Daily nudge to open KPS Agent for the evening check-in (notification at the exact time)."""
    hh, mm = (int(x) for x in str(config.get("CHECKIN_TIME", "21:30")).split(":"))
    s = datetime.combine(start_from, time(hh, mm), tz())
    url = app_url()
    return {
        "summary": "📲 Open KPS Agent — check in your day",
        "location": url,
        "description": f"Tap to open KPS Agent: {url}\n\nTick what you finished today, add a PhD note, "
                       "and see your Focus Score.",
        "start": {"dateTime": s.isoformat(), "timeZone": str(tz())},
        "end": {"dateTime": (s + timedelta(minutes=10)).isoformat(), "timeZone": str(tz())},
        "recurrence": ["RRULE:FREQ=DAILY"],
        "reminders": {"useDefault": False, "overrides": [{"method": "popup", "minutes": 0}]},
        "transparency": "transparent",
        "colorId": "6",
        "extendedProperties": {"private": dict(TAG)},
    }


def _tagged_series(calendar_id="primary"):
    items, token = [], None
    while True:
        resp = google_cal.service().events().list(
            calendarId=calendar_id, privateExtendedProperty="kps=timetable", singleEvents=False,
            showDeleted=False, maxResults=250, pageToken=token).execute()
        items += [i for i in resp.get("items", []) if i.get("status") != "cancelled"]
        token = resp.get("nextPageToken")
        if not token:
            return items


def remove(calendar_id="primary"):
    """Delete only timetable events KPS Agent created in that calendar. Returns how many series were removed."""
    series = _tagged_series(calendar_id)
    for ev in series:
        google_cal.service().events().delete(calendarId=calendar_id, eventId=ev["id"]).execute()
    return len(series)


# ---- the separate, hidden "KPS Timetable" calendar: Google sends the reminders, exactly on time
CAL_NAME = "KPS Timetable"


def reminder_calendar(create=True):
    """Id of the person's 'KPS Timetable' calendar; created (hidden from the main view) if missing."""
    svc = google_cal.service()
    token = None
    while True:
        resp = svc.calendarList().list(minAccessRole="owner", pageToken=token).execute()
        for c in resp.get("items", []):
            if c.get("summary") == CAL_NAME:
                return c["id"]
        token = resp.get("nextPageToken")
        if not token:
            break
    if not create:
        return None
    cal = svc.calendars().insert(body={
        "summary": CAL_NAME, "timeZone": str(tz()),
        "description": "Your daily timetable from KPS Agent, used only for on-time reminders. "
                       "Edit it in KPS Agent → Plan (changes here are replaced)."}).execute()
    import time as _time

    for _ in range(4):  # hide it from the main calendar view (Google needs a moment after creating it)
        try:
            _time.sleep(1.5)
            svc.calendarList().patch(calendarId=cal["id"], body={"selected": False, "colorId": "6"}).execute()
            if not svc.calendarList().get(calendarId=cal["id"]).execute().get("selected"):
                break
        except Exception:
            pass
    return cal["id"]


def apply(rows, start_from=None, calendar_id=None):
    """Make the 'KPS Timetable' calendar match these rows (old copies replaced). Returns a summary."""
    rows = clean(rows)
    start_from = start_from or now().date()
    cal = calendar_id or reminder_calendar()
    removed = remove(cal)
    for r in rows:
        google_cal.service().events().insert(calendarId=cal, body=_body(r, start_from)).execute()
    if str(config.get("DAILY_CHECKIN_REMINDER", "true")).lower() in ("1", "true", "yes"):
        google_cal.service().events().insert(calendarId=cal, body=_checkin_body(start_from)).execute()
    hidden = _hide(cal)
    return {"created": len(rows), "removed": removed, "alerts": sum(1 for r in rows if r["Alert"]), "hidden": hidden}


def _hide(cal):
    """Keep 'KPS Timetable' out of the main calendar view (Google may re-show it after changes)."""
    import time as _time

    svc = google_cal.service()
    for _ in range(5):
        try:
            svc.calendarList().patch(calendarId=cal, body={"selected": False, "colorId": "6"}).execute()
            _time.sleep(1.0)
            if not svc.calendarList().get(calendarId=cal).execute().get("selected"):
                return True
        except Exception:
            _time.sleep(1.0)
    return False


def sync(rows):
    """Mirror the timetable into the separate, HIDDEN 'KPS Timetable' Google calendar, so Google sends the
    reminders exactly on time even when KPS Agent is closed. Never touches the main calendar.
    ON by default (owner's choice); set TIMETABLE_IN_GOOGLE = false in secrets to keep it app-only."""
    rows = clean(rows)
    if str(config.get("TIMETABLE_IN_GOOGLE", "true")).lower() not in ("1", "true", "yes"):
        return {"created": 0, "removed": 0, "alerts": sum(1 for r in rows if r["Alert"]), "google": False}
    return {**apply(rows), "google": True}


def events_for(rows, first_day, days=7):
    """The timetable as event-like dicts for the app's own calendar, Home and scores (not Google)."""
    out = []
    for i, r in enumerate(clean(rows)):
        for d in range(days):
            day = first_day + timedelta(days=d)
            if day.weekday() in DAYS[r["Days"]][1]:
                out.append({"calendar": "plan", "id": f"tt{i}-{day}", "title": r["Activity"], "all_day": False,
                            "start": datetime.combine(day, r["Start"], tz()),
                            "end": datetime.combine(day, r["End"], tz()), "timetable": True, "alert": r["Alert"],
                            "location": "", "meeting_link": "", "link": "", "attendees": []})
    return out


def preview_events(rows, first_day):
    return events_for(rows, first_day, 7)


def alerts(rows, minutes=15, hours=26):
    """Upcoming app alerts (blocks with Alert ticked) for the next `hours` hours, as epoch milliseconds."""
    t = now()
    out = []
    for e in events_for(rows, t.date(), 2):
        at = e["start"] - timedelta(minutes=minutes)
        if e["alert"] and t - timedelta(minutes=10) <= at <= t + timedelta(hours=hours):
            out.append({"at": int(at.timestamp() * 1000), "key": f"{e['start']:%Y-%m-%d %H:%M} {e['title']}",
                        "title": f"⏰ {e['title']} in {minutes} minutes",
                        "body": f"{e['title']} starts at {e['start']:%I:%M %p}".replace(" 0", " ")})
    return out


def calendar_count():
    """How many old timetable series are still in Google Calendar (from the earlier version)."""
    return len(_tagged_series())


def clashes(rows, other_events):
    """Timetable blocks that overlap other (non-timetable) events in the given list."""
    found = []
    for r in clean(rows):
        for ev in other_events:
            if ev["all_day"]:
                continue
            s = ev["start"].astimezone(tz())
            if s.weekday() in DAYS[r["Days"]][1]:
                bs = datetime.combine(s.date(), r["Start"], tz())
                be = datetime.combine(s.date(), r["End"], tz())
                if bs < ev["end"] and be > ev["start"]:
                    found.append(f"“{r['Activity']}” overlaps “{ev['title']}” on {s:%a %d %b}")
    return found
