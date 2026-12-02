"""Daily check-in and performance scores.

Planned items come from the calendar: timetable blocks ("work") and real meetings ("meeting").
The person marks each one Done / Skipped (tap or voice). Check-ins are stored in a "Progress" tab
of their own PhD Progress Log sheet. Scores (0-100) are calculated for the last 7 days.
"""
import difflib
import re
from datetime import date, datetime, time, timedelta

from . import config, google_cal
from .timeutil import fmt_time, now, tz

TAB = "Progress"
HEADER = ["Date", "Time", "Item", "Kind", "Status"]


# ------------------------------------------------------------------ planned items
def items_from_events(events):
    """Turn calendar events into check-in items (skips all-day events)."""
    out = []
    for e in events:
        if e["all_day"]:
            continue
        s = e["start"].astimezone(tz())
        out.append({"key": f"{s:%Y-%m-%d}|{s:%H:%M}|{e['title']}", "date": s.date(), "time": f"{s:%H:%M}",
                    "title": e["title"], "kind": "work" if e.get("timetable") else "meeting",
                    "start": e["start"], "end": e["end"], "label": f"{fmt_time(s)} · {e['title']}"})
    return sorted(out, key=lambda i: i["start"])


# ------------------------------------------------------------------ storage
def _sheets():
    return google_cal.service("sheets", "v4")


def _sheet_id():
    sid = config.get("PHD_SHEET_ID")
    if not sid:
        raise RuntimeError("Your PhD Progress Log sheet isn't set up yet.")
    meta = _sheets().spreadsheets().get(spreadsheetId=sid, fields="sheets.properties.title").execute()
    if TAB not in [s["properties"]["title"] for s in meta.get("sheets", [])]:
        _sheets().spreadsheets().batchUpdate(
            spreadsheetId=sid, body={"requests": [{"addSheet": {"properties": {"title": TAB}}}]}).execute()
        _sheets().spreadsheets().values().update(spreadsheetId=sid, range=f"{TAB}!A1", valueInputOption="RAW",
                                                 body={"values": [HEADER]}).execute()
    return sid


def _row_key(v):
    v = list(v) + ["", "", ""]
    return f"{v[0]}|{v[1]}|{v[2]}"


def load(days=400):
    """{key: status} for check-ins in the last `days` days."""
    sid = _sheet_id()
    values = _sheets().spreadsheets().values().get(spreadsheetId=sid, range=f"{TAB}!A2:E5000").execute().get("values", [])
    since = now().date() - timedelta(days=days)
    out = {}
    for v in values:
        v = list(v) + [""] * (5 - len(v))
        try:
            if date.fromisoformat(v[0]) < since:
                continue
        except ValueError:
            continue
        out[f"{v[0]}|{v[1]}|{v[2]}"] = v[4]
    return out


def mark(statuses, items):
    """statuses: {key: 'done'|'skipped'} for the given items. Replaces earlier marks for those keys."""
    sid = _sheet_id()
    values = _sheets().spreadsheets().values().get(spreadsheetId=sid, range=f"{TAB}!A2:E5000").execute().get("values", [])
    by_key = {i["key"]: i for i in items}
    cutoff = (now().date() - timedelta(days=400)).isoformat()  # keep more than a year of history
    keep = [v for v in values if v and _row_key(v) not in statuses and v[0] >= cutoff]
    for key, status in statuses.items():
        it = by_key.get(key)
        if it and status in ("done", "skipped"):
            keep.append([it["date"].isoformat(), it["time"], it["title"], it["kind"], status])
    keep.sort(key=lambda v: (v[0], v[1]))
    _sheets().spreadsheets().values().clear(spreadsheetId=sid, range=f"{TAB}!A2:E5000").execute()
    if keep:
        _sheets().spreadsheets().values().update(spreadsheetId=sid, range=f"{TAB}!A2", valueInputOption="RAW",
                                                 body={"values": keep}).execute()


# ------------------------------------------------------------------ scores
def _pct(done, total):
    return round(100 * done / total) if total else None


def scores(items, marks, log_notes, log_goal=5):
    """items: planned items of the last 7 days (only ones that have already started count)."""
    t = now()
    due = [i for i in items if i["start"] <= t]
    work = [i for i in due if i["kind"] == "work"]
    meet = [i for i in due if i["kind"] == "meeting"]
    done = lambda lst: sum(1 for i in lst if marks.get(i["key"]) == "done")
    res = {
        "work": _pct(done(work), len(work)), "work_n": (done(work), len(work)),
        "meeting": _pct(done(meet), len(meet)), "meeting_n": (done(meet), len(meet)),
        "task": _pct(done(due), len(due)), "task_n": (done(due), len(due)),
        "log": min(100, round(100 * log_notes / log_goal)) if log_goal else None, "log_n": (log_notes, log_goal),
        "unmarked": sum(1 for i in due if i["key"] not in marks),
    }
    parts = [res[k] for k in ("work", "meeting", "log") if res[k] is not None]
    res["overall"] = round(sum(parts) / len(parts)) if parts else 0
    trend = []
    for d in range(6, -1, -1):
        day = t.date() - timedelta(days=d)
        day_items = [i for i in due if i["date"] == day]
        trend.append((day, _pct(done(day_items), len(day_items))))
    res["trend"] = trend
    return res


def day_result(items, marks):
    """One day's plan with status per item and the day's score."""
    rows = [{**i, "status": marks.get(i["key"], "")} for i in items]
    due = [r for r in rows if r["start"] <= now()]
    return {"rows": rows, "score": _pct(sum(1 for r in due if r["status"] == "done"), len(due)),
            "done": sum(1 for r in rows if r["status"] == "done"),
            "skipped": sum(1 for r in rows if r["status"] == "skipped"),
            "unmarked": sum(1 for r in due if not r["status"])}


def summary(res):
    w, m, l = res["work_n"], res["meeting_n"], res["log_n"]
    return (f"This week my Focus Score is {res['overall']}%: "
            f"{w[0]}/{w[1]} planned work blocks done, {m[0]}/{m[1]} meetings attended, "
            f"{l[0]} PhD log notes (goal {l[1]}).")


# ------------------------------------------------------------------ voice check-in helpers
def match(text, items):
    """Find today's items mentioned in text, e.g. 'finished research work and the guide meeting'."""
    text = text.lower()
    found = []
    for part in re.split(r",|\band\b|\&|\bplus\b", text):
        words = set(re.findall(r"[a-z]{3,}", part)) - {"the", "with", "finished", "completed", "did", "done", "attended",
                                                       "skipped", "missed", "today", "my", "meeting", "block"}
        best, best_score = None, 0.0
        for it in items:
            title_words = set(re.findall(r"[a-z]{3,}", it["title"].lower()))
            overlap = len(words & title_words) / max(1, len(words)) if words else 0
            ratio = difflib.SequenceMatcher(None, part.strip(), it["title"].lower()).ratio()
            score = max(overlap, ratio)
            if "meeting" in part and it["kind"] == "meeting":
                score += 0.2
            if score > best_score:
                best, best_score = it, score
        if best and best_score >= 0.45 and best not in found:
            found.append(best)
    return found
