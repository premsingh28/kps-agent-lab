"""Look and feel: portfolio colours (cream background, teal + burnt orange), dashboard cards, phone friendly."""
import html

import streamlit as st

TEAL, TEAL2, ORANGE = "#1f5d6e", "#2f8f8a", "#c8663a"
BG, CARD, BORDER, TEXT, MUTED = "#f3f0ea", "#fbfaf7", "#e5dfd4", "#24323a", "#6b7780"
GOOGLE, OUTLOOK = "#2f8f8a", "#3b6fb6"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
html, body, .stApp, .stMarkdown, button, input, textarea, [data-testid="stWidgetLabel"] {{
  font-family:'Plus Jakarta Sans', 'Segoe UI', sans-serif !important;}}
.stApp {{background:{BG};}}
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {{display:none !important;}}
[data-testid="stHeader"] {{background:transparent;}}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"],
[data-testid="stSidebarNav"] {{display:none !important;}}
.block-container {{padding-top:1.2rem; padding-bottom:5rem; max-width:1180px;}}
@media (max-width:640px) {{ .block-container {{padding-left:.8rem; padding-right:.8rem;}} }}
h1, h2, h3, h4, h5 {{color:{TEAL} !important; letter-spacing:-.3px;}}

/* ☰ menu */
.st-key-topmenu {{position:fixed; top:12px; right:14px; z-index:1000; width:auto !important;}}
.st-key-topmenu button {{border-radius:12px !important; background:{CARD} !important; border:1px solid {BORDER} !important;
  font-size:1.2rem; padding:2px 12px !important; min-height:0; box-shadow:0 2px 8px rgba(31,93,110,.10);}}

/* logo */
.kps-logo {{font-weight:800; line-height:1.05; letter-spacing:-.5px;}}
.kps-logo .k {{background:linear-gradient(90deg,{ORANGE},#e08a4e); -webkit-background-clip:text; background-clip:text; color:transparent;}}
.kps-logo .a {{background:linear-gradient(90deg,{TEAL},{TEAL2}); -webkit-background-clip:text; background-clip:text; color:transparent;}}

/* header with orb */
.kps-head {{position:relative; overflow:hidden; border-radius:22px; padding:22px 26px; margin-bottom:16px;
  background:{CARD}; border:1px solid {BORDER}; box-shadow:0 4px 18px rgba(31,93,110,.07);
  border-left:6px solid {TEAL};}}
.kps-head .orb {{position:absolute; right:-30px; top:-40px; width:190px; height:190px; border-radius:50%;
  background:radial-gradient(circle at 35% 35%, #ffffff 0%, #9fd0cc 18%, {TEAL2} 45%, {TEAL} 70%, transparent 72%);
  opacity:.55; filter:blur(.3px);}}
.kps-head .orb2 {{position:absolute; right:120px; top:70px; width:46px; height:46px; border-radius:50%;
  background:radial-gradient(circle at 35% 35%, #fff 0%, #f0b48f 30%, {ORANGE} 70%, transparent 72%); opacity:.55;}}
@media (max-width:640px) {{
  .kps-head {{padding:18px 18px;}}
  .kps-head .orb {{width:110px; height:110px; right:-38px; top:-42px; opacity:.4;}}
  .kps-head .orb2 {{display:none;}}
}}
.kps-greet {{font-size:1.9rem; font-weight:800; color:{TEAL}; margin-top:6px; letter-spacing:-.5px;}}
.kps-sub {{color:{MUTED}; font-size:.98rem; margin-top:2px; max-width:560px;}}
.kps-tags {{margin-top:8px; font-weight:600; font-size:.88rem; color:{ORANGE};}}
.kps-tags span + span:before {{content:" | "; color:#d9b39f;}}

/* dashboard cards (keyed containers) */
[class*="st-key-card_"] {{background:{CARD}; border:1px solid {BORDER}; border-radius:20px; padding:16px 18px 14px;
  box-shadow:0 3px 14px rgba(31,93,110,.06); gap:.55rem;}}
[data-testid="stHorizontalBlock"]:has([class*="st-key-card_"]) {{align-items:stretch;}}
[data-testid="stColumn"]:has([class*="st-key-card_"]) > [data-testid="stVerticalBlock"] {{height:100%;}}
[class*="st-key-card_"] {{height:100%;}}
.kps-ch {{display:flex; align-items:center; gap:8px; font-weight:700; color:{TEAL}; font-size:1.02rem;}}
.kps-ch small {{color:{MUTED}; font-weight:500;}}
.kps-badge {{margin-left:auto; font-size:.72rem; font-weight:700; color:{ORANGE}; background:#f6e6dc;
  border-radius:999px; padding:2px 9px;}}
.kps-row {{display:flex; gap:10px; align-items:stretch; padding:8px 0; border-bottom:1px dashed #ebe5da;}}
.kps-row:last-child {{border-bottom:none;}}
.kps-time {{width:64px; flex:none; color:{MUTED}; font-size:.8rem; padding-top:2px;}}
.kps-ev {{flex:1; border-radius:10px; padding:7px 10px; font-size:.88rem; font-weight:600; color:{TEXT};
  border-left:4px solid; line-height:1.25;}}
.kps-ev small {{display:block; font-weight:500; color:{MUTED}; font-size:.75rem;}}
.kps-ev a {{color:inherit; text-decoration:none;}}
.kps-empty {{color:{MUTED}; font-size:.88rem; padding:10px 0;}}
.kps-item {{display:flex; gap:10px; align-items:center; padding:9px 0; border-bottom:1px dashed #ebe5da;}}
.kps-item:last-child {{border-bottom:none;}}
.kps-ico {{width:34px; height:34px; flex:none; border-radius:10px; display:flex; align-items:center; justify-content:center;
  background:#e6f0ef; font-size:1rem;}}
.kps-item b {{display:block; font-size:.88rem; color:{TEXT};}}
.kps-item small {{color:{MUTED}; font-size:.76rem;}}
.kps-on {{margin-left:auto; font-size:.72rem; font-weight:700; color:#1d7a52; background:#e2f3ea; border-radius:999px;
  padding:3px 10px; white-space:nowrap;}}
.kps-off {{margin-left:auto; font-size:.72rem; font-weight:700; color:{MUTED}; background:#efebe4; border-radius:999px;
  padding:3px 10px; white-space:nowrap;}}
.kps-log {{padding:8px 0; border-bottom:1px dashed #ebe5da; font-size:.86rem; color:{TEXT};}}
.kps-log small {{color:{ORANGE}; font-weight:700; margin-right:6px;}}
.kps-focus {{display:flex; align-items:center; gap:14px; margin-top:8px; padding:12px 14px; border-radius:14px;
  background:linear-gradient(135deg,#e7f1ef,#f6ebe3);}}
.kps-ring {{width:70px; height:70px; flex:none; border-radius:50%; display:flex; align-items:center; justify-content:center;}}
.kps-ring span {{width:54px; height:54px; border-radius:50%; background:{CARD}; display:flex; align-items:center;
  justify-content:center; font-weight:800; color:{TEAL}; font-size:.95rem;}}
.kps-reply {{background:#eef4f3; border-radius:12px; padding:10px 12px; font-size:.9rem; color:{TEXT};}}
.kps-reply small {{display:block; color:{MUTED}; font-size:.75rem; margin-bottom:3px;}}

/* tabs as pills */
.stTabs [role="tablist"] {{gap:4px; background:#ebe6dc; padding:5px; border-radius:16px; display:flex; width:100%;}}
.stTabs [data-testid="stTab"] {{border-radius:12px !important; padding:8px 6px !important; height:auto; flex:1 1 0;
  display:flex; justify-content:center; margin:0 !important; min-width:0; border:none !important;}}
.stTabs [data-testid="stTab"][aria-selected="true"] {{background:linear-gradient(90deg,{TEAL},{TEAL2}) !important;
  box-shadow:0 2px 8px rgba(31,93,110,.25);}}
.stTabs [data-testid="stTab"] p {{white-space:nowrap; font-size:.92rem; color:{TEXT};}}
.stTabs [data-testid="stTab"][aria-selected="true"] p {{color:#fff !important; font-weight:700;}}
.stTabs [role="tablist"] > div:not([data-testid="stTab"]) {{display:none !important;}}

/* chat */
[data-testid="stChatMessage"] {{border-radius:18px; padding:10px 14px; background:{CARD}; border:1px solid {BORDER};
  margin-bottom:8px; box-shadow:0 2px 8px rgba(31,93,110,.05);}}
[data-testid="stChatMessage"]:has(.kps-u) {{background:#e4efee; border-color:#c9dedb; margin-left:12%;}}
[data-testid="stChatMessage"]:not(:has(.kps-u)) {{margin-right:6%;}}
[data-testid="stAudioInput"] {{border:1.5px solid {ORANGE}; border-radius:18px; background:{CARD}; padding:4px 6px;}}
[data-testid="stAudioInput"] label p {{font-weight:700; color:{ORANGE};}}
[data-testid="stChatInput"] {{border-radius:18px !important;}}

/* buttons & pills */
.stButton > button, .stLinkButton > a {{border-radius:14px !important;}}
[data-testid="stPills"] button, [data-testid="stButtonGroup"] button {{border-radius:999px !important;
  background:{CARD} !important; border-color:{BORDER} !important;}}
[data-testid="stPills"] button p {{color:{TEAL}; font-weight:600;}}
[data-testid="stExpander"] details {{border-radius:12px; border-color:{BORDER}; background:{CARD};}}

/* calendar: one-line button rows and tappable dates */
[class*="st-key-navrow"] [data-testid="stElementContainer"], [class*="st-key-crow"] [data-testid="stElementContainer"],
[class*="st-key-navrow"] [data-testid="stButtonGroup"], [class*="st-key-crow"] [data-testid="stButtonGroup"] {{width:100% !important;}}
[class*="st-key-navrow"] [data-testid="stButtonGroup"] > div, [class*="st-key-crow"] [data-testid="stButtonGroup"] > div
  {{display:flex !important; width:100%; max-width:none !important; flex-wrap:nowrap !important;}}
[class*="st-key-navrow"] button, [class*="st-key-crow"] button {{flex:1 1 0; min-width:0; padding:6px 2px !important;}}
[class*="st-key-navrow"] button p {{white-space:nowrap; color:{TEAL};}}
[class*="st-key-crow"] button {{border-radius:10px !important; margin:0 1px !important;}}
[class*="st-key-crow"] button p {{white-space:normal; font-size:.82rem; line-height:1.15; text-align:center; color:{TEXT};}}
[class*="st-key-crow"] {{margin-bottom:-12px;}}
[class*="st-key-crow_m"] button {{height:54px; align-items:flex-start !important; padding-top:6px !important;}}
[class*="st-key-crow_m"] button p {{font-size:.9rem; font-weight:600;}}
.kps-wkhdr {{display:flex; color:{MUTED}; font-size:.75rem; margin-bottom:-8px; font-weight:600;}}
.kps-wkhdr span {{flex:1; text-align:center;}}
.st-key-crow_w [data-testid="stButtonGroup"] {{padding-left:47px; box-sizing:border-box;}}

/* bigger, easier-to-read text (owner's request) */
html {{font-size:18px;}}
@media (max-width:640px) {{ html {{font-size:17px;}} }}
.stMarkdown p, .stMarkdown li {{font-size:1.02rem; line-height:1.55;}}
.kps-greet {{font-size:2.3rem;}}
.kps-sub {{font-size:1.05rem;}}
.kps-tags {{font-size:.98rem;}}
.kps-ch {{font-size:1.18rem;}}
.kps-ch small {{font-size:.88rem;}}
.kps-badge, .kps-on, .kps-off {{font-size:.8rem;}}
.kps-time {{font-size:.9rem; width:72px;}}
.kps-ev {{font-size:1rem;}}
.kps-ev small {{font-size:.85rem;}}
.kps-item b {{font-size:1rem;}}
.kps-item small {{font-size:.86rem;}}
.kps-ico {{width:40px; height:40px; font-size:1.15rem;}}
.kps-log, .kps-empty, .kps-reply {{font-size:1rem;}}
.stTabs [data-testid="stTab"] p {{font-size:1.02rem;}}
@media (max-width:640px) {{ .stTabs [data-testid="stTab"] p {{font-size:.78rem;}}
  .stTabs [data-testid="stTab"] {{padding:8px 1px !important;}} }}
.kps-ch {{white-space:nowrap;}}
.kps-ch small {{overflow:hidden; text-overflow:ellipsis;}}
[data-testid="stPills"] button p {{font-size:.98rem;}}
[class*="st-key-crow"] button p {{font-size:.92rem;}}
[class*="st-key-crow_m"] button p {{font-size:1rem;}}
.kps-wkhdr {{font-size:.85rem;}}
</style>
"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def esc(text):
    return html.escape(str(text))


def logo_html(size="2.1rem"):
    return f'<div class="kps-logo" style="font-size:{size}"><span class="k">KPS</span><span class="a">Agent</span></div>'


def header(greeting, date_text, clock, tags):
    tag_html = "".join(f"<span>{esc(t)}</span>" for t in tags)
    st.markdown(
        f'<div class="kps-head"><div class="orb"></div><div class="orb2"></div>{logo_html("1.5rem")}'
        f'<div class="kps-greet">{esc(greeting)}</div>'
        f'<div class="kps-sub">Your AI assistant is ready to help you focus on your PhD and meetings.</div>'
        f'<div class="kps-sub" style="font-weight:600;color:{TEAL}">{esc(date_text)} · 🕒 {esc(clock)}</div>'
        f'<div class="kps-tags">{tag_html}</div></div>',
        unsafe_allow_html=True,
    )


def card_head(icon, title, sub="", badge=""):
    return (f'<div class="kps-ch">{icon} {esc(title)}' + (f' <small>· {esc(sub)}</small>' if sub else "")
            + (f'<span class="kps-badge">{esc(badge)}</span>' if badge else "") + "</div>")


def timeline(rows):
    """rows: list of (time_text, title, sub, colour, link)."""
    if not rows:
        return '<div class="kps-empty">Nothing booked — a free day 🎉</div>'
    out = ""
    for t, title, sub, colour, link in rows:
        inner = f"{esc(title)}<small>{esc(sub)}</small>"
        if link:
            inner = f'<a href="{esc(link)}" target="_blank">{inner}</a>'
        out += (f'<div class="kps-row"><div class="kps-time">{esc(t)}</div>'
                f'<div class="kps-ev" style="border-color:{colour};background:{colour}14">{inner}</div></div>')
    return out


def items(rows):
    """rows: list of (icon, title, sub, on)."""
    return "".join(
        f'<div class="kps-item"><div class="kps-ico">{icon}</div><div><b>{esc(t)}</b><small>{esc(s)}</small></div>'
        f'<span class="{"kps-on" if on else "kps-off"}">{"● Active" if on else "Off"}</span></div>'
        for icon, t, s, on in rows)


def log_rows(entries):
    if not entries:
        return '<div class="kps-empty">No PhD notes yet. Say “Agent, log: …”</div>'
    return "".join(f'<div class="kps-log"><small>{esc(e["date"][5:])}</small>{esc(e["entry"])}</div>' for e in entries)


def score_ring(pct, label, sub):
    pct = pct or 0
    colour = TEAL if pct >= 70 else ("#d99a2b" if pct >= 40 else ORANGE)
    return (f'<div class="kps-focus"><div class="kps-ring" style="width:92px;height:92px;'
            f'background:conic-gradient({colour} {pct}%, #dfe8e6 0)"><span style="width:72px;height:72px;'
            f'font-size:1.35rem">{pct}%</span></div><div><b style="color:{TEAL};font-size:1.1rem">{esc(label)}</b><br>'
            f'<small style="color:{MUTED}">{esc(sub)}</small></div></div>')


def score_bars(rows):
    """rows: (label, pct or None, detail)."""
    out = ""
    for label, pct, detail in rows:
        width = pct if pct is not None else 0
        shown = f"{pct}%" if pct is not None else "—"
        out += (f'<div style="margin-top:9px"><div style="display:flex;justify-content:space-between;font-size:.88rem">'
                f'<b style="color:{TEXT}">{esc(label)}</b><span style="color:{MUTED}">{esc(detail)} · '
                f'<b style="color:{TEAL}">{shown}</b></span></div><div style="height:9px;border-radius:9px;'
                f'background:#ebe6dc;margin-top:4px"><div style="height:9px;border-radius:9px;width:{width}%;'
                f'background:linear-gradient(90deg,{TEAL},{TEAL2})"></div></div></div>')
    return out


def trend(points):
    """points: (date, pct or None) for 7 days -> small bar chart."""
    bars = ""
    for d, p in points:
        h = max(4, int((p or 0) * 0.7))
        bars += (f'<div style="flex:1;text-align:center"><div style="height:74px;display:flex;align-items:flex-end;'
                 f'justify-content:center"><div title="{esc(p) if p is not None else "no plan"}" style="width:62%;'
                 f'height:{h}px;border-radius:6px 6px 2px 2px;background:{TEAL if p is not None else "#e5dfd4"}">'
                 f'</div></div><div style="font-size:.72rem;color:{MUTED};margin-top:3px">{d:%a}</div>'
                 f'<div style="font-size:.7rem;color:{TEAL};font-weight:700">{"" if p is None else str(p) + "%"}</div></div>')
    return f'<div style="display:flex;gap:4px;margin-top:10px">{bars}</div>'


def ring(done, goal, label, sub):
    pct = min(100, round(100 * done / goal)) if goal else 0
    return (f'<div class="kps-focus"><div class="kps-ring" style="background:conic-gradient({TEAL} {pct}%, #dfe8e6 0)">'
            f'<span>{pct}%</span></div><div><b style="color:{TEAL}">{esc(label)}</b><br>'
            f'<small style="color:{MUTED}">{esc(sub)}</small></div></div>')
