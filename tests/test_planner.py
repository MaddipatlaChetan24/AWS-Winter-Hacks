import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))
from extract import parse
from planner import plan


def c(artist, start, end, venue="A", **kw):
    return {"artist": artist, "venue": venue, "date": "2026-12-20", "start": start, "end": end, **kw}


def names(result):
    return [x["artist"] for x in result["schedule"]]


def test_travel_time_blocks_a_tight_change():
    items = [c("one", "10:00", "11:00"), c("two", "11:15", "12:00", "B")]
    assert len(names(plan(items, {}))) == 1
    assert names(plan(items, {"travel_min": 15})) == ["one", "two"]


def test_favourite_beats_two_others():
    items = [c("star", "10:00", "13:00", "B"), c("x", "10:00", "11:00"), c("y", "12:00", "13:00")]
    assert names(plan(items, {"artists": ["star"]})) == ["star"]


def test_unclear_and_conflicting_go_to_review():
    items = [c("a", "10:00", None, unclear=True), c("b", "14:00", None), c("d", "14:00", None)]
    out = plan(items, {})
    assert out["schedule"] == [] and len(out["needs_review"]) == 3


def test_duplicates_merge_and_end_is_marked_assumed():
    out = plan([c("a", "10:00", None), c("A", "10:00", None)], {})
    assert len(out["schedule"]) == 1 and out["schedule"][0]["assumed_end"]


def test_model_output_with_extra_text():
    assert parse('Here:\n```json\n[{"artist": "a"}]\n```') == [{"artist": "a"}]


def test_checker_can_only_add_doubt():
    from agents import merge_flags

    original = [{"artist": "a", "unclear": False}]
    assert merge_flags(original, [{"artist": "changed", "unclear": False}]) == original
    assert merge_flags(original, [{"unclear": True}])[0]["unclear"]
    assert merge_flags(original, [])[0]["unclear"]


def test_unpadded_and_late_times():
    assert names(plan([c("a", "9:30", "10:30")], {"from": "10:00"})) == []
    assert names(plan([c("late", "22:00", None)], {"to": "21:30"})) == []
    assert names(plan([c("night", "21:00", "00:30")], {})) == ["night"]


def test_bad_entry_does_not_break_the_plan():
    out = plan([c(["x"], "10:00", None, ragas=[None]), c("ok", "14:00", None), "junk"], {"travel_min": 1e12})
    assert names(out) == ["ok"]


def test_confirmed_entry_wins_its_slot_and_duplicate_ids_merge():
    out = plan([c("a", "10:00", None, id="1", confirmed=True), c("A", "10:00", None, id="2"),
                c("b", "10:00", None, id="3")], {})
    assert out["schedule"][0]["ids"] == ["1", "2"] and [x["id"] for x in out["needs_review"]] == ["3"]
