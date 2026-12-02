"""PhD Voice Assistant - run with:  streamlit run app.py"""
import hashlib
import hmac
import re
from datetime import date, datetime, time, timedelta

import streamlit as st

from agent import brain as brain_mod
from agent import basic, calview, config, handsfree, notify, phd_log, progress, session, timetable, tools, ui, voice
from agent.timeutil import fmt_time, now, tz

st.set_page_config(page_title="KPS Agent", page_icon="🎓", layout="wide", initial_sidebar_state="collapsed")
ui.inject()
ss = st.session_state


PUBLIC_SITE = "https://premsingh28.github.io/kps-agent-site/"


# ------------------------------------------------------------------ sign-in
def public_gate():
    """Public (lab) version: everyone signs in with their own Google account."""
    if not session.public_mode():
        return
    if not session.logged_in():
        st.markdown(
            f'<div class="kps-head"><div class="orb"></div><div class="orb2"></div>{ui.logo_html("2rem")}'
            '<div class="kps-greet">Your PhD voice assistant</div>'
            '<div class="kps-sub">Book meetings by voice, see your calendar, get reminders 15 minutes before, '
            'and keep a PhD progress log — all in your own Google account.</div>'
            '<div class="kps-tags"><span>Meetings</span><span>Calendar</span><span>PhD Progress</span>'
            '<span>Voice Assistant</span></div></div>', unsafe_allow_html=True)
        if st.button("🔐  Sign in with Google", type="primary", use_container_width=True):
            st.login()
        st.info("**First time?** Google shows *“Google hasn't verified this app”* — tap **Advanced → Go to KPS_Agent**, "
                "then **tick all the boxes** so KPS Agent can use your calendar. Your data stays in your own Google "
                "account; nothing is shared with anyone else.")
        st.markdown(f"[Privacy policy]({PUBLIC_SITE}privacy.html) · [Terms]({PUBLIC_SITE}terms.html)")
        st.stop()
    if session.token_expired():  # Google's calendar permission lasts about an hour per sign-in
        st.logout()
    session.start()


def require_login():
    password = None if session.public_mode() else config.get("APP_PASSWORD")
    if ss.get("authed") or not password:
        # No APP_PASSWORD: rely on Streamlit Cloud's private app sharing (viewer must sign in).
        return
    st.markdown(ui.logo_html("3.2rem"), unsafe_allow_html=True)
    st.caption("Your PhD voice assistant")
    with st.form("login"):
        entered = st.text_input("Password", type="password")
        if st.form_submit_button("Log in", use_container_width=True):
            if hmac.compare_digest(entered.encode(), str(password).encode()):
                ss.authed = True
                st.rerun()
            st.error("Wrong password.")
    st.stop()


public_gate()
require_login()
ss.setdefault("messages", [])
ss.setdefault("mic_key", 0)
ss.setdefault("speak", True)
ss.setdefault("handsfree", True)


@st.cache_resource
def get_brain(kind):
    return brain_mod.get_brain()


def brain():
    """Smart mode (Gemini) when a key is available, otherwise Basic mode (no AI needed)."""
    if session.public_mode():  # each person: their own key, or Basic mode
        key = config.get("GEMINI_API_KEY")
        if "_brain" not in ss or ss.get("_brain_key") != key:
            ss["_brain"] = brain_mod.GeminiBrain() if key else basic.RuleBrain()
            ss["_brain_key"] = key
        return ss["_brain"]
    try:
        return get_brain(str(config.get("BRAIN", "gemini")))
    except Exception:
        return basic.RuleBrain()


# ------------------------------------------------------------------ ☰ menu (top right, opens on tap)
with st.container(key="topmenu"), st.popover("☰", help="Menu"):
    st.markdown(ui.logo_html("1.6rem"), unsafe_allow_html=True)
    st.caption("Connections")
    st.write(("✅ " if "google" in tools.connected() else "⚪ ") + "Google Calendar"
             + ("" if "google" in tools.connected() else " (not connected)"))
    if tools.writable("outlook"):
        st.write("✅ Outlook / Teams")
    elif "outlook" in tools.connected():
        st.write("👁️ Outlook (view only) · Teams via form")
    else:
        st.write("📝 Teams / Outlook via form · run setup_outlook_link.py to see Outlook events")
    try:
        st.write("🧠 " + brain().name)
    except Exception as e:
        st.write(f"🧠 ⚠️ {e}")
    st.write("📝 PhD log: " + phd_log.where())
    ss.speak = st.toggle("🔊 Speak replies", value=ss.speak)
    ss.handsfree = st.toggle('🎙️ Hands-free: say "Agent"', value=ss.handsfree,
                             help='Say "Agent, what\'s on my calendar today?" — works while this page is open.')
    if st.button("🗑️ New conversation", use_container_width=True):
        ss.messages = []
        st.rerun()
    if session.public_mode():
        st.divider()
        st.caption(f"Signed in as {st.user.get('email', '')}")
        if ss.get("user_setup_error"):
            st.warning("Couldn't load your settings: " + ss["user_setup_error"])
        with st.expander("✨ Smart mode (your free Gemini key)", expanded=not config.get("GEMINI_API_KEY")):
            st.write("Basic mode understands simple sentences. Add **your own** free Gemini key once for full "
                     "understanding. It's saved only in a hidden app folder in **your** Google Drive.")
            st.link_button("1️⃣ Get my free Gemini key ↗", "https://aistudio.google.com/apikey", use_container_width=True)
            new_key = st.text_input("2️⃣ Paste it here", type="password", key="new_gemini_key")
            k1, k2 = st.columns(2)
            if k1.button("Save key", use_container_width=True) and new_key.strip():
                session.save({"GEMINI_API_KEY": new_key.strip()})
                st.rerun()
            if config.get("GEMINI_API_KEY") and k2.button("Remove key", use_container_width=True):
                session.save({"GEMINI_API_KEY": ""})
                st.rerun()
        with st.expander("💼 Outlook calendar (optional)"):
            st.write("Outlook on the web → Settings → Calendar → Shared calendars → Publish a calendar → "
                     "copy the **ICS** link and paste it here.")
            ics = st.text_input("Outlook ICS link", type="password", key="new_ics")
            if st.button("Save Outlook link", use_container_width=True) and ".ics" in ics:
                session.save({"OUTLOOK_ICS_URL": ics.strip()})
                st.rerun()
        if st.button("🚪 Sign out", use_container_width=True):
            st.logout()
    elif config.get("APP_PASSWORD") and st.button("🚪 Log out", use_container_width=True):
        ss.clear()
        st.rerun()


def ask(text):
    """Send text to the brain, store the reply, prepare spoken audio."""
    ss.messages.append({"role": "user", "content": text})
    history = [{"role": m["role"], "content": m["content"]} for m in ss.messages[:-1]][-20:]
    try:
        with st.spinner("Working on it…"):
            reply, actions = brain().chat(history, text)
    except Exception as e:
        msg = str(e)
        if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
            reply = "The free AI limit is used up for now. Please wait a minute and try again."
        else:
            reply = f"Something went wrong: {msg[:300]}"
        actions = []
    ss.messages.append({"role": "assistant", "content": reply, "actions": actions})
    if any(isinstance(a["result"], dict) and a["result"].get("status") in ("created", "updated", "cancelled")
           for a in actions):
        raw_events.clear()  # calendar changed: fetch fresh events
    if any(a["tool"] == "check_in" for a in actions):
        check_marks.clear()  # scores change after a voice check-in
    if any(a["tool"] == "timetable_update" for a in actions):
        for k in [k for k in ss.keys() if str(k).startswith("tt_")]:
            del ss[k]  # Plan tab reloads the new timetable
        tt_rows.clear()
        raw_events.clear()
    if ss.speak:
        ss.pending_audio = voice.speak(reply)


@st.cache_data(ttl=120, show_spinner=False)
def _events_cached(day_iso, days, user, connected):
    # `user` is part of the cache key, so one person never sees another person's events.
    start = datetime.combine(datetime.fromisoformat(day_iso).date(), time.min, tz())
    return tools._collect(start, start + timedelta(days=days))


@st.cache_data(ttl=120, show_spinner=False)
def _tt_cached(user):  # the person's timetable (kept in KPS Agent, not Google Calendar)
    try:
        return timetable.load()
    except Exception:
        return []


def tt_rows():
    return _tt_cached(session.user_key())


tt_rows.clear = _tt_cached.clear


@st.cache_data(ttl=600, show_spinner=False)
def old_timetable_count(user):  # timetable series left in Google Calendar by the earlier version
    try:
        return timetable.calendar_count()
    except Exception:
        return 0


def raw_events(day_iso, days, _connected=None):
    """Calendar meetings + the in-app timetable (orange) for these days."""
    events, errors = (_events_cached(day_iso, days, session.user_key(), tuple(tools.connected()))
                      if tools.connected() else ([], {}))
    events = [e for e in events if not e.get("timetable")]  # old timetable copies in Google are ignored
    events = events + timetable.events_for(tt_rows(), datetime.fromisoformat(day_iso).date(), days)
    return sorted(events, key=lambda e: e["start"]), errors


raw_events.clear = _events_cached.clear


def booking_card(r):
    """Big confirmation with buttons + the day's calendar with the new event highlighted."""
    cal = "Outlook" if r.get("calendar") == "outlook" else "Google Calendar"
    st.success(f"📅 {'Booked' if r['status'] == 'created' else 'Moved'}: {r.get('summary') or r.get('new_time', '')}")
    b1, b2 = st.columns(2)
    if r.get("link"):
        b1.link_button(f"Open in {cal}", r["link"], use_container_width=True)
    if r.get("meeting_link"):
        b2.link_button("🎥 Join meeting link", r["meeting_link"], use_container_width=True)
    if r.get("start"):
        day = datetime.fromisoformat(r["start"]).date()
        events, _ = raw_events(day.isoformat(), 1, tuple(tools.connected()))
        st.html(calview.week_html(events, day, days=1, highlight_id=r.get("id")))


def form_card(r):
    """Teams/Outlook form is filled in; the user presses Send there."""
    st.info(f"📝 Ready to send: {r['summary']}\n\n"
            f"Click below — {r['app']} opens with everything filled in. Check it and press **Send**.")
    st.link_button(f"Open {r['app']} and send ↗", r["url"], type="primary", use_container_width=True)
    if r.get("start") and tools.connected():
        day = datetime.fromisoformat(r["start"]).date()
        events, _ = raw_events(day.isoformat(), 1, tuple(tools.connected()))
        st.caption("Your calendar that day (to double-check the time is free):")
        st.html(calview.week_html(events, day, days=1))


@st.cache_data(ttl=120, show_spinner=False)
def _log_cached(days, user):  # `user` keeps each person's log separate in the cache
    try:
        return phd_log.get_entries(days)
    except Exception:
        return None


def log_entries(days):
    return _log_cached(days, session.user_key())


@st.cache_data(ttl=60, show_spinner=False)
def _marks_cached(user):  # check-ins, per person
    try:
        return progress.load(14)
    except Exception:
        return {}


def check_marks():
    return _marks_cached(session.user_key())


check_marks.clear = _marks_cached.clear


def greeting_for(t):
    return ("Good night 🌙" if t.hour < 5 else "Good morning ✨" if t.hour < 12
            else "Good afternoon ✨" if t.hour < 17 else "Good evening ✨")


@st.fragment(run_every="60s")  # keeps the clock current
def show_header():
    t = now()
    ui.header(greeting_for(t), t.strftime("%A, %d %B %Y"), fmt_time(t),
              ["Meetings", "Calendar", "PhD Progress", "Voice Assistant"])


show_header()
handsfree.render(ss.handsfree)
# Timetable reminders come from the hidden "KPS Timetable" Google calendar (on time, even when closed), so the
# in-app banner stays quiet to avoid double alerts. With TIMETABLE_IN_GOOGLE = false the app reminds instead.
_in_google = str(config.get("TIMETABLE_IN_GOOGLE", "true")).lower() in ("1", "true", "yes")
notify.render([] if _in_google else timetable.alerts(tt_rows(), int(config.get("REMINDER_MINUTES", 15))),
              speak=ss.speak)

QUICK = {
    "📅 Today": "What's on my calendar today?",
    "🕒 Free tomorrow": "When am I free tomorrow?",
    "📆 This week": "What's on my calendar this week?",
    "✍️ Weekly PhD update": "Write my PhD progress update for my advisor from the last 7 days of my log.",
}
WEEKLY_PROMPT = QUICK["✍️ Weekly PhD update"]
ss.setdefault("chip_key", 0)

tab_home, tab_chat, tab_today, tab_plan, tab_log = st.tabs(
    ["🏠 Home", "🎤 Ask", "📅 Calendar", "🗓️ Plan", "📝 Log"])

# ------------------------------------------------------------------ home dashboard
with tab_home:
    t = now()
    conn = tuple(tools.connected())
    try:
        week_ev, _ = raw_events(t.date().isoformat(), 8)
    except Exception:
        week_ev = []
    today_ev = [e for e in week_ev if e["start"].astimezone(tz()).date() == t.date()
                or (e["all_day"] and e["start"].date() <= t.date() < e["end"].date())]
    upcoming = [e for e in week_ev if not e["all_day"] and e["end"] > t and not e.get("timetable")]  # meetings only

    c1, c2, c3 = st.columns(3, gap="medium")
    with c1, st.container(key="card_cal"):
        timed = [e for e in today_ev if not e["all_day"] and not e.get("timetable")]
        colour = {"outlook": ui.OUTLOOK, "plan": ui.ORANGE}
        rows = [("all day" if e["all_day"] else fmt_time(e["start"]), e["title"],
                 ("" if e["all_day"] else f"until {fmt_time(e['end'])}") + (" · 🎥 online" if e["meeting_link"] else "")
                 + (" · my plan" if e.get("timetable") else ""),
                 colour.get(e["calendar"], ui.GOOGLE), e.get("link")) for e in today_ev]
        st.markdown(ui.card_head("📅", "Today", "meetings + plan", f"{len(timed)} meeting{'s' if len(timed) != 1 else ''}")
                    + ui.timeline(rows), unsafe_allow_html=True)

    with c2, st.container(key="card_assist"):
        st.markdown(ui.card_head("✨", "Assistant", "", 'Say “Agent”' if ss.handsfree else ""),
                    unsafe_allow_html=True)
        last = next((m["content"] for m in reversed(ss.messages) if m["role"] == "assistant"), None)
        if last:
            st.markdown(f'<div class="kps-reply"><small>Last answer</small>{ui.esc(last[:400])}</div>',
                        unsafe_allow_html=True)
        else:
            st.markdown('<div class="kps-empty">Say <b>“Agent, what’s on my calendar today?”</b> '
                        'or tap a quick action. Full chat is in the 🎤 Ask tab.</div>', unsafe_allow_html=True)
        chip = st.pills("Ask", list(QUICK), key=f"homechips_{ss.chip_key}", label_visibility="collapsed")
        if chip:
            ss.chip_key += 1
            ask(QUICK[chip])
            st.rerun()

    with c3, st.container(key="card_brief"):
        entries = log_entries(7) or []
        st.markdown(ui.card_head("📝", "Research Brief", "", f"{len(entries)} this week")
                    + ui.log_rows(list(reversed(entries))[:4]), unsafe_allow_html=True)
        if st.button("✍️ Write weekly update for my guide", key="home_weekly", use_container_width=True):
            ask(WEEKLY_PROMPT)
            ss.weekly_update = ss.messages[-1]["content"]
            st.rerun()

    c4, c5 = st.columns([1.6, 1], gap="medium")
    with c4, st.container(key="card_auto"):
        guide = next((e for e in upcoming if re.search(r"guide|advisor|supervisor", e["title"], re.I)), None)
        smart = not isinstance(brain(), basic.RuleBrain)
        rows = [
            ("🔔", "Meeting reminders", "Alert 15 minutes before every meeting KPS Agent books", True),
            ("👨‍🏫", guide["title"] if guide else "Guide meeting",
             (f"Next: {guide['start'].astimezone(tz()):%a %d %b} · {fmt_time(guide['start'])}" if guide
              else "Say “Agent, meeting with my guide every Monday at 3:30 pm”"), bool(guide)),
            ("🧠", "Smart mode (Gemini)" if smart else "Basic mode",
             "Understands any sentence" if smart else "Simple sentences · add your Gemini key in ☰ for Smart mode",
             True),
            ("🎙️", "Hands-free voice", "Say “Agent …” while the app is open", ss.handsfree),
            ("📅", "Google Calendar", "Read, book, move and cancel meetings", "google" in conn),
            ("💼", "Outlook / Teams", "See Outlook events · Teams meetings via ready form", "outlook" in conn),
            ("🔊", "Spoken replies", "KPS Agent answers out loud", ss.speak),
        ]
        st.markdown(ui.card_head("⚡", "Automations", "running for you") + ui.items(rows), unsafe_allow_html=True)

    # ---- performance: Focus Score + work / meeting / task / log scores
    goal = int(config.get("WEEKLY_LOG_GOAL", 5))
    marks = check_marks()
    try:
        past_ev, _ = raw_events((t.date() - timedelta(days=6)).isoformat(), 7)
    except Exception:
        past_ev = []
    week_items = progress.items_from_events(past_ev)
    sc = progress.scores(week_items, marks, len(entries), goal)

    with c5, st.container(key="card_focus"):
        st.markdown(
            ui.card_head("🎯", "Focus Score", "last 7 days")
            + ui.score_ring(sc["overall"], "Your performance",
                            "Great week! 🎉" if sc["overall"] >= 80 else
                            "On track — keep going 💪" if sc["overall"] >= 50 else "Check in daily to raise it")
            + ui.score_bars([
                ("🧑‍🔬 Work (timetable)", sc["work"], f"{sc['work_n'][0]}/{sc['work_n'][1]} blocks"),
                ("👥 Meetings", sc["meeting"], f"{sc['meeting_n'][0]}/{sc['meeting_n'][1]} attended"),
                ("✅ All tasks", sc["task"], f"{sc['task_n'][0]}/{sc['task_n'][1]} done"),
                ("📝 PhD log", sc["log"], f"{sc['log_n'][0]}/{sc['log_n'][1]} notes"),
            ])
            + '<div style="margin-top:12px;font-weight:700;color:#1f5d6e">Daily score</div>' + ui.trend(sc["trend"]),
            unsafe_allow_html=True)
        with st.expander("📤 Weekly summary for my guide"):
            st.code(progress.summary(sc), language=None, wrap_lines=True)

    # ---- today's check-in + coming up
    c6, c7 = st.columns([1.6, 1], gap="medium")
    with c6, st.container(key="card_checkin"):
        today_items = progress.items_from_events(today_ev)
        due = [i for i in today_items if i["start"] <= t]
        later = [i for i in today_items if i["start"] > t]
        n_unmarked = sum(1 for i in due if i["key"] not in marks)
        st.markdown(ui.card_head("✅", "Today's check-in", "tap what you finished",
                                 f"{n_unmarked} to check" if n_unmarked else ("all done" if due else "")),
                    unsafe_allow_html=True)
        if not today_items:
            st.markdown('<div class="kps-empty">Nothing planned today. Add your routine in 🗓️ Plan.</div>',
                        unsafe_allow_html=True)
        elif not due:
            st.markdown('<div class="kps-empty">Nothing has started yet today — check in later.</div>',
                        unsafe_allow_html=True)
        else:
            labels = {i["key"]: ("👥 " if i["kind"] == "meeting" else "🧑‍🔬 ") + i["label"] for i in due}
            picked = st.pills("Done today", list(labels), selection_mode="multi", format_func=lambda k: labels[k],
                              default=[k for k in labels if marks.get(k) == "done"],
                              key=f"checkin_{t.date()}_{ss.get('checkin_ver', 0)}", label_visibility="collapsed")
            st.caption("Selected = done ✓ · not selected = skipped ✗ · or say “Agent, I finished research work”")
            if st.button("💾 Save today's check-in", use_container_width=True, type="primary"):
                try:
                    progress.mark({k: ("done" if k in picked else "skipped") for k in labels}, due)
                    check_marks.clear()
                    ss.checkin_ver = ss.get("checkin_ver", 0) + 1
                    st.rerun()
                except Exception as e:
                    st.error(f"Couldn't save: {str(e)[:200]}")
        if later:
            st.caption("Later today: " + " · ".join(i["label"] for i in later[:4]))

    with c7, st.container(key="card_next"):
        nxt = upcoming[:4]
        coming = "".join(
            f'<div class="kps-item"><div class="kps-ico">{"🟦" if e["calendar"] == "outlook" else "🟩"}</div>'
            f'<div><b>{ui.esc(e["title"])}</b><small>{e["start"].astimezone(tz()):%a %d %b} · '
            f'{fmt_time(e["start"])}</small></div></div>' for e in nxt) or '<div class="kps-empty">No meetings in the next 7 days.</div>'
        st.markdown(ui.card_head("📌", "Coming up", "meetings") + coming, unsafe_allow_html=True)

# ------------------------------------------------------------------ assistant

with tab_chat:
    ss.setdefault("chip_key", 0)
    chat_box = st.container()
    chip = st.pills("Quick actions", list(QUICK), key=f"chips_{ss.chip_key}", label_visibility="collapsed")
    if getattr(brain(), "can_transcribe", True):
        audio = st.audio_input("Tap 🎤, speak, then tap ■ stop", key=f"mic_{ss.mic_key}")
    else:  # Basic mode: speech is recognised by the browser (the 🎙️ pill at the bottom)
        audio = None
        st.caption("🎙️ To speak: say **“Agent, …”** or tap the pill at the bottom left, then talk.")
    typed = st.chat_input("Type a request… e.g. Teams meeting with my advisor tomorrow 3–4 pm")

    if chip:
        ss.chip_key += 1  # reset the chips
        ask(QUICK[chip])
        st.rerun()
    elif audio is not None:
        data = audio.getvalue()
        digest = hashlib.sha1(data).hexdigest()
        if ss.get("last_audio") != digest:
            ss.last_audio = digest
            try:
                with st.spinner("Listening…"):
                    heard = brain().transcribe(data, audio.type or "audio/wav")
            except Exception as e:
                heard = ""
                ss.notice = f"Could not understand the audio: {str(e)[:200]}"
            if heard:
                ask(heard)
            else:
                ss.setdefault("notice", "I didn't hear anything. Please try again.")
            ss.mic_key += 1  # clear the recorder
            st.rerun()
    elif typed:
        ask(typed)
        st.rerun()

    with chat_box:
        if ss.get("notice"):
            st.warning(ss.pop("notice"))
        if not ss.messages:
            with st.chat_message("assistant", avatar="🤖"):
                st.markdown(
                    "Hi! Tap the **mic** and tell me what to do, or pick a quick action below.\n\n"
                    "<span style='color:#8b93a5;font-size:.9rem'>e.g. “Teams meeting with my advisor tomorrow 3 to 4 pm” · "
                    "“Block Friday morning for writing” · “Log: finished the simulations for chapter 3”</span>",
                    unsafe_allow_html=True,
                )
        for m in ss.messages:
            with st.chat_message(m["role"], avatar="🧑‍🎓" if m["role"] == "user" else "🤖"):
                if m["role"] == "user":
                    st.markdown('<span class="kps-u"></span>', unsafe_allow_html=True)
                st.markdown(m["content"])
                for a in m.get("actions", []):
                    r = a["result"] if isinstance(a["result"], dict) else {}
                    if r.get("status") in ("created", "updated"):
                        booking_card(r)
                    elif r.get("status") == "form_ready":
                        form_card(r)
                    status = "⚠️" if "error" in r else ("❓" if r.get("status") == "needs_confirmation" else "✓")
                    with st.expander(f"{status} {a['tool']} (details)", expanded=False):
                        st.json({"input": a["args"], "result": a["result"]})
        if ss.get("pending_audio"):
            st.audio(ss.pop("pending_audio"), format="audio/mp3", autoplay=True)


# ------------------------------------------------------------------ schedule
with tab_today:
    if not tools.connected():
        st.info("No calendar connected yet. Run `python setup_google.py` and/or `python setup_microsoft.py`.")
    else:
        today = now().date()
        ss.setdefault("cal_mode", "Month")
        ss.setdefault("cal_anchor", today.isoformat())
        ss.setdefault("nav_key", 0)
        anchor = date.fromisoformat(ss.cal_anchor)
        conn = tuple(tools.connected())

        def go(mode=None, day=None):
            if mode:
                ss.cal_mode = mode
            if day:
                ss.cal_anchor = day if isinstance(day, str) else day.isoformat()
            ss.nav_key += 1  # gives every button row a fresh (unselected) state
            st.rerun()

        def add_months(d, n):
            m = d.month - 1 + n
            return date(d.year + m // 12, m % 12 + 1, 1)

        def button_row(key, options, labels=None):
            """One horizontal row of buttons that stays in one line on phones."""
            with st.container(key=key):
                return st.segmented_control(key, options, key=f"{key}_{ss.nav_key}", label_visibility="collapsed",
                                            format_func=(lambda o: labels[o]) if labels else (lambda o: o))

        def day_row(key, days, labels, dim=(), mark=None):
            css = ""
            for i, d in enumerate(days):
                if d in dim:
                    css += f".st-key-{key} button:nth-of-type({i + 1}){{opacity:.35}}"
                if d == mark:
                    css += (f".st-key-{key} button:nth-of-type({i + 1}){{border-color:#c8663a !important}}"
                            f".st-key-{key} button:nth-of-type({i + 1}) p{{color:#c8663a !important;font-weight:800 !important}}")
            if css:
                st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
            return button_row(key, [d.isoformat() for d in days], {d.isoformat(): labels[d] for d in days})

        # ---- top controls: view, move, jump to any date
        st.markdown(f"<style>.st-key-navrow_mode button:nth-of-type({['Month', 'Week', 'Day'].index(ss.cal_mode) + 1})"
                    "{background:linear-gradient(90deg,#1f5d6e,#2f8f8a) !important;border-color:transparent !important}"
                    f".st-key-navrow_mode button:nth-of-type({['Month', 'Week', 'Day'].index(ss.cal_mode) + 1}) p"
                    "{color:#fff !important;font-weight:600}</style>", unsafe_allow_html=True)
        mode = button_row("navrow_mode", ["Month", "Week", "Day"],
                          {"Month": "🗓️ Month", "Week": "📆 Week", "Day": "📅 Day"})
        if mode and mode != ss.cal_mode:
            go(mode=mode)
        pick = button_row("navrow_move", ["prev", "today", "next", "refresh"],
                          {"prev": "◀", "today": "Today", "next": "▶", "refresh": "🔄"})
        if pick:
            step = {"Month": None, "Week": 7, "Day": 1}[ss.cal_mode]
            if pick == "today":
                go(day=today)
            elif pick == "refresh":
                raw_events.clear()
                go()
            elif step is None:
                go(day=add_months(anchor, -1 if pick == "prev" else 1))
            else:
                go(day=anchor + timedelta(days=-step if pick == "prev" else step))
        picked = st.date_input("📅 Go to any date", value=anchor, min_value=date(1950, 1, 1),
                               max_value=date(2100, 12, 31), format="DD/MM/YYYY", key=f"goto_{ss.nav_key}")
        if picked and picked != anchor:
            go(mode="Day", day=picked)

        if ss.cal_mode == "Month":
            first = anchor.replace(day=1)
            last = add_months(first, 1) - timedelta(days=1)
            start = first - timedelta(days=first.weekday())
            end = last + timedelta(days=6 - last.weekday())
            st.markdown(f"### {first:%B %Y}")
            events, errors = raw_events(start.isoformat(), (end - start).days + 1, conn)
            for cal, err in errors.items():
                st.error(f"{cal}: {err}")
            by_day = {}
            for e in events:
                by_day.setdefault(e["start"].astimezone(tz()).date(), []).append(e)
            st.html('<div class="kps-wkhdr">' + "".join(f"<span>{n}</span>" for n in
                    ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]) + "</div>")
            for w in range(((end - start).days + 1) // 7):
                days = [start + timedelta(days=7 * w + i) for i in range(7)]
                labels = {d: f"{d.day}" + (" " + "•" * min(len(by_day[d]), 3) if d in by_day else "") for d in days}
                tapped = day_row(f"crow_m{w}", days, labels, dim=[d for d in days if d.month != first.month],
                                 mark=today)
                if tapped:
                    go(mode="Day", day=tapped)
            st.caption("Tap a date to open it · • = meetings that day")
            month_events = sorted((e for e in events if first <= e["start"].astimezone(tz()).date() <= last),
                                  key=lambda e: e["start"])
            if month_events:
                st.markdown(f"##### In {first:%B}")
                for e in month_events[:40]:
                    s = e["start"].astimezone(tz())
                    colour = ui.OUTLOOK if e["calendar"] == "outlook" else ui.GOOGLE
                    when = "all day" if e["all_day"] else fmt_time(s)
                    link = f" · [open ↗]({e['link']})" if e.get("link") else ""
                    st.markdown(f"<span style='color:{colour}'>●</span> **{s:%a %d}** · {when} · "
                                f"{e['title'].replace('[', '(').replace(']', ')')}{link}", unsafe_allow_html=True)
            else:
                st.caption(f"No meetings in {first:%B}.")

        elif ss.cal_mode == "Week":
            first = anchor - timedelta(days=anchor.weekday())  # Monday
            week = [first + timedelta(days=i) for i in range(7)]
            st.markdown(f"### {first:%d %b} – {week[-1]:%d %b %Y}")
            tapped = day_row("crow_w", week, {d: d.strftime("%a %d") for d in week}, mark=today)
            if tapped:
                go(mode="Day", day=tapped)
            events, errors = raw_events(first.isoformat(), 7, conn)
            for cal, err in errors.items():
                st.error(f"{cal}: {err}")
            st.html(calview.week_html(events, first, days=7, show_header=False))
            st.caption("Tap a day above to open it.")

        else:  # Day
            day = anchor
            label = "Today" if day == today else ("Tomorrow" if day == today + timedelta(days=1) else "")
            st.markdown(f"### {day:%A, %d %B %Y}" + (f" · {label}" if label else ""))
            events, errors = raw_events(day.isoformat(), 1, conn)
            for cal, err in errors.items():
                st.error(f"{cal}: {err}")
            if not [e for e in events if not e["all_day"]]:
                st.caption("Nothing planned this day 🎉 — ask the Assistant to book something.")
            st.html(calview.week_html(events, day, days=1))

            # ---- how this day went: plan, done / skipped, score, PhD notes (history is kept)
            items = progress.items_from_events(events)
            if day <= today and items:
                res = progress.day_result(items, check_marks())
                icon = {"done": "✅", "skipped": "❌", "": "⚪"}
                st.markdown("#### 📊 How this day went" + (f" · **{res['score']}%**" if res["score"] is not None else ""))
                st.markdown("\n".join(
                    f"- {icon[r['status']]} {r['label']} — "
                    + {"done": "done", "skipped": "skipped", "": "not checked in"}[r["status"]]
                    + (" *(meeting)*" if r["kind"] == "meeting" else "") for r in res["rows"]))
                due = {r["key"]: ("👥 " if r["kind"] == "meeting" else "🧑‍🔬 ") + r["label"]
                       for r in res["rows"] if r["start"] <= now()}
                if due:
                    with st.expander("✏️ Check in / correct this day"):
                        picked = st.pills("Done", list(due), selection_mode="multi", format_func=lambda k: due[k],
                                          default=[k for k in due if check_marks().get(k) == "done"],
                                          key=f"daycheck_{day}_{ss.get('checkin_ver', 0)}",
                                          label_visibility="collapsed")
                        st.caption("Selected = done ✓ · not selected = skipped ✗")
                        if st.button("💾 Save this day", key=f"daysave_{day}", use_container_width=True):
                            progress.mark({k: ("done" if k in picked else "skipped") for k in due}, items)
                            check_marks.clear()
                            ss.checkin_ver = ss.get("checkin_ver", 0) + 1
                            st.rerun()
            if day <= today:
                notes = [e for e in (log_entries(max(1, (today - day).days + 1)) or []) if e["date"] == day.isoformat()]
                if notes:
                    st.markdown("#### 📝 PhD notes this day")
                    st.markdown("\n".join(f"- {n['time']} · {n['entry']}" for n in notes))


# ------------------------------------------------------------------ PhD log
with tab_plan:
    st.markdown("### 🗓️ My timetable")
    st.caption("Fill in your daily routine and tap **Save**. It shows in orange in KPS Agent's Calendar and Home, "
               "counts for your scores, and you get a reminder 15 minutes before every block with 🔔 ticked.")
    if "google" not in tools.connected():
        st.info("Connect Google Calendar first (your timetable is stored in your own Google Sheet).")
    else:
        tt_key = f"tt_{session.user_key()}"
        if tt_key not in ss:
            try:
                saved_rows = timetable.load()
            except Exception as e:
                saved_rows = []
                st.warning(f"Couldn't load your saved timetable: {str(e)[:200]}")
            ss[tt_key] = saved_rows or timetable.EXAMPLE
            ss[tt_key + "_example"] = not saved_rows
        if ss.get(tt_key + "_example"):
            st.info("👇 This is an **example** — change the activities and times to your own routine. "
                    "Tap the last empty row to add more; tick a row and press Delete to remove it.")
        import pandas as pd

        edited = st.data_editor(
            pd.DataFrame(ss[tt_key], columns=timetable.HEADER),
            num_rows="dynamic", hide_index=True, use_container_width=True, key=f"{tt_key}_editor",
            column_config={
                "Activity": st.column_config.TextColumn("Activity", required=True, width="medium"),
                "Days": st.column_config.SelectboxColumn("Days", options=timetable.DAY_OPTIONS, required=True,
                                                         default="Weekdays (Mon–Fri)"),
                "Start": st.column_config.TimeColumn("Start", format="h:mm a", step=300, required=True),
                "End": st.column_config.TimeColumn("End", format="h:mm a", step=300, required=True),
                "Alert": st.column_config.CheckboxColumn("🔔 15-min alert", default=False),
            })
        rows = edited.to_dict("records")
        valid = timetable.clean(rows)
        if len(valid) < len([r for r in rows if str(r.get("Activity") or "").strip()]):
            st.caption("⚠️ Some rows are incomplete or end before they start — they will be skipped.")

        week_start = now().date() - timedelta(days=now().date().weekday())
        st.markdown("##### Preview of your week")
        st.html(calview.week_html(timetable.preview_events(valid, week_start), week_start, days=7,
                                  start_hour=6, end_hour=22))
        try:
            others, _ = raw_events(now().date().isoformat(), 7)
            overlaps = timetable.clashes(valid, [e for e in others if not e.get("timetable")])
        except Exception:
            overlaps = []
        if overlaps:
            st.warning("These blocks overlap meetings in your calendar:\n\n- " + "\n- ".join(overlaps[:8]))

        if st.button("💾 Save my timetable", type="primary", use_container_width=True, disabled=not valid):
            with st.spinner("Saving and updating your reminders…"):
                try:
                    saved_rows = timetable.save(valid)
                    ss[tt_key] = saved_rows
                    ss[tt_key + "_example"] = False
                    tt_rows.clear()
                    res = timetable.sync(saved_rows)
                    st.success(f"✅ Saved {len(saved_rows)} blocks. "
                               + (f"🔔 {res['alerts']} will remind you 15 minutes before — on time, even with KPS "
                                  f"Agent closed." if res["alerts"] else "Tick 🔔 on a row to get a reminder for it."))
                except Exception as e:
                    st.error(f"Couldn't save: {str(e)[:300]}")
        if _in_google:
            st.caption("🔔 Reminders come from the **Google Calendar app** through a separate **hidden** calendar "
                       "called “KPS Timetable” — your main calendar stays clean and is never changed.")
        else:
            st.caption("🔔 Reminders come from **KPS Agent itself** while it is open — tap **🔔 Turn on reminders** "
                       "at the bottom right once.")

        # Clean-up: earlier versions put the timetable into Google Calendar.
        old = old_timetable_count(session.user_key())
        if old:
            st.info(f"Your Google Calendar still has {old} old timetable series from before.")
            if st.button("🧹 Remove the old timetable from Google Calendar", use_container_width=True):
                n = timetable.remove()
                raw_events.clear()
                old_timetable_count.clear()
                st.success(f"Removed {n}. Your meetings were not touched.")
                st.rerun()

with tab_log:
    with st.form("log_form", clear_on_submit=True):
        entry = st.text_area("What did you work on?", placeholder="e.g. Ran 5 simulations for chapter 3; results look stable.")
        project = st.text_input("Project / chapter (optional)")
        if st.form_submit_button("Save entry", use_container_width=True) and entry.strip():
            try:
                phd_log.add_entry(entry.strip(), project.strip())
                st.success("Saved.")
            except Exception as e:
                st.error(f"Could not save: {e}")
    period = st.selectbox("Show last", [7, 14, 30, 90], format_func=lambda d: f"{d} days")
    try:
        entries = phd_log.get_entries(period)
    except Exception as e:
        entries = []
        st.error(f"Could not read the log: {e}")
    if entries:
        st.dataframe(list(reversed(entries)), use_container_width=True, hide_index=True)
    else:
        st.caption("No entries yet.")
    if st.button("✍️ Write my weekly update for my advisor", use_container_width=True):
        ask("Write my PhD progress update for my advisor from the last 7 days of my log.")
        ss.weekly_update = ss.messages[-1]["content"]
    if ss.get("weekly_update"):
        st.text_area("Weekly update (copy and send)", ss.weekly_update, height=220)
