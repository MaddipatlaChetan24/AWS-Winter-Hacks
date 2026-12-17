"""Clash-free concert planning. Plain code, no model calls."""
import re
from datetime import datetime, timedelta

DEFAULT_LENGTH_MIN = 120
DEFAULT_TRAVEL_MIN = 30


def _norm(text):
    return re.sub(r"[^\w\u0B80-\u0BFF]+", "", (text or "").lower())


def _time(date, clock):
    return datetime.strptime(f"{date} {clock}", "%Y-%m-%d %H:%M")


def _sanitize(raw):
    """Keep known fields only, as short strings, so one bad entry cannot break the plan."""
    c = {}
    for key in ("id", "artist", "venue", "date", "start", "end", "note"):
        value = raw.get(key)
        c[key] = str(value)[:200] if isinstance(value, (str, int)) and value != "" else None
    ragas = raw.get("ragas")
    c["ragas"] = [r[:80] for r in ragas if isinstance(r, str)][:20] if isinstance(ragas, list) else []
    c["unclear"], c["confirmed"] = bool(raw.get("unclear")), bool(raw.get("confirmed"))
    return c


def clean(concerts):
    """Split into (usable, needs_review). Nothing is guessed silently."""
    usable, review, slots = [], [], {}
    for raw in concerts:
        if not isinstance(raw, dict):
            continue
        c = _sanitize(raw)
        missing = [k for k in ("artist", "venue", "date", "start") if not c[k]]
        if missing:
            review.append({**c, "reason": "missing " + ", ".join(missing)})
            continue
        try:
            start = _time(c["date"], c["start"])
            end = _time(c["date"], c["end"]) if c["end"] else None
        except ValueError:
            review.append({**c, "reason": "unreadable date or time"})
            continue
        if c["unclear"] and not c["confirmed"]:
            review.append({**c, "reason": "poster was hard to read"})
            continue
        c["assumed_end"] = end is None
        if end is None:
            end = start + timedelta(minutes=DEFAULT_LENGTH_MIN)
        elif end <= start:
            end += timedelta(days=1)  # runs past midnight
            if end - start > timedelta(hours=6):
                review.append({**c, "reason": "ends before it starts"})
                continue
        c["date"], c["start"], c["end"] = f"{start:%Y-%m-%d}", f"{start:%H:%M}", f"{end:%H:%M}"
        c["_start"], c["_end"] = start, end
        slots.setdefault((c["date"], c["start"], _norm(c["venue"])), []).append(c)

    for group in slots.values():
        chosen = [c for c in group if c["confirmed"]] or group
        if len({_norm(c["artist"]) for c in chosen}) == 1:
            keep = chosen[0]
            same = [c for c in group if _norm(c["artist"]) == _norm(keep["artist"])]
            keep["ids"] = [c["id"] for c in same]
            usable.append(keep)
            rest, reason = [c for c in group if c not in same], "clashes with the one you confirmed"
        else:
            rest, reason = group, "two artists listed for the same slot"
        review.extend({**_public(c), "reason": reason} for c in rest)
    return usable, review


def _public(c):
    return {k: v for k, v in c.items() if not k.startswith("_")}


def _score(c, prefs):
    score = 1
    if any(_norm(a) in _norm(c["artist"]) for a in prefs.get("artists", []) if _norm(a)):
        score += 10
    ragas = _norm(" ".join(c.get("ragas") or []))
    if any(_norm(r) in ragas for r in prefs.get("ragas", []) if _norm(r)):
        score += 5
    return score


def _is_free(c, prefs):
    day = c["date"]
    opens = _time(day, prefs.get("from") or "00:00")
    if opens > c["_start"]:
        return False
    return not prefs.get("to") or c["_end"] <= _time(day, prefs["to"])


def _travel(a, b, prefs):
    if _norm(a["venue"]) == _norm(b["venue"]):
        return 0
    return min(max(int(prefs.get("travel_min", DEFAULT_TRAVEL_MIN)), 0), 240)

def plan(concerts, prefs):
    """Highest-scoring set of concerts you can actually attend (longest path in a DAG)."""
    usable, review = clean(concerts)
    days = {}
    for c in usable:
        if _is_free(c, prefs):
            days.setdefault(c["date"], []).append(c)

    schedule = []
    for date in sorted(days):
        items = sorted(days[date], key=lambda c: (c["_start"], c["_end"]))
        best, prev = [], []
        for i, c in enumerate(items):
            top, back = 0, None
            for j in range(i):
                ready = items[j]["_end"] + timedelta(minutes=_travel(items[j], c, prefs))
                if ready <= c["_start"] and best[j] > top:
                    top, back = best[j], j
            best.append(top + _score(c, prefs))
            prev.append(back)
        i, chain = max(range(len(items)), key=best.__getitem__), []
        while i is not None:
            chain.append(items[i])
            i = prev[i]
        schedule.extend(reversed(chain))
    return {"schedule": [_public(c) for c in schedule], "needs_review": review}
