"""PhD progress log.

Stored in a Google Sheet when PHD_SHEET_ID is set (survives restarts on
Streamlit Cloud). Otherwise stored in data/phd_log.json on this computer.
"""
import json
from datetime import timedelta
from pathlib import Path

from . import config, google_cal
from .timeutil import now, parse

LOCAL_FILE = Path(__file__).resolve().parent.parent / "data" / "phd_log.json"
SHEET_RANGE = "Log!A:D"


def _use_sheet():
    from . import session

    ok = bool(config.get("PHD_SHEET_ID")) and google_cal.is_configured()
    if session.public_mode() and not ok:
        # Never fall back to the shared local file when many people use the app.
        raise RuntimeError("Your PhD log sheet isn't ready. Please sign in again.")
    return ok


def where():
    try:
        return "Google Sheet" if _use_sheet() else "local file (this computer only)"
    except RuntimeError:
        return "not ready"


def add_entry(entry, project=""):
    t = now()
    row = [t.strftime("%Y-%m-%d"), t.strftime("%H:%M"), project or "", entry]
    if _use_sheet():
        google_cal.service("sheets", "v4").spreadsheets().values().append(
            spreadsheetId=config.get("PHD_SHEET_ID"),
            range=SHEET_RANGE,
            valueInputOption="RAW",
            body={"values": [row]},
        ).execute()
    else:
        LOCAL_FILE.parent.mkdir(exist_ok=True)
        rows = json.loads(LOCAL_FILE.read_text("utf-8")) if LOCAL_FILE.exists() else []
        rows.append(row)
        LOCAL_FILE.write_text(json.dumps(rows, indent=1, ensure_ascii=False), "utf-8")
    return {"saved": True, "date": row[0], "time": row[1], "project": row[2], "entry": entry, "stored_in": where()}


def get_entries(days=7):
    if _use_sheet():
        rows = (
            google_cal.service("sheets", "v4")
            .spreadsheets()
            .values()
            .get(spreadsheetId=config.get("PHD_SHEET_ID"), range=SHEET_RANGE)
            .execute()
            .get("values", [])
        )
        rows = rows[1:]  # header row
    else:
        rows = json.loads(LOCAL_FILE.read_text("utf-8")) if LOCAL_FILE.exists() else []
    since = (now() - timedelta(days=int(days))).date()
    out = []
    for r in rows:
        r = list(r) + [""] * (4 - len(r))
        try:
            if parse(r[0]).date() < since:
                continue
        except ValueError:
            continue
        out.append({"date": r[0], "time": r[1], "project": r[2], "entry": r[3]})
    return out
