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


def _matches(c, prefs):
    """(is a favourite artist, favourite ragas it features)."""
    artist = any(_norm(a) in _norm(c["artist"]) for a in prefs.get("artists", []) if _norm(a))
    wanted = [_norm(r) for r in prefs.get("ragas", []) if _norm(r)]
    ragas = [r for r in c.get("ragas") or [] if any(w in _norm(r) for w in wanted)]
    return artist, ragas


PIN_SCORE = 10_000  # more than every other concert in a day put together


def _prefs(raw):
    """Check and normalise preferences once. Bad values raise ValueError or TypeError (HTTP 400)."""
    if not isinstance(raw, dict):
        raise TypeError("prefs must be an object")
    p = dict(raw)
    p["travel_min"] = min(max(int(float(p.get("travel_min", DEFAULT_TRAVEL_MIN))), 0), 240)
    pairs = {}
    for pair in (p.get("travel") or [])[:100]:
        a, b = _norm(pair.get("a")), _norm(pair.get("b"))
        if a and b and a != b:
            pairs[frozenset((a, b))] = min(max(int(float(pair["min"])), 0), 240)
    p["_pairs"] = pairs
    limit = p.get("max_per_day")
    p["max_per_day"] = min(max(int(limit), 1), 20) if limit not in (None, "", 0) else None
    p["_pinned"] = {str(i) for i in (p.get("pinned") or [])[:150]}
    for key in ("from", "to", "meal_from", "meal_to"):
        if p.get(key):
            datetime.strptime(str(p[key]), "%H:%M")
    if bool(p.get("meal_from")) != bool(p.get("meal_to")):
        raise ValueError("a meal break needs both a start and an end")
    return p


def _pinned(c, prefs):
    return bool(prefs["_pinned"] & set(c.get("ids") or [c.get("id")]))


def _score(c, prefs):
    artist, ragas = _matches(c, prefs)
    return 1 + 10 * artist + 5 * bool(ragas) + PIN_SCORE * _pinned(c, prefs)


def _why(c, prefs):
    artist, ragas = _matches(c, prefs)
    reasons = ["you pinned it as a must-see"] if _pinned(c, prefs) else []
    if artist:
        reasons.append("one of your favourite artists")
    if ragas:
        reasons.append("features " + ", ".join(ragas))
    return reasons or ["fits your free time without a clash"]


def _is_free(c, prefs):
    day = c["date"]
    opens = _time(day, prefs.get("from") or "00:00")
    if opens > c["_start"]:
        return False
    return not prefs.get("to") or c["_end"] <= _time(day, prefs["to"])


def _hits_meal(c, prefs):
    if not prefs.get("meal_from"):
        return False
    meal_start, meal_end = _time(c["date"], prefs["meal_from"]), _time(c["date"], prefs["meal_to"])
    return c["_start"] < meal_end and meal_start < c["_end"]


def _eligible(c, prefs):
    return _pinned(c, prefs) or (_is_free(c, prefs) and not _hits_meal(c, prefs))


def _travel(a, b, prefs):
    va, vb = _norm(a["venue"]), _norm(b["venue"])
    if va == vb:
        return 0
    return prefs["_pairs"].get(frozenset((va, vb)), prefs["travel_min"])


def _reachable(a, b, prefs):
    """You can attend a, then get to b before it starts."""
    return a["_end"] + timedelta(minutes=_travel(a, b, prefs)) <= b["_start"]


def _dropped_reason(c, chosen, prefs):
    if not _eligible(c, prefs):
        return "outside your free hours" if not _is_free(c, prefs) else "overlaps your meal break"
    same_day = [o for o in chosen if o["date"] == c["date"]]
    for other in same_day:
        if not (_reachable(c, other, prefs) or _reachable(other, c, prefs)):
            what = f'{other["artist"]} at {other["venue"]} ({other["start"]}-{other["end"]})'
            overlap = c["_start"] < other["_end"] and other["_start"] < c["_end"]
            reason = ("clashes with " if overlap else "not enough travel time to or from ") + what
            if _pinned(c, prefs) and _pinned(other, prefs):
                reason += "; you pinned both"
            return reason
    if prefs["max_per_day"] and len(same_day) >= prefs["max_per_day"]:
        return f'you asked for at most {prefs["max_per_day"]} a day'
    return "did not fit the best plan"


def _best_day(items, prefs):
    """Best chain of concerts in one day with at most max_per_day items (longest path in a DAG)."""
    n = len(items)
    limit = min(prefs["max_per_day"] or n, n)
    scores = [_score(c, prefs) for c in items]
    best = [[None] * (limit + 1) for _ in items]  # best[i][k]: best chain of k concerts ending at i
    prev = [[None] * (limit + 1) for _ in items]
    for i in range(n):
        best[i][1] = scores[i]
        for j in range(i):
            if not _reachable(items[j], items[i], prefs):
                continue
            for k in range(2, min(j + 2, limit) + 1):
                if best[j][k - 1] is not None and (best[i][k] is None or best[j][k - 1] + scores[i] > best[i][k]):
                    best[i][k], prev[i][k] = best[j][k - 1] + scores[i], j
    top, end = None, None
    for i in range(n):
        for k in range(1, limit + 1):
            if best[i][k] is not None and (top is None or best[i][k] > top):
                top, end = best[i][k], (i, k)
    chain = []
    while end is not None:
        i, k = end
        chain.append(items[i])
        end = (prev[i][k], k - 1) if prev[i][k] is not None else None
    return list(reversed(chain))


def plan(concerts, prefs):
    """Highest-scoring set of concerts you can actually attend."""
    prefs = _prefs(prefs)
    usable, review = clean(concerts)
    days = {}
    for c in usable:
        if _eligible(c, prefs):
            days.setdefault(c["date"], []).append(c)

    schedule = []
    for date in sorted(days):
        schedule.extend(_best_day(sorted(days[date], key=lambda c: (c["_start"], c["_end"])), prefs))

    picked = []
    for n, c in enumerate(schedule):
        out = {**_public(c), "why": _why(c, prefs)}
        before = schedule[n - 1] if n else None
        if before and before["date"] == c["date"]:
            out["gap_before_min"] = int((c["_start"] - before["_end"]).total_seconds() // 60)
            out["venue_change"] = _norm(before["venue"]) != _norm(c["venue"])
        picked.append(out)
    taken = {id(c) for c in schedule}
    dropped = [{**_public(c), "reason": _dropped_reason(c, schedule, prefs)}
               for c in usable if id(c) not in taken]
    return {"schedule": picked, "dropped": dropped, "needs_review": review}
