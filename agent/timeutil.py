from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from . import config


def tz():
    return ZoneInfo(config.timezone_name())


def now():
    return datetime.now(tz())


def parse(value):
    """Parse an ISO date/time. Times without a zone are taken as local time."""
    if isinstance(value, datetime):
        dt = value
    else:
        s = str(value).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz())
    return dt


def parse_utc_naive(s):
    """Microsoft Graph returns '2026-12-03T09:30:00.0000000' in UTC."""
    return datetime.fromisoformat(s[:19]).replace(tzinfo=timezone.utc)


def to_utc_naive(dt):
    return dt.astimezone(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


def fmt(dt):
    return dt.astimezone(tz()).strftime("%a %d %b %Y, %I:%M %p")


def fmt_time(dt):
    return dt.astimezone(tz()).strftime("%I:%M %p").lstrip("0")
