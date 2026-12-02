"""Basic mode: understands common sentences without any AI or key.

Examples it handles:
  "Book meeting with my guide tomorrow 3 to 4 pm about chapter 2"
  "Teams meeting on 15 March at 11 am"          "Block Friday 10 to 12 for writing"
  "Lab meeting every Monday at 3:30 pm"         "What's on my calendar today / this week / on Friday"
  "When am I free tomorrow"                     "Log: finished the simulation runs"
  "Write my weekly update"
Anything else gets a short help message (add a Gemini key for full understanding).
"""
import re
from datetime import date, datetime, time, timedelta

import streamlit as st

from . import tools
from .timeutil import fmt, fmt_time, now, tz

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
MONTH_RE = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
TIME_RE = r"(\d{1,2})(?:[:.](\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?"
HELP = ("I'm in Basic mode, so I understand simple sentences like: “Book meeting with my guide tomorrow 3 to 4 pm”, "
        "“What's on today”, “When am I free on Friday”, “Log: finished chapter 2 draft”, “Write my weekly update”. "
        "For full understanding, add your free Gemini key in the ☰ menu.")


# ------------------------------------------------------------------ parsing helpers
def _year_fix(d, today):
    return d if d >= today else d.replace(year=d.year + 1)


def parse_date(text, today=None):
    """Return (date, matched_text) or (None, '')."""
    today = today or now().date()
    t = text.lower()
    for phrase, add in (("day after tomorrow", 2), ("tomorrow", 1), ("today", 0), ("tonight", 0)):
        if phrase in t:
            return today + timedelta(days=add), phrase
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + MONTH_RE + r"(?:,?\s+(\d{4}))?", t)
    if m:
        y = int(m.group(3)) if m.group(3) else today.year
        try:
            d = date(y, MONTHS.index(m.group(2)) + 1, int(m.group(1)))
            return (d if m.group(3) else _year_fix(d, today)), m.group(0)
        except ValueError:
            pass
    m = re.search(r"\b" + MONTH_RE + r"\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?", t)
    if m:
        y = int(m.group(3)) if m.group(3) else today.year
        try:
            d = date(y, MONTHS.index(m.group(1)) + 1, int(m.group(2)))
            return (d if m.group(3) else _year_fix(d, today)), m.group(0)
        except ValueError:
            pass
    m = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", t)  # day/month[/year]
    if m:
        y = int(m.group(3)) if m.group(3) else today.year
        y += 2000 if y < 100 else 0
        try:
            d = date(y, int(m.group(2)), int(m.group(1)))
            return (d if m.group(3) else _year_fix(d, today)), m.group(0)
        except ValueError:
            pass
    m = re.search(r"\b(next\s+|this\s+|every\s+|on\s+)?(mon|tue|wed|thu|fri|sat|sun)[a-z]*\b", t)
    if m:
        ahead = (WEEKDAYS.index(m.group(2)) - today.weekday()) % 7
        if m.group(1) and m.group(1).strip() == "next" and ahead == 0:
            ahead = 7
        return today + timedelta(days=ahead), m.group(0)
    return None, ""


def _hour(h, m, ampm, default_pm=None):
    h, m = int(h), int(m or 0)
    if ampm:
        pm = ampm.startswith("p")
    elif default_pm is not None:
        pm = default_pm
    else:
        pm = 1 <= h <= 7 or h == 12  # "at 3" means 3 pm; "at 9" means 9 am
    if h <= 12:
        h = (h % 12) + (12 if pm else 0)
    return time(min(h, 23), min(m, 59))


def parse_times(text):
    """Return (start_time, end_time_or_None, matched_text)."""
    t = text.lower()
    m = re.search(r"\b" + TIME_RE + r"\s*(?:-|–|to|till|until)\s*" + TIME_RE, t)
    if m:
        end_pm = m.group(6).startswith("p") if m.group(6) else None
        end = _hour(m.group(4), m.group(5), m.group(6))
        start_pm = None
        if not m.group(3) and end_pm is not None:  # "3 to 4 pm" -> 3 pm; "11 to 1 pm" -> 11 am
            start_pm = end_pm and int(m.group(1)) <= int(m.group(4)) % 12 + (12 if int(m.group(4)) == 12 else 0)
        start = _hour(m.group(1), m.group(2), m.group(3), start_pm)
        return start, end, m.group(0)
    m = re.search(r"\b(?:at\s+)?" + TIME_RE.replace(r"(a\.?m\.?|p\.?m\.?)?", r"(a\.?m\.?|p\.?m\.?)"), t) \
        or re.search(r"\bat\s+" + TIME_RE, t)
    if m:
        return _hour(m.group(1), m.group(2), m.group(3)), None, m.group(0)
    for word, hh in (("noon", 12), ("morning", 10), ("afternoon", 15), ("evening", 18)):
        if word in t:
            return time(hh), None, word
    return None, None, ""


def parse_duration(text):
    m = re.search(r"for\s+(\d+(?:\.\d+)?)\s*(hour|hr|h|minute|min)", text.lower())
    if not m:
        return None
    n = float(m.group(1))
    return timedelta(hours=n) if m.group(2).startswith("h") else timedelta(minutes=n)


def parse_title(text, matched):
    t = text
    for piece in matched:
        if piece:
            t = re.sub(re.escape(piece), " ", t, flags=re.I)
    t = re.sub(r"\b(please|can you|could you|kindly|book|schedule|set up|arrange|create|fix|add|put|make|"
               r"a|an|the|my|me|on|at|for\s+\d+\s*\w+|every|teams|google meet|online|meeting|calendar|in)\b",
               " ", t, flags=re.I)
    about = re.search(r"\babout\s+(.+)", t, flags=re.I)
    who = re.search(r"\bwith\s+([a-z .]+?)(?=\s+about\b|$)", t, flags=re.I)
    words = " ".join(t.split()).strip(" ,.-")
    if about:
        subject = " ".join(about.group(1).split()).strip(" ,.-")
        return (f"Meeting with {who.group(1).strip().title()} - {subject}" if who else subject.capitalize()) or "Meeting"
    if who:
        return f"Meeting with {who.group(1).strip().title()}"
    block = re.search(r"\bblock\b.*?\bfor\s+(.+)", text, flags=re.I)
    if block:
        return block.group(1).strip(" .").capitalize()
    kind = "Teams meeting" if re.search(r"\bteams\b", text, re.I) else "Meeting"
    if 2 < len(words) < 60:
        return words.capitalize() + (" meeting" if re.search(r"\bmeeting\b", text, re.I) else "")
    return kind


# ------------------------------------------------------------------ the brain
class RuleBrain:
    name = "Basic mode (no AI key)"
    can_transcribe = False

    def transcribe(self, audio_bytes, mime="audio/wav"):
        raise RuntimeError("Basic mode uses your browser's speech recognition: tap the 🎙️ pill at the bottom.")

    def chat(self, history, user_text):
        text = user_text.strip()
        low = text.lower()
        actions = []

        def run(tool, **args):
            result = tools.run_tool(tool, args)
            actions.append({"tool": tool, "args": args, "result": result})
            return result

        # yes/no to a pending booking (clash)
        pending = st.session_state.get("basic_pending")
        if pending and re.match(r"^\s*(yes|yeah|yep|ok|okay|sure|go ahead|book it)\b", low):
            st.session_state.pop("basic_pending")
            r = run("create_event", **pending, confirmed=True)
            return self._booked(r), actions
        if pending and re.match(r"^\s*(no|nope|cancel|don't|dont)\b", low):
            st.session_state.pop("basic_pending")
            return "Okay, I didn't book it.", actions
        st.session_state.pop("basic_pending", None)

        m = re.match(r"^\s*(?:please\s+)?(?:log|note|record|add to (?:my )?log)\b[:,\s-]*(.+)", text, flags=re.I)
        if m:
            r = run("log_phd_progress", entry=m.group(1).strip())
            return ("Saved to your PhD log." if r.get("saved") else f"Couldn't save: {r.get('error')}"), actions

        routine_repeat = (re.search(r"\b(every ?day|daily|weekdays?|weekends?)\b", low)
                          and re.search(tools.ROUTINE_RE, low)
                          and not re.search(r"\b(meeting|call|appointment|teams|with)\b", low))
        if re.search(r"\b(time ?table|routine|plan tab|my plan)\b", low) or routine_repeat:
            return self._timetable(text, low, run), actions

        if re.search(r"\b(score|performance|how am i doing|how did i do|focus)\b", low):
            r = run("get_scores")
            if "error" in r:
                return f"I couldn't work out your score: {r['error']}", actions
            n = r.get("not_checked_in") or 0
            extra = f" {n} item{'s are' if n != 1 else ' is'} not checked in yet." if n else ""
            return r["summary"] + extra, actions

        m = re.search(r"\b(finished|completed|did|done with|attended|skipped|missed)\b\s*(.+)", low)
        if m and not re.search(r"\b(book|schedule|what|when)\b", low):
            status = "skipped" if m.group(1) in ("skipped", "missed") else "done"
            r = run("check_in", items=m.group(2), status=status)
            if "error" in r:
                today = "; ".join(r.get("today_items", [])[:6]) or "nothing planned"
                return f"I couldn't match that to today's plan. Today you have: {today}.", actions
            return f"Marked {status}: " + "; ".join(r["marked"]) + ".", actions

        if re.search(r"\b(weekly update|progress update|update for my (guide|advisor)|what did i do|summary)\b", low):
            r = run("get_phd_progress", days=7)
            entries = r.get("entries", [])
            if not entries:
                return "There are no PhD log notes from the last 7 days yet. Say “Log: …” to add one.", actions
            lines = "\n".join(f"- {e['date']}: {e['entry']}" for e in entries)
            return f"Weekly progress (last 7 days):\n{lines}", actions

        d, dtext = parse_date(text)
        start_t, end_t, ttext = parse_times(text)
        is_week = bool(re.search(r"\b(this|next) week\b|\bweek\b", low))

        if re.search(r"\b(cancel|delete|remove|move|reschedule|postpone|shift)\b", low):
            return ("In Basic mode I can't move or cancel meetings. Open the 📅 Calendar tab and tap the meeting to "
                    "change it in Google Calendar, or add a Gemini key in ☰ for full voice control."), actions

        if re.search(r"\b(free|available|availability|free time|slot)\b", low) and not re.search(r"\bbook\b", low):
            day = d or now().date()
            r = run("find_free_slots", date=day.isoformat(), duration_minutes=60)
            slots = next(iter(r.get("free_slots", {}).values()), [])
            return f"On {day:%A %d %B} you're free: " + "; ".join(slots[:5]) + ".", actions

        booking_words = re.search(r"\b(book|schedule|set up|arrange|create|fix|add|put|block|plan|meeting|call|"
                                  r"appointment|reminder|remind)\b", low)
        asking = re.search(r"\b(what|what's|whats|show|list|any|do i have|how many)\b", low)

        if booking_words and not asking:
            if not start_t:
                day = d or now().date()
                r = run("find_free_slots", date=day.isoformat(), duration_minutes=60)
                slots = next(iter(r.get("free_slots", {}).values()), [])
                return (f"What time? On {day:%A %d %B} you're free: " + "; ".join(slots[:4])
                        + ". Say for example “… at 3 pm”."), actions
            day = d or now().date()
            s = datetime.combine(day, start_t, tz())
            if not d and s < now():
                s += timedelta(days=1)  # "at 9 am" said in the evening means tomorrow
            e = datetime.combine(s.date(), end_t, tz()) if end_t else s + (parse_duration(text) or timedelta(hours=1))
            if e <= s:
                e = s + timedelta(hours=1)
            repeat = "none"
            if re.search(r"\bevery\s+day\b|\bdaily\b", low):
                repeat = "daily"
            elif re.search(r"\bevery\s+weekday|\bweekdays\b", low):
                repeat = "weekdays"
            elif re.search(r"\bevery\s+(mon|tue|wed|thu|fri|sat|sun)|\bweekly\b|\bevery week\b", low):
                repeat = "weekly"
            elif re.search(r"\bevery month\b|\bmonthly\b", low):
                repeat = "monthly"
            online = bool(re.search(r"\b(teams|online|google meet|meet link|video)\b", low))
            calendar = "outlook" if "teams" in low else "google"
            args = {"title": parse_title(text, [dtext, ttext]), "start": s.isoformat(), "end": e.isoformat(),
                    "calendar": calendar, "online_meeting": online, "repeat": repeat}
            r = run("create_event", **args)
            if r.get("status") == "needs_confirmation":
                st.session_state["basic_pending"] = args
                return f"Heads up: {'; '.join(r.get('reasons', []))}. Say “yes” to book it anyway, or “no”.", actions
            return self._booked(r), actions

        if asking or re.search(r"\b(calendar|schedule|agenda|meetings?|events?)\b", low) or d:
            day = d or now().date()
            days = 7 if is_week else 1
            if is_week and not d:
                day = now().date()
            start = datetime.combine(day, time.min, tz())
            r = run("list_events", start=start.isoformat(), end=(start + timedelta(days=days)).isoformat())
            evs = r.get("events", [])
            when = f"in the next 7 days" if days == 7 else f"on {day:%A %d %B}"
            if not evs:
                return f"You have nothing {when}.", actions
            items = "; ".join(f"{e['title']} ({e['when'].split(', ')[-1] if days == 1 else e['when']})" for e in evs[:8])
            return f"You have {len(evs)} {'thing' if len(evs) == 1 else 'things'} {when}: {items}.", actions

        return HELP, actions

    @staticmethod
    def _timetable(text, low, run):
        if re.search(r"\b(show|what|read|tell|list)\b", low) and not re.search(r"\b(add|put|change|update|set|move|remove|delete)\b", low):
            r = run("timetable_show")
            return "Your timetable: " + "; ".join(r.get("timetable", [])) + "."
        removing = re.search(r"\b(remove|delete|drop|cancel)\b", low)
        start_t, end_t, ttext = parse_times(text)
        days_words = re.findall(r"every ?day|daily|weekdays?|weekends?|monday to friday|"
                                r"(?:mon|tues|wednes|thurs|fri|satur|sun)days?", low)
        activity = low
        for piece in [ttext] + days_words:
            if piece:
                activity = activity.replace(piece, " ")
        activity = re.sub(r"\b(please|can you|could you|agent|add|put|include|change|update|set|move|remove|delete|drop|"
                          r"cancel|to|in|into|from|on|at|for|my|the|a|an|every|time ?table|routine|plan|tab|with|"
                          r"alert|reminder|remind me|and|it|make)\b", " ", activity)
        activity = " ".join(re.sub(r"[^a-z0-9 /&+-]", " ", activity).split()).strip(" -")
        if not activity:
            return ("Tell me the activity and time, e.g. “add gym to my timetable every day 6 to 7 am” or "
                    "“remove lunch from my timetable”.")
        args = {"action": "remove" if removing else ("change" if re.search(r"\b(change|update|move|set)\b", low)
                                                     else "add"),
                "activity": activity}
        if not removing:
            if start_t:
                args["start"] = start_t.strftime("%H:%M")
            if end_t:
                args["end"] = end_t.strftime("%H:%M")
            if days_words:
                args["days"] = " ".join(days_words)
            if re.search(r"\b(alert|remind)", low):
                args["alert"] = True
        r = run("timetable_update", **args)
        if "error" in r:
            return r["error"]
        return f"{r.get('changed', 'Updated')}. Saved in your Plan, and your reminders are updated."

    @staticmethod
    def _booked(r):
        if r.get("status") == "created":
            return f"Booked {r['summary']}. I'll remind you 15 minutes before."
        if r.get("status") == "form_ready":
            return f"Your {r['app']} form is ready: tap “Open {r['app']} and send”, then press Send."
        return f"I couldn't book it: {r.get('error') or r}"
