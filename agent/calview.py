"""Draws a calendar grid (1-7 days) as HTML. Google = green, Outlook = blue."""
import html
from datetime import datetime, time, timedelta

from .timeutil import tz

COLORS = {"google": ("#2f8f8a", "#e3f1ef"), "outlook": ("#3b6fb6", "#e5ecf7"), "plan": ("#c8663a", "#f8ebe2")}
HOUR_PX = 46


def week_html(events, first_day, days=7, highlight_id=None, start_hour=8, end_hour=20, show_header=True):
    timed = [e for e in events if not e["all_day"]]
    for e in timed:  # widen the grid if something is early or late
        start_hour = min(start_hour, e["start"].astimezone(tz()).hour)
        end_hour = max(end_hour, min(24, e["end"].astimezone(tz()).hour + 1))
    height = (end_hour - start_hour) * HOUR_PX
    today = datetime.now(tz()).date()

    cols = []
    for i in range(days):
        day = first_day + timedelta(days=i)
        day_start = datetime.combine(day, time(start_hour), tz())
        blocks = []
        for e in events:
            s, en = e["start"].astimezone(tz()), e["end"].astimezone(tz())
            if e["all_day"]:
                if s.date() <= day < en.date() or s.date() == day:
                    blocks.append(_allday(e))
                continue
            if s.date() != day:
                continue
            top = max(0, (s - day_start).total_seconds() / 3600 * HOUR_PX)
            h = max(20, (en - s).total_seconds() / 3600 * HOUR_PX - 2)
            blocks.append(_block(e, top, h, e["id"] == highlight_id))
        is_today = " today" if day == today else ""
        allday = "".join(b for b in blocks if b.startswith('<div class="ad"'))
        timed_blocks = "".join(b for b in blocks if not b.startswith('<div class="ad"'))
        header = f'<div class="dh{is_today}">{day:%a}<b>{day:%d}</b></div>' if show_header else ""
        cols.append(
            f'<div class="col">{header}'
            f'<div class="adrow">{allday}</div>'
            f'<div class="body" style="height:{height}px">{timed_blocks}</div></div>'
        )
    hours = "".join(
        f'<div class="hr" style="top:{(h - start_hour) * HOUR_PX}px">{datetime(2000, 1, 1, h):%I %p}</div>'.replace(">0", ">")
        for h in range(start_hour, end_hour)
    )
    return f"""
<style>
.kcal{{display:flex;font-family:'Segoe UI',Arial,sans-serif;font-size:12px;border:1px solid #e5dfd4;border-radius:14px;overflow:hidden;background:#fbfaf7;color:#24323a}}
.kcal .times{{width:46px;flex:none;position:relative;margin-top:{62 if show_header else 24}px}}
.kcal .hr{{position:absolute;right:6px;transform:translateY(-6px);color:#6b7780;font-size:10px}}
.kcal .col{{flex:1;min-width:0;border-left:1px solid #ece6db}}
.kcal .dh{{height:38px;text-align:center;padding-top:3px;color:#6b7780;border-bottom:1px solid #ece6db}}
.kcal .dh b{{display:block;font-size:16px;color:#1f5d6e}}
.kcal .dh.today b{{color:#c8663a}}
.kcal .adrow{{height:24px;border-bottom:1px solid #ece6db;overflow:hidden}}
.kcal .ad{{margin:2px;padding:1px 4px;border-radius:4px;font-size:10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.kcal .body{{position:relative;background:repeating-linear-gradient(#fbfaf7 0 {HOUR_PX - 1}px,#efe9df {HOUR_PX - 1}px {HOUR_PX}px)}}
.kcal .ev{{position:absolute;left:2px;right:2px;border-radius:6px;padding:2px 5px;overflow:hidden;line-height:1.25;
          text-decoration:none;border-left:4px solid;box-sizing:border-box}}
.kcal .ev:hover{{filter:brightness(1.08)}}
.kcal .ev.hl{{outline:3px solid #c8663a;box-shadow:0 0 12px #e7a37f}}
.kcal .ev .t{{font-weight:700}}
</style>
<div class="kcal"><div class="times">{hours}</div>{"".join(cols)}</div>
<div style="font-size:12px;color:#6b7780;margin-top:6px">
<span style="color:{COLORS['google'][0]}">■</span> Google Calendar &nbsp;
<span style="color:{COLORS['outlook'][0]}">■</span> Outlook / Teams &nbsp;
<span style="color:{COLORS['plan'][0]}">■</span> My timetable (KPS Agent) &nbsp;
<span style="color:#c8663a">▢</span> just booked — click an event to open it</div>"""


def _style(cal):
    border, bg = COLORS.get(cal, ("#888", "#eee"))
    return f"background:{bg};border-color:{border};color:#111"


def _block(e, top, h, highlight):
    s = e["start"].astimezone(tz())
    title = html.escape(e["title"])
    link = html.escape(e.get("link") or e.get("meeting_link") or "#")
    teams = " 🎥" if e.get("meeting_link") else ""
    return (f'<a class="ev{" hl" if highlight else ""}" href="{link}" target="_blank" '
            f'style="top:{top}px;height:{h}px;{_style(e["calendar"])}" title="{title}">'
            f'<div class="t">{title}{teams}</div><div>{s:%I:%M %p}'.replace(">0", ">") + "</div></a>")


def _allday(e):
    return f'<div class="ad" style="{_style(e["calendar"])}" title="{html.escape(e["title"])}">{html.escape(e["title"])}</div>'
