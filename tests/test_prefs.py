import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))
from prefs import parse_object, safe_prefs
from planner import plan


def test_model_settings_are_kept_when_valid():
    raw = parse_object('Sure! {"artists": ["Sanjay"], "ragas": ["Todi"], "from": "16:00", "to": "21:30",'
                       ' "travel_min": 20, "max_per_day": 2, "meal_from": "13:00", "meal_to": "14:00"}')
    assert safe_prefs(raw) == {"artists": ["Sanjay"], "ragas": ["Todi"], "from": "16:00", "to": "21:30",
                               "travel_min": 20, "max_per_day": 2, "meal_from": "13:00", "meal_to": "14:00"}


def test_anything_unexpected_is_dropped():
    raw = {"artists": "Sanjay", "ragas": [1, "", "Kalyani"], "from": "4pm", "to": "25:00",
           "travel_min": 1e9, "max_per_day": True, "meal_from": "13:00", "pinned": ["x"], "admin": True}
    assert safe_prefs(raw) == {"ragas": ["Kalyani"]}


def test_output_always_plans():
    out = safe_prefs({"from": "16:00", "max_per_day": 1, "travel_min": 0})
    concert = {"artist": "a", "venue": "V", "date": "2026-12-20", "start": "17:00", "end": None}
    assert len(plan([concert], out)["schedule"]) == 1


@pytest.mark.parametrize("text", ["no json here", "[1, 2]", "{broken"])
def test_bad_model_output_raises_value_error(text):
    with pytest.raises(ValueError):
        parse_object(text)
