"""The actions the AI brain is allowed to take. Same tools work with any brain."""
from datetime import datetime, time, timedelta

from . import config, forms, google_cal, outlook_cal, outlook_ics, phd_log, progress
from .timeutil import fmt, fmt_time, now, parse, tz

CALENDARS = {"google": google_cal, "outlook": outlook_cal}


def _mod(name):
    """Outlook: full access through Microsoft Graph if set up, else the read-only calendar link."""
    if name == "outlook" and not CALENDARS["outlook"].is_configured() and outlook_ics.is_configured():
        return outlook_ics
    return CALENDARS[name]


def writable(name):
    return CALENDARS[name].is_configured()


def connected():
    return [name for name in CALENDARS if _mod(name).is_configured()]


def default_calendar():
    names = connected()
    preferred = config.get("DEFAULT_CALENDAR", "google")
    return preferred if preferred in names else (names[0] if names else None)


def _pick(calendar):
    names = connected()
    if not names:
        raise RuntimeError("No calendar is connected yet. Run setup_google.py or setup_microsoft.py.")
    if calendar in (None, "", "all"):
        return names
    if calendar not in names:
        raise RuntimeError(f"The {calendar} calendar is not connected. Connected: {', '.join(names)}.")
    return [calendar]


def _collect(start, end, calendar="all"):
    events, errors = [], {}
    for name in _pick(calendar):
        try:
            events += _mod(name).list_events(start, end)
        except Exception as e:  # one calendar failing should not hide the other
            errors[name] = str(e)
    events.sort(key=lambda ev: ev["start"])
    return events, errors


def _show(ev):
    return {
        "calendar": ev["calendar"],
        "event_id": ev["id"],
        "title": ev["title"],
        "when": "all day " + ev["start"].strftime("%a %d %b") if ev["all_day"]
        else f"{fmt(ev['start'])} to {fmt_time(ev['end'])}",
        "location": ev["location"],
        "meeting_link": ev["meeting_link"],
        "attendees": ev["attendees"],
    }


# ---------------------------------------------------------------- tools

def list_events(start, end, calendar="all"):
    events, errors = _collect(parse(start), parse(end), calendar)
    out = {"events": [_show(e) for e in events]}
    if errors:
        out["errors"] = errors
    return out


def find_free_slots(date, duration_minutes=60, end_date=None, day_start="09:00", day_end="18:00"):
    first = parse(date).date()
    last = parse(end_date).date() if end_date else first
    duration = timedelta(minutes=int(duration_minutes))
    ds, de = time.fromisoformat(day_start), time.fromisoformat(day_end)
    window_start = datetime.combine(first, ds, tz())
    window_end = datetime.combine(last, de, tz())
    events, errors = _collect(window_start, window_end)
    busy = [(e["start"], e["end"]) for e in events if not e["all_day"]]

    days = {}
    day = first
    while day <= last:
        cursor = max(datetime.combine(day, ds, tz()), now().replace(second=0, microsecond=0))
        stop = datetime.combine(day, de, tz())
        slots = []
        for b_start, b_end in sorted(busy):
            if b_end <= cursor or b_start >= stop:
                continue
            if b_start - cursor >= duration:
                slots.append(f"{fmt_time(cursor)} to {fmt_time(b_start)}")
            cursor = max(cursor, b_end)
        if stop - cursor >= duration:
            slots.append(f"{fmt_time(cursor)} to {fmt_time(stop)}")
        days[day.strftime("%a %d %b %Y")] = slots or ["no free slot"]
        day += timedelta(days=1)
    out = {"free_slots": days, "working_hours": f"{day_start}-{day_end}"}
    if errors:
        out["errors"] = errors
    return out


def create_event(title, start, end=None, calendar=None, online_meeting=False, attendees=None,
                 description="", location="", confirmed=False, repeat="none", repeat_until=None):
    s = parse(start)
    e = parse(end) if end else s + timedelta(hours=1)
    if e <= s:
        return {"error": "End time must be after start time."}
    if s < now() - timedelta(minutes=5):
        return {"error": f"{fmt(s)} is in the past. Ask the user for the correct date/time."}
    if not calendar:
        calendar = "outlook" if online_meeting else default_calendar()
    # Outlook without app permission: open a pre-filled Teams/Outlook form instead.
    use_form = calendar == "outlook" and not writable("outlook")
    if not use_form:
        _pick(calendar)
    attendees = [a.strip() for a in (attendees or []) if a and "@" in a]

    clashes, _ = _collect(s, e) if connected() else ([], {})
    clashes = [c for c in clashes if not c["all_day"]]
    reasons = []
    if attendees and not use_form:  # with a form, the user reviews invitees before pressing Send
        reasons.append("invitations will be emailed to " + ", ".join(attendees))
    if clashes:
        reasons.append("it clashes with " + "; ".join(f"'{c['title']}' ({fmt_time(c['start'])}-{fmt_time(c['end'])})" for c in clashes))
    repeat = (repeat or "none").lower()
    repeats = repeat in ("daily", "weekdays", "weekly", "monthly")
    until = parse(repeat_until).date() if repeat_until else None
    summary = (f"'{title}' on {fmt(s)} to {fmt_time(e)} in {calendar} calendar"
               + (f", repeating {repeat}" + (f" until {until:%d %b %Y}" if until else "") if repeats else "")
               + (" with a Teams link" if online_meeting and calendar == "outlook" else "")
               + (" with a Google Meet link" if online_meeting and calendar == "google" else ""))
    if reasons and not confirmed:
        return {"status": "needs_confirmation", "summary": summary, "reasons": reasons,
                "instruction": "Ask the user yes/no. Call create_event again with confirmed=true only if they say yes."}

    if use_form:
        app = "Teams" if online_meeting else "Outlook"
        url = (forms.teams_meeting(title, s, e, attendees, description) if online_meeting
               else forms.outlook_event(title, s, e, attendees, description, location))
        return {"status": "form_ready", "app": app, "url": url, "summary": summary, "calendar": "outlook",
                "start": s.isoformat(),
                "instruction": f"NOT booked yet. Tell the user the {app} form is ready with everything filled in: "
                               f"they must click the 'Open {app}' button and press Send/Save."
                               + (f" The form cannot pre-fill repeats: tell them to set Repeat = {repeat} in the form."
                                  if repeats else "")}

    if calendar == "google":
        result = google_cal.create_event(title, s, e, attendees, description, location, bool(online_meeting),
                                         repeat=repeat if repeats else None, repeat_until=until)
    else:
        result = CALENDARS[calendar].create_event(title, s, e, attendees, description, location, bool(online_meeting))
    return {"status": "created", "summary": summary, "calendar": calendar, "start": s.isoformat(),
            "reminder": f"{int(config.get('REMINDER_MINUTES', 15))} minutes before", **result}


def _outlook_read_only(calendar):
    if calendar == "outlook" and not writable("outlook"):
        return {"error": "Outlook is read-only here. Ask the user to open the event in Outlook to move or cancel it "
                         "(the Schedule tab has a link on every event)."}
    return None


def reschedule_event(calendar, event_id, new_start, new_end=None, new_title=None):
    if _outlook_read_only(calendar):
        return _outlook_read_only(calendar)
    _pick(calendar)
    s = parse(new_start) if new_start else None
    e = parse(new_end) if new_end else (s + timedelta(hours=1) if s else None)
    result = CALENDARS[calendar].update_event(event_id, s, e, new_title)
    return {"status": "updated", "new_time": f"{fmt(s)} to {fmt_time(e)}" if s else "unchanged",
            "calendar": calendar, "start": s.isoformat() if s else "", **result}


def cancel_event(calendar, event_id, confirmed=False):
    if _outlook_read_only(calendar):
        return _outlook_read_only(calendar)
    _pick(calendar)
    if not confirmed:
        return {"status": "needs_confirmation",
                "instruction": "Tell the user which event will be cancelled and ask yes/no. Call again with confirmed=true only after yes."}
    return {"status": "cancelled", **CALENDARS[calendar].delete_event(event_id)}


def lookup_contact(name):
    contacts = dict(config.get("contacts", {}) or {})
    key = name.lower().replace("dr.", "").replace("prof.", "").strip()
    matches = {k: v for k, v in contacts.items() if key in k.lower() or k.lower() in key}
    if not matches:
        return {"found": False, "note": "Not in contacts. Ask the user for the email, or create the event without inviting them."}
    return {"found": True, "matches": matches}


def _today_items():
    start = datetime.combine(now().date(), time.min, tz())
    events, _ = _collect(start, start + timedelta(days=1))
    return progress.items_from_events(events)


def check_in(items, status="done"):
    """Mark today's timetable blocks / meetings as done or skipped, e.g. items='research work and guide meeting'."""
    status = "skipped" if str(status).lower().startswith(("skip", "miss", "no")) else "done"
    today = _today_items()
    found = progress.match(items, today)
    if not found:
        return {"error": "Couldn't match that to today's plan.", "today_items": [i["label"] for i in today]}
    progress.mark({i["key"]: status for i in found}, today)
    return {"marked": [i["label"] for i in found], "status": status}


def get_scores():
    """Focus Score and work / meeting / PhD-log scores for the last 7 days."""
    start = datetime.combine(now().date() - timedelta(days=6), time.min, tz())
    events, _ = _collect(start, start + timedelta(days=7))
    res = progress.scores(progress.items_from_events(events), progress.load(14), len(phd_log.get_entries(7)),
                          int(config.get("WEEKLY_LOG_GOAL", 5)))
    return {"overall": res["overall"], "work": res["work"], "meetings": res["meeting"], "tasks": res["task"],
            "phd_log": res["log"], "not_checked_in": res["unmarked"], "summary": progress.summary(res)}


def log_phd_progress(entry, project=""):
    return phd_log.add_entry(entry, project)


def get_phd_progress(days=7):
    entries = phd_log.get_entries(days)
    return {"days": int(days), "entries": entries, "count": len(entries)}


FUNCS = {f.__name__: f for f in (list_events, find_free_slots, create_event, reschedule_event,
                                 cancel_event, lookup_contact, log_phd_progress, get_phd_progress,
                                 check_in, get_scores)}

_dt = "ISO date-time in the user's timezone, e.g. 2026-12-03T15:00"
TOOL_SPECS = [
    {"name": "list_events", "description": "List calendar events between two times (both calendars by default).",
     "parameters": {"type": "object", "properties": {
         "start": {"type": "string", "description": _dt},
         "end": {"type": "string", "description": _dt},
         "calendar": {"type": "string", "enum": ["all", "google", "outlook"]}},
         "required": ["start", "end"]}},
    {"name": "find_free_slots", "description": "Find free time across both calendars within working hours.",
     "parameters": {"type": "object", "properties": {
         "date": {"type": "string", "description": "First day, YYYY-MM-DD"},
         "end_date": {"type": "string", "description": "Optional last day, YYYY-MM-DD"},
         "duration_minutes": {"type": "integer"},
         "day_start": {"type": "string", "description": "HH:MM, default 09:00"},
         "day_end": {"type": "string", "description": "HH:MM, default 18:00"}},
         "required": ["date"]}},
    {"name": "create_event", "description": "Book a meeting/event. online_meeting=true makes a Teams link on outlook or a Meet link on google.",
     "parameters": {"type": "object", "properties": {
         "title": {"type": "string"},
         "start": {"type": "string", "description": _dt},
         "end": {"type": "string", "description": _dt + ". Default: 1 hour after start"},
         "calendar": {"type": "string", "enum": ["google", "outlook"]},
         "online_meeting": {"type": "boolean"},
         "attendees": {"type": "array", "items": {"type": "string"}, "description": "Email addresses to invite"},
         "description": {"type": "string"},
         "location": {"type": "string"},
         "confirmed": {"type": "boolean", "description": "true only after the user said yes to a needs_confirmation"},
         "repeat": {"type": "string", "enum": ["none", "daily", "weekdays", "weekly", "monthly"],
                    "description": "Repeating meeting, e.g. 'every Monday' = weekly starting on the next Monday"},
         "repeat_until": {"type": "string", "description": "Optional last date YYYY-MM-DD for a repeating meeting"}},
         "required": ["title", "start"]}},
    {"name": "reschedule_event", "description": "Move an event to a new time (event_id from list_events).",
     "parameters": {"type": "object", "properties": {
         "calendar": {"type": "string", "enum": ["google", "outlook"]},
         "event_id": {"type": "string"},
         "new_start": {"type": "string", "description": _dt},
         "new_end": {"type": "string", "description": _dt},
         "new_title": {"type": "string"}},
         "required": ["calendar", "event_id", "new_start"]}},
    {"name": "cancel_event", "description": "Cancel/delete an event (event_id from list_events).",
     "parameters": {"type": "object", "properties": {
         "calendar": {"type": "string", "enum": ["google", "outlook"]},
         "event_id": {"type": "string"},
         "confirmed": {"type": "boolean"}},
         "required": ["calendar", "event_id"]}},
    {"name": "lookup_contact", "description": "Find a person's email address from the saved contacts by name.",
     "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}},
    {"name": "log_phd_progress", "description": "Save a PhD progress note (what was done, results, next steps).",
     "parameters": {"type": "object", "properties": {
         "entry": {"type": "string"},
         "project": {"type": "string", "description": "Optional: chapter / paper / experiment name"}},
         "required": ["entry"]}},
    {"name": "get_phd_progress", "description": "Read PhD progress notes from the last N days.",
     "parameters": {"type": "object", "properties": {"days": {"type": "integer"}}, "required": []}},
    {"name": "check_in", "description": "Mark today's timetable blocks or meetings as done or skipped "
                                        "(\"I finished research work and attended the guide meeting\").",
     "parameters": {"type": "object", "properties": {
         "items": {"type": "string", "description": "What the user did/skipped, in their words"},
         "status": {"type": "string", "enum": ["done", "skipped"]}},
         "required": ["items"]}},
    {"name": "get_scores", "description": "The user's Focus Score and work, meeting, task and PhD-log scores for the last 7 days.",
     "parameters": {"type": "object", "properties": {}, "required": []}},
]


def run_tool(name, args):
    fn = FUNCS.get(name)
    if not fn:
        return {"error": f"Unknown tool {name}"}
    try:
        return fn(**(args or {}))
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}
