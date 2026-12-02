"""Pre-filled Teams / Outlook "new meeting" forms. Needs no permissions:
the link opens Teams or Outlook with everything filled in, and you press Send/Save."""
from urllib.parse import quote, urlencode


def _q(params):
    return urlencode({k: v for k, v in params.items() if v}, quote_via=quote)


# Outlook/Teams meetings get Outlook's default reminder (15 minutes unless changed in Outlook settings).


def teams_meeting(title, start, end, attendees=None, description=""):
    return "https://teams.microsoft.com/l/meeting/new?" + _q({
        "subject": title,
        "startTime": start.isoformat(),
        "endTime": end.isoformat(),
        "attendees": ",".join(attendees or []),
        "content": description,
    })


def outlook_event(title, start, end, attendees=None, description="", location=""):
    return "https://outlook.office.com/calendar/deeplink/compose?" + _q({
        "subject": title,
        "startdt": start.isoformat(),
        "enddt": end.isoformat(),
        "to": ",".join(attendees or []),
        "body": description,
        "location": location,
    })
