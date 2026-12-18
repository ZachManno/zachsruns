"""Add-to-calendar links for a run: a Google Calendar URL and an .ics file for Apple Calendar."""
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from utils.app_time import APP_TIMEZONE


def run_start_end(run):
    """Start and end of a run as aware datetimes in local (Eastern) time."""
    start = datetime.combine(run.date, run.start_time).replace(tzinfo=APP_TIMEZONE)
    end = datetime.combine(run.date, run.end_time).replace(tzinfo=APP_TIMEZONE)
    if end <= start:
        # Ends after midnight (or has no real end): roll it to the next day
        end += timedelta(days=1)
    return start, end


def _location_text(run):
    loc = run.location_entity
    if not loc:
        return ''
    if loc.address:
        return f"{loc.name}, {loc.address}"
    return loc.name


def _details_text(run, frontend_url):
    parts = []
    if run.description:
        parts.append(run.description.strip())
    parts.append(f"RSVP: {frontend_url}/")
    return '\n\n'.join(parts)


def google_calendar_url(run, frontend_url):
    start, end = run_start_end(run)
    fmt = '%Y%m%dT%H%M%S'
    params = {
        'action': 'TEMPLATE',
        'text': run.title,
        'dates': f"{start.strftime(fmt)}/{end.strftime(fmt)}",
        'ctz': 'America/New_York',
        'details': _details_text(run, frontend_url),
        'location': _location_text(run),
    }
    return 'https://calendar.google.com/calendar/render?' + urlencode(params)


def _ics_escape(value):
    return (value.replace('\\', '\\\\').replace(';', '\\;')
            .replace(',', '\\,').replace('\r\n', '\\n').replace('\n', '\\n'))


def _fold(line):
    """Fold lines longer than 75 octets, as RFC 5545 asks."""
    data = line.encode('utf-8')
    if len(data) <= 75:
        return line
    out, chunk = [], b''
    for ch in line:
        b = ch.encode('utf-8')
        if len(chunk) + len(b) > (75 if not out else 74):
            out.append(chunk.decode('utf-8'))
            chunk = b''
        chunk += b
    out.append(chunk.decode('utf-8'))
    return '\r\n '.join(out)


def run_ics(run, frontend_url):
    """A one-event iCalendar file for the run (times in UTC)."""
    start, end = run_start_end(run)
    utc = '%Y%m%dT%H%M%SZ'
    lines = [
        'BEGIN:VCALENDAR',
        'VERSION:2.0',
        "PRODID:-//Zach's Runs//Runs//EN",
        'CALSCALE:GREGORIAN',
        'METHOD:PUBLISH',
        'BEGIN:VEVENT',
        f"UID:run-{run.id}@zachsruns",
        f"DTSTAMP:{datetime.now(timezone.utc).strftime(utc)}",
        f"DTSTART:{start.astimezone(timezone.utc).strftime(utc)}",
        f"DTEND:{end.astimezone(timezone.utc).strftime(utc)}",
        f"SUMMARY:{_ics_escape(run.title)}",
        f"DESCRIPTION:{_ics_escape(_details_text(run, frontend_url))}",
    ]
    location = _location_text(run)
    if location:
        lines.append(f"LOCATION:{_ics_escape(location)}")
    lines.append(f"URL:{frontend_url}/")
    lines += ['END:VEVENT', 'END:VCALENDAR']
    return '\r\n'.join(_fold(l) for l in lines) + '\r\n'
