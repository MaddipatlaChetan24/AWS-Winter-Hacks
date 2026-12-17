import base64
import json
import os
import time
import traceback
import uuid

from agents import check_poster, explain_plan, read_poster, read_prefs
from calendar_ics import to_ics
from planner import clean, plan


def _reply(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json"},
            "body": json.dumps(body)}


def _store(image, concerts):
    import boto3

    key = f"posters/{uuid.uuid4()}.jpg"
    boto3.client("s3").put_object(Bucket=os.environ["BUCKET"], Key=key, Body=image)
    boto3.resource("dynamodb").Table(os.environ["TABLE"]).put_item(Item={
        "id": key, "concerts": json.dumps(concerts), "created": int(time.time())})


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
            concerts = read_poster(image)
            try:
                _store(image, concerts)
            except Exception:  # archiving is a bonus; never lose a good reading over it
                traceback.print_exc()
            return _reply(200, {"concerts": concerts})
        if path == "/check":
            image = base64.b64decode(body["image"])
            return _reply(200, {"concerts": check_poster(image, body["concerts"])})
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
