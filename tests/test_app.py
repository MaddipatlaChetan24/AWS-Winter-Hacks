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


@pytest.fixture
def fake_models(monkeypatch):
    stored = []
    monkeypatch.setattr(app, "read_poster", lambda image: [dict(x) for x in POSTER])
    monkeypatch.setattr(app, "check_poster", lambda image, found: found)
    monkeypatch.setattr(app, "explain_plan", lambda schedule: f"{len(schedule)} concert(s)")
    monkeypatch.setattr(app, "_store", lambda image, found: stored.append(image))
    return stored


IMAGE = base64.b64encode(b"jpeg bytes").decode()


def test_extract_reads_and_stores(fake_models):
    assert call("/extract", {"image": IMAGE}) == (200, {"concerts": POSTER})
    assert fake_models == [b"jpeg bytes"]


def test_storage_failure_keeps_the_reading(fake_models, monkeypatch):
    def broken(*_):
        raise RuntimeError("s3 down")
    monkeypatch.setattr(app, "_store", broken)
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
