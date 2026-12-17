import base64
import hashlib
import json
import os
import time
import traceback

from agents import check_poster, explain_plan, read_poster, read_prefs
from calendar_ics import to_ics
from planner import clean, plan


def _reply(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json"},
            "body": json.dumps(body)}


KEEP_DAYS = 14  # the page promises posters are kept at most 14 days


def _table():
    import boto3
    return boto3.resource("dynamodb").Table(os.environ["TABLE"])


def _s3():
    import boto3
    return boto3.client("s3")


def _key(image):
    """Same image, same key: a repeat upload (like the sample poster) costs no model call."""
    return hashlib.sha256(image).hexdigest()


def _cached(image):
    """The stored item for this image, or None. Cache trouble never blocks a reading."""
    try:
        item = _table().get_item(Key={"id": _key(image)}).get("Item")
        return item if item and int(item.get("expires", 0)) > time.time() else None
    except Exception:
        traceback.print_exc()
        return None


def _store(image, concerts):
    key = _key(image)
    _s3().put_object(Bucket=os.environ["BUCKET"], Key=f"posters/{key}.jpg", Body=image)
    _table().put_item(Item={"id": key, "concerts": json.dumps(concerts), "created": int(time.time()),
                            "expires": int(time.time()) + KEEP_DAYS * 86400})


def _store_check(image, concerts, checked):
    try:
        _table().update_item(Key={"id": _key(image)}, UpdateExpression="SET checked = :c, checked_for = :f",
                             ExpressionAttributeValues={":c": json.dumps(checked), ":f": json.dumps(concerts)})
    except Exception:
        traceback.print_exc()


MAX_BODY, MAX_CONCERTS = 4_000_000, 150


def handler(event, _context):
    try:
        raw = event.get("body") or "{}"
        if event.get("isBase64Encoded"):
            raw = base64.b64decode(raw)
        if len(raw) > MAX_BODY:
            return _reply(413, {"error": "upload is too large"})
        body = json.loads(raw)
        for key in ("concerts", "schedule"):
            if len(body.get(key) or []) > MAX_CONCERTS:
                raise ValueError("too many entries")
        path = event.get("rawPath")
        if path == "/extract":
            image = base64.b64decode(body["image"])
            hit = _cached(image)
            if hit:
                return _reply(200, {"concerts": json.loads(hit["concerts"]), "cached": True})
            concerts = read_poster(image)
            try:
                _store(image, concerts)
            except Exception:  # archiving is a bonus; never lose a good reading over it
                traceback.print_exc()
            return _reply(200, {"concerts": concerts})
        if path == "/check":
            image = base64.b64decode(body["image"])
            hit = _cached(image)
            if hit and hit.get("checked") and json.loads(hit.get("checked_for", "null")) == body["concerts"]:
                return _reply(200, {"concerts": json.loads(hit["checked"]), "cached": True})
            checked = check_poster(image, body["concerts"])
            if hit:
                _store_check(image, body["concerts"], checked)
            return _reply(200, {"concerts": checked})
        if path == "/prefs":
            return _reply(200, {"prefs": read_prefs(body["text"])})
        if path == "/explain":
            facts, _ = clean(body["schedule"][:40])
            keys = ("artist", "venue", "date", "start", "end", "assumed_end", "ragas")
            return _reply(200, {"text": explain_plan([{k: c[k] for k in keys} for c in facts])})
        result = plan(body["concerts"], body.get("prefs", {}))
        result["ics"] = to_ics(result["schedule"])
        return _reply(200, result)
    except (KeyError, ValueError, TypeError, AttributeError) as err:
        return _reply(400, {"error": str(err)})
    except Exception:  # Bedrock throttling, timeouts, access errors: logged to CloudWatch
        traceback.print_exc()
        return _reply(502, {"error": "the AI service did not answer in time; please try again"})
