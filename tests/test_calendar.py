import sys
from datetime import datetime, timezone
from pathlib import Path

from icalendar import Calendar

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))
from calendar_ics import to_ics
from planner import plan

NOW = datetime(2026, 12, 17, tzinfo=timezone.utc)


def events(text):
    return [e for e in Calendar.from_ical(text).walk("VEVENT")]


def test_plan_exports_as_valid_calendar_in_chennai_time():
    out = plan([{"artist": "Sample Artist A", "venue": "Example Hall", "date": "2026-12-20",
                 "start": "10:00", "end": "12:00", "ragas": ["Kalyani"]}], {})
    text = to_ics(out["schedule"], NOW)
    assert text.endswith("\r\n") and all(len(l.encode()) <= 75 for l in text.split("\r\n"))
    (e,) = events(text)
    assert e["SUMMARY"] == "Sample Artist A" and e["LOCATION"] == "Example Hall"
    assert e.decoded("DTSTART") == datetime(2026, 12, 20, 4, 30, tzinfo=timezone.utc)  # 10:00 IST
    assert e.decoded("DTEND") == datetime(2026, 12, 20, 6, 30, tzinfo=timezone.utc)
    assert "Kalyani" in str(e["DESCRIPTION"])


def test_assumed_end_and_past_midnight():
    out = plan([{"artist": "a", "venue": "V", "date": "2026-12-20", "start": "21:00", "end": "00:30"},
                {"artist": "b", "venue": "V", "date": "2026-12-21", "start": "18:00", "end": None}], {})
    night, assumed = events(to_ics(out["schedule"], NOW))
    assert night.decoded("DTEND") == datetime(2026, 12, 20, 19, 0, tzinfo=timezone.utc)
    assert "assumed" in str(assumed["DESCRIPTION"])


def test_tamil_commas_and_newlines_survive():
    name = "சஞ்சய், சுப்ரமணியன்; Trio\nextra " * 4
    text = to_ics([{"artist": name, "venue": "Hall, T. Nagar", "date": "2026-12-22",
                    "start": "16:00", "end": "18:00"}], NOW)
    assert all(len(l.encode()) <= 75 for l in text.split("\r\n"))
    (e,) = events(text)
    assert str(e["SUMMARY"]) == name and str(e["LOCATION"]) == "Hall, T. Nagar"
    assert "\nBEGIN" not in text.replace("\r\n", "")  # no injected lines


def test_empty_plan_and_stable_ids():
    assert events(to_ics([], NOW)) == []
    s = [{"artist": "a", "venue": "V", "date": "2026-12-20", "start": "10:00", "end": "11:00"}]
    assert to_ics(s, NOW) == to_ics(s, NOW)
