"""Calendar export (RFC 5545). Times are written in UTC; Chennai is UTC+5:30 all year."""
import hashlib
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def _escape(text):
    text = str(text or "").replace("\r", "")
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line):
    """Split lines over 75 bytes without cutting a UTF-8 character (Tamil text is multi-byte)."""
    parts, current, size, limit = [], "", 0, 75
    for ch in line:
        n = len(ch.encode())
        if size + n > limit:
            parts.append(current)
            current, size, limit = "", 0, 74  # continuation lines start with a space
        current += ch
        size += n
    parts.append(current)
    return "\r\n ".join(parts)


def _utc(date, clock):
    local = datetime.strptime(f"{date} {clock}", "%Y-%m-%d %H:%M").replace(tzinfo=IST)
    return local.astimezone(timezone.utc)


def to_ics(schedule, now=None):
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Margazhi Planner//EN",
             "CALSCALE:GREGORIAN", "METHOD:PUBLISH"]
    for c in schedule:
        start, end = _utc(c["date"], c["start"]), _utc(c["date"], c["end"])
        if end <= start:
            end += timedelta(days=1)  # runs past midnight
        key = "|".join(str(c.get(k)) for k in ("date", "start", "venue", "artist"))
        notes = []
        if c.get("ragas"):
            notes.append("Ragas: " + ", ".join(c["ragas"]))
        if c.get("assumed_end"):
            notes.append("End time not on the poster; 2 hours assumed.")
        lines += ["BEGIN:VEVENT",
                  f"UID:{hashlib.sha256(key.encode()).hexdigest()[:24]}@margazhi-planner",
                  f"DTSTAMP:{stamp}",
                  f"DTSTART:{start:%Y%m%dT%H%M%SZ}",
                  f"DTEND:{end:%Y%m%dT%H%M%SZ}",
                  f"SUMMARY:{_escape(c['artist'])}",
                  f"LOCATION:{_escape(c['venue'])}"]
        if notes:
            lines.append("DESCRIPTION:" + _escape("\n".join(notes)))
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "".join(_fold(line) + "\r\n" for line in lines)
