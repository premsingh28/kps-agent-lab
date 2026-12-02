"""KPS Agent → ntfy push notifications (runs every 5 minutes on GitHub Actions, free).

Sends to the owner's secret ntfy topic (phone app "ntfy"); tapping a notification opens KPS Agent:
  • timetable blocks with 🔔 — 15 minutes before
  • meetings in Google Calendar (and Outlook link, if set) — 15 minutes before
  • morning plan for the day        (MORNING_TIME, default 06:05)
  • evening check-in nudge          (CHECKIN_TIME, default 21:30)
  • weekly Focus Score              (Sunday at WEEKLY_TIME, default 20:00)
Already-sent messages are remembered in a "Notify" tab of the PhD Progress Log sheet, so nothing repeats.

Settings come from environment variables. On GitHub they come from ONE secret, KPS_SECRETS, that holds
TOML lines (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN, PHD_SHEET_ID, NTFY_TOPIC, …).
Nothing secret is ever printed.

Local test:   .venv\\Scripts\\python.exe notify_cron.py --dry-run      (shows what would be sent)
              .venv\\Scripts\\python.exe notify_cron.py --test         (sends one test notification)
"""
import json
import os
import sys
import tomllib
from datetime import datetime, time, timedelta

import requests

# ---- settings: KPS_SECRETS (GitHub) or .streamlit/secrets.toml (laptop) → environment
_raw = os.environ.get("KPS_SECRETS")
if not _raw and os.path.exists(".streamlit/secrets.toml"):
    _raw = open(".streamlit/secrets.toml", encoding="utf-8").read()
if _raw:
    for k, v in tomllib.loads(_raw).items():
        if isinstance(v, (str, int, float, bool)):
            os.environ.setdefault(k, str(v))

from agent import config, google_cal, outlook_ics, phd_log, progress, timetable  # noqa: E402
from agent.timeutil import fmt_time, now, tz  # noqa: E402

TOPIC = config.get("NTFY_TOPIC")
SERVER = config.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
APP_URL = config.get("APP_URL", "https://kps-agent.streamlit.app")
MINUTES = int(config.get("REMINDER_MINUTES", 15))
LATE_OK = timedelta(minutes=25)    # GitHub's timer can run late; still send if this late
EARLY_OK = timedelta(minutes=3)    # send a little early rather than late
TAB = "Notify"


def clock(key, default):
    h, m = (int(x) for x in str(config.get(key, default)).split(":"))
    return time(h, m)


# ------------------------------------------------------------------ memory of sent messages
def _sheets():
    return google_cal.service("sheets", "v4")


def sent_keys():
    sid = config.get("PHD_SHEET_ID")
    meta = _sheets().spreadsheets().get(spreadsheetId=sid, fields="sheets.properties.title").execute()
    if TAB not in [s["properties"]["title"] for s in meta.get("sheets", [])]:
        _sheets().spreadsheets().batchUpdate(spreadsheetId=sid, body={"requests": [
            {"addSheet": {"properties": {"title": TAB}}}]}).execute()
        return []
    rows = _sheets().spreadsheets().values().get(spreadsheetId=sid, range=f"{TAB}!A1:B400").execute().get("values", [])
    return [r[0] for r in rows if r]


def remember(keys, old):
    allk = (old + keys)[-300:]
    sid = config.get("PHD_SHEET_ID")
    _sheets().spreadsheets().values().clear(spreadsheetId=sid, range=f"{TAB}!A1:B400").execute()
    stamp = now().strftime("%Y-%m-%d %H:%M")
    _sheets().spreadsheets().values().update(spreadsheetId=sid, range=f"{TAB}!A1", valueInputOption="RAW",
                                             body={"values": [[k, stamp] for k in allk]}).execute()


# ------------------------------------------------------------------ what is due
def due_messages(t):
    msgs = []
    today = t.date()

    def within(at):  # now is between 3 min before and 25 min after the send time
        return at - EARLY_OK <= t <= at + LATE_OK

    rows = timetable.load()
    plan_today = timetable.events_for(rows, today, 2)
    for e in plan_today:
        at = e["start"] - timedelta(minutes=MINUTES)
        if e["alert"] and within(at):
            msgs.append({"key": f"tt|{e['start']:%Y-%m-%d %H:%M}|{e['title']}",
                         "title": f"⏰ {e['title']} in {MINUTES} minutes",
                         "message": f"{e['title']} starts at {fmt_time(e['start'])}. Tap to open KPS Agent.",
                         "tags": ["alarm_clock"], "priority": 4})

    start = datetime.combine(today, time.min, tz())
    meetings = [m for m in google_cal.list_events(start, start + timedelta(days=2))
                if not m["all_day"] and not m.get("timetable")]
    if config.get("OUTLOOK_ICS_URL"):
        try:
            meetings += [m for m in outlook_ics.list_events(start, start + timedelta(days=2)) if not m["all_day"]]
        except Exception:
            pass
    for m in meetings:
        at = m["start"] - timedelta(minutes=MINUTES)
        if within(at):
            extra = " · Teams/Meet link in KPS Agent" if m.get("meeting_link") else ""
            msgs.append({"key": f"mt|{m['start']:%Y-%m-%d %H:%M}|{m['title']}",
                         "title": f"👥 {m['title']} in {MINUTES} minutes",
                         "message": f"Starts at {fmt_time(m['start'])}{extra}.",
                         "tags": ["busts_in_silhouette"], "priority": 4})

    morning = datetime.combine(today, clock("MORNING_TIME", "06:05"), tz())
    if within(morning):
        todays = sorted([e for e in plan_today if e["start"].date() == today]
                        + [m for m in meetings if m["start"].astimezone(tz()).date() == today], key=lambda e: e["start"])
        lines = [f"{fmt_time(e['start'])} {e['title']}" for e in todays[:12]]
        n_meet = sum(1 for e in todays if not e.get("timetable"))
        msgs.append({"key": f"am|{today}", "title": f"🌅 Good morning — {n_meet} meeting{'s' if n_meet != 1 else ''} today",
                     "message": "\n".join(lines) or "Nothing planned today.", "tags": ["sunrise"], "priority": 3})

    checkin = datetime.combine(today, clock("CHECKIN_TIME", "21:30"), tz())
    if within(checkin):
        msgs.append({"key": f"ci|{today}", "title": "📲 Check in your day",
                     "message": "Tap to open KPS Agent: tick what you finished and add a PhD note.",
                     "tags": ["white_check_mark"], "priority": 3})

    weekly = datetime.combine(today, clock("WEEKLY_TIME", "20:00"), tz())
    if today.weekday() == 6 and within(weekly):
        try:
            evs = timetable.events_for(rows, today - timedelta(days=6), 7)
            s0 = datetime.combine(today - timedelta(days=6), time.min, tz())
            evs += [m for m in google_cal.list_events(s0, s0 + timedelta(days=7)) if not m.get("timetable")]
            res = progress.scores(progress.items_from_events(evs), progress.load(14), len(phd_log.get_entries(7)),
                                  int(config.get("WEEKLY_LOG_GOAL", 5)))
            msgs.append({"key": f"wk|{today}", "title": f"🎯 Your Focus Score this week: {res['overall']}%",
                         "message": progress.summary(res), "tags": ["dart"], "priority": 3})
        except Exception:
            pass
    return msgs


def send(msg):
    r = requests.post(SERVER, timeout=20, data=json.dumps({
        "topic": TOPIC, "title": msg["title"], "message": msg["message"], "click": APP_URL,
        "tags": msg.get("tags", []), "priority": msg.get("priority", 3),
        "actions": [{"action": "view", "label": "Open KPS Agent", "url": APP_URL}]}).encode("utf-8"))
    r.raise_for_status()


def main():
    if not TOPIC:
        sys.exit("NTFY_TOPIC is not set.")
    if "--test" in sys.argv:
        send({"title": "✅ KPS Agent is connected", "message": "Notifications work. Tap to open KPS Agent.",
              "tags": ["tada"], "priority": 4})
        print("test notification sent")
        return
    t = now()
    msgs = due_messages(t)
    if "--dry-run" in sys.argv:
        print(f"{t:%a %d %b %H:%M}: {len(msgs)} due →", [m["title"] for m in msgs])
        return
    old = sent_keys()
    new = [m for m in msgs if m["key"] not in old]
    for m in new:
        send(m)
    if new:
        remember([m["key"] for m in new], old)
    print(f"{t:%H:%M} sent {len(new)} notification(s)")  # no secrets in logs


if __name__ == "__main__":
    main()
