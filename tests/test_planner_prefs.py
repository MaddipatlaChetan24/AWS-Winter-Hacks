import itertools
import random
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))
from planner import _prefs, _reachable, _score, clean, plan


def c(artist, start, end, venue="A", date="2026-12-20", **kw):
    return {"artist": artist, "venue": venue, "date": date, "start": start, "end": end, "id": artist, **kw}


def names(result):
    return [x["artist"] for x in result["schedule"]]


def test_pinned_concert_wins_and_overrides_free_hours():
    items = [c("fav", "10:00", "12:00"), c("pin", "11:00", "13:00", "B"), c("early", "07:00", "08:00")]
    out = plan(items, {"artists": ["fav"], "pinned": ["pin", "early"], "from": "09:00"})
    assert names(out) == ["early", "pin"]
    assert out["schedule"][1]["why"][0] == "you pinned it as a must-see"
    assert out["dropped"][0]["reason"].startswith("clashes with pin")


def test_two_pinned_clashing_concerts_say_so():
    out = plan([c("p1", "10:00", "12:00"), c("p2", "11:00", "13:00", "B")], {"pinned": ["p1", "p2"]})
    assert len(out["schedule"]) == 1 and out["dropped"][0]["reason"].endswith("you pinned both")


def test_pin_matches_merged_duplicate_ids():
    items = [c("a", "10:00", None, id="1"), c("A", "10:00", None, id="2"), c("b", "10:30", "11:30", "B", id="3")]
    assert names(plan(items, {"pinned": ["2"]})) == ["a"]


def test_travel_time_per_venue_pair():
    items = [c("one", "10:00", "11:00", "Hall A"), c("two", "11:10", "12:00", "Hall B")]
    assert len(names(plan(items, {"travel_min": 30}))) == 1
    near = {"travel_min": 30, "travel": [{"a": "hall b", "b": "HALL A", "min": 10}]}
    assert names(plan(items, near)) == ["one", "two"]


def test_max_per_day():
    items = [c("x", "09:00", "10:00"), c("y", "11:00", "12:00"), c("fav", "13:00", "14:00"),
             c("z", "15:00", "16:00"), c("next", "09:00", "10:00", date="2026-12-21")]
    out = plan(items, {"max_per_day": 2, "artists": ["fav"]})
    assert len([x for x in out["schedule"] if x["date"] == "2026-12-20"]) == 2
    assert "fav" in names(out) and "next" in names(out)
    assert {x["reason"] for x in out["dropped"]} == {"you asked for at most 2 a day"}


def test_meal_break():
    items = [c("lunch", "12:30", "13:30"), c("morning", "10:00", "12:00"), c("pin", "13:00", "14:00", "B")]
    out = plan(items, {"meal_from": "12:00", "meal_to": "13:00", "pinned": ["pin"]})
    assert names(out) == ["morning", "pin"]
    assert out["dropped"] == [{**out["dropped"][0], "reason": "overlaps your meal break"}]


@pytest.mark.parametrize("bad", [{"meal_from": "12:00"}, {"max_per_day": "lots"}, {"to": "9pm"},
                                 {"travel": [{"a": "x", "b": "y", "min": "far"}]}, "not a dict"])
def test_bad_prefs_are_rejected(bad):
    with pytest.raises((ValueError, TypeError)):
        plan([c("a", "10:00", None)], bad)


def brute_force(concerts, prefs):
    """Best total score over every subset that can be attended in order."""
    p = _prefs(prefs)
    usable, _ = clean(concerts)
    best = 0
    for r in range(1, len(usable) + 1):
        if p["max_per_day"] and r > p["max_per_day"]:
            break
        for combo in itertools.combinations(sorted(usable, key=lambda x: (x["_start"], x["_end"])), r):
            if all(_reachable(a, b, p) for a, b in zip(combo, combo[1:])):
                best = max(best, sum(_score(x, p) for x in combo))
    return best


def test_optimiser_matches_brute_force_on_random_days():
    rng = random.Random(7)
    for trial in range(300):
        items = []
        for k in range(rng.randint(1, 8)):
            start = rng.randrange(8 * 60, 20 * 60, 15)
            end = start + rng.choice([45, 60, 90, 120, 150])
            items.append(c(f"artist{k}", f"{start // 60:02d}:{start % 60:02d}",
                           f"{end // 60:02d}:{end % 60:02d}", rng.choice("ABC"), ragas=[rng.choice(["Todi", "Kalyani"])]))
        prefs = {"travel_min": rng.choice([0, 15, 30, 60]), "artists": ["artist1"], "ragas": ["todi"],
                 "max_per_day": rng.choice([None, 1, 2, 3]),
                 "pinned": rng.sample([x["id"] for x in items], k=min(1, len(items)) * rng.randint(0, 1))}
        out = plan(items, prefs)
        p = _prefs(prefs)
        got = sum(_score(x, p) for x in clean(out["schedule"])[0])
        assert got == brute_force(items, prefs), (trial, items, prefs)


def test_150_concerts_in_one_day_is_fast():
    items = [c(f"a{i}", f"{8 + i % 13:02d}:{(i * 7) % 60:02d}", None, "ABCDE"[i % 5]) for i in range(150)]
    t = time.perf_counter()
    plan(items, {"travel": [{"a": "A", "b": "B", "min": 5}]})
    plan(items, {"max_per_day": 5})
    assert time.perf_counter() - t < 2
