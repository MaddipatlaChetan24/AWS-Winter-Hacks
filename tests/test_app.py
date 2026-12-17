import base64
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))
import app

POSTER = [{"artist": "a", "venue": "V", "date": "2026-12-20", "start": "10:00", "end": None}]


def call(path, body, **event):
    out = app.handler({"rawPath": path, "body": json.dumps(body), **event}, None)
    return out["statusCode"], json.loads(out["body"])


class FakeTable:
    def __init__(self):
        self.items = {}

    def get_item(self, Key):
        return {"Item": self.items[Key["id"]]} if Key["id"] in self.items else {}

    def put_item(self, Item):
        self.items[Item["id"]] = dict(Item)

    def update_item(self, Key, UpdateExpression, ExpressionAttributeValues):
        v = ExpressionAttributeValues
        self.items[Key["id"]].update(checked=v[":c"], checked_for=v[":f"])


class FakeS3:
    def __init__(self):
        self.keys = []

    def put_object(self, Bucket, Key, Body):
        self.keys.append(Key)


@pytest.fixture
def aws(monkeypatch):
    table, s3 = FakeTable(), FakeS3()
    monkeypatch.setenv("BUCKET", "b")
    monkeypatch.setenv("TABLE", "t")
    monkeypatch.setattr(app, "_table", lambda: table)
    monkeypatch.setattr(app, "_s3", lambda: s3)
    return table, s3


@pytest.fixture
def fake_models(monkeypatch, aws):
    calls = {"read": 0, "check": 0}

    def read(image):
        calls["read"] += 1
        return [dict(x) for x in POSTER]

    def check(image, found):
        calls["check"] += 1
        return [{**x, "unclear": True} for x in found]

    monkeypatch.setattr(app, "read_poster", read)
    monkeypatch.setattr(app, "check_poster", check)
    monkeypatch.setattr(app, "explain_plan", lambda schedule: f"{len(schedule)} concert(s)")
    return calls


IMAGE = base64.b64encode(b"jpeg bytes").decode()


def test_extract_reads_and_stores(fake_models, aws):
    assert call("/extract", {"image": IMAGE}) == (200, {"concerts": POSTER})
    table, s3 = aws
    (item,) = table.items.values()
    assert s3.keys == [f"posters/{item['id']}.jpg"] and item["expires"] - item["created"] == 14 * 86400


def test_repeat_poster_costs_no_model_calls(fake_models):
    first = call("/extract", {"image": IMAGE})[1]["concerts"]
    checked = call("/check", {"image": IMAGE, "concerts": first})[1]["concerts"]
    assert call("/extract", {"image": IMAGE}) == (200, {"concerts": POSTER, "cached": True})
    assert call("/check", {"image": IMAGE, "concerts": first}) == (200, {"concerts": checked, "cached": True})
    assert fake_models == {"read": 1, "check": 1}


def test_check_reruns_when_entries_differ(fake_models):
    call("/extract", {"image": IMAGE})
    call("/check", {"image": IMAGE, "concerts": POSTER})
    call("/check", {"image": IMAGE, "concerts": [{**POSTER[0], "artist": "edited"}]})
    assert fake_models["check"] == 2


def test_expired_cache_is_ignored(fake_models, aws):
    call("/extract", {"image": IMAGE})
    for item in aws[0].items.values():
        item["expires"] = 0
    call("/extract", {"image": IMAGE})
    assert fake_models["read"] == 2


def test_broken_cache_still_reads(fake_models, monkeypatch):
    def down():
        raise RuntimeError("dynamodb down")
    monkeypatch.setattr(app, "_table", down)
    assert call("/extract", {"image": IMAGE}) == (200, {"concerts": POSTER})
    assert call("/check", {"image": IMAGE, "concerts": POSTER})[0] == 200


def test_storage_failure_keeps_the_reading(fake_models, monkeypatch):
    def broken(*_):
        raise RuntimeError("s3 down")
    monkeypatch.setattr(app, "_s3", broken)
    assert call("/extract", {"image": IMAGE}) == (200, {"concerts": POSTER})


def test_model_failure_is_a_clear_502(fake_models, monkeypatch):
    def timeout(_):
        raise TimeoutError("read timed out")
    monkeypatch.setattr(app, "read_poster", timeout)
    status, body = call("/extract", {"image": IMAGE})
    assert status == 502 and "try again" in body["error"]


def test_too_many_entries_poster_is_a_400(fake_models, monkeypatch):
    def full(_):
        raise ValueError("poster has too many entries; crop it and upload in parts")
    monkeypatch.setattr(app, "read_poster", full)
    assert call("/extract", {"image": IMAGE})[0] == 400


def test_plan_and_explain(fake_models):
    status, out = call("/plan", {"concerts": POSTER, "prefs": {}})
    assert status == 200 and [c["artist"] for c in out["schedule"]] == ["a"]
    assert call("/explain", {"schedule": out["schedule"]}) == (200, {"text": "1 concert(s)"})


def test_base64_body_and_limits(fake_models):
    raw = base64.b64encode(json.dumps({"concerts": POSTER}).encode()).decode()
    out = app.handler({"rawPath": "/plan", "body": raw, "isBase64Encoded": True}, None)
    assert out["statusCode"] == 200
    assert call("/plan", {"concerts": POSTER * 151})[0] == 400
    big = app.handler({"rawPath": "/extract", "body": "x" * (app.MAX_BODY + 1)}, None)
    assert big["statusCode"] == 413


def test_bad_requests_are_400(fake_models):
    assert call("/extract", {})[0] == 400
    assert call("/plan", {"concerts": POSTER, "prefs": {"from": "noon"}})[0] == 400
    out = app.handler({"rawPath": "/plan", "body": "{not json"}, None)
    assert out["statusCode"] == 400


def test_plan_includes_calendar(fake_models):
    status, out = call("/plan", {"concerts": POSTER, "prefs": {}})
    assert status == 200 and out["ics"].startswith("BEGIN:VCALENDAR") and "SUMMARY:a" in out["ics"]


def test_prefs_route(fake_models, monkeypatch):
    monkeypatch.setattr(app, "read_prefs", lambda text: {"ragas": ["Todi"]})
    assert call("/prefs", {"text": "I love Todi"}) == (200, {"prefs": {"ragas": ["Todi"]}})
    assert call("/prefs", {})[0] == 400
