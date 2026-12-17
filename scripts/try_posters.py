"""Send each poster in a folder to the deployed API once; record time, entries and accuracy.

    python scripts/try_posters.py https://xxxx.execute-api.ap-south-1.amazonaws.com test-posters

Posters already in <folder>/results.json are skipped (use --again to redo them), so each
poster costs Bedrock calls only once. For accuracy, put the true list for poster.jpg in
poster.expected.json: [{"artist":..., "venue":..., "date":"YYYY-MM-DD", "start":"HH:MM", "end":...}].
Results stay in the folder, which git ignores.
"""
import argparse
import base64
import io
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

SLOW_S = 25  # API Gateway gives up at 30 s
FIELDS = ("artist", "venue", "date", "start", "end")


def shrink(path):
    """Same as the web page: longest side at most 2000 px, JPEG quality 85."""
    img = Image.open(path).convert("RGB")
    img.thumbnail((2000, 2000))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85)
    return base64.b64encode(out.getvalue()).decode()


def post(api, route, body):
    req = urllib.request.Request(api.rstrip("/") + route, json.dumps(body).encode(),
                                 {"content-type": "application/json"})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, json.loads(r.read()), time.perf_counter() - start
    except urllib.error.HTTPError as err:
        try:
            data = json.loads(err.read())
        except ValueError:
            data = {}
        return err.code, data, time.perf_counter() - start


def norm(value):
    return re.sub(r"[^\w\u0B80-\u0BFF]+", "", str(value or "").lower())


def accuracy(found, expected):
    """Match entries by date and start time, then compare every field."""
    left = list(found)
    matched, fields_ok = 0, 0
    for want in expected:
        hit = next((f for f in left if f.get("date") == want.get("date")
                    and norm(f.get("start")).lstrip("0") == norm(want.get("start")).lstrip("0")), None)
        if hit:
            left.remove(hit)
            matched += 1
            fields_ok += sum(norm(hit.get(k)) == norm(want.get(k)) for k in FIELDS)
    return {"expected": len(expected), "matched": matched, "extra": len(left),
            "fields_correct_pct": round(100 * fields_ok / (len(expected) * len(FIELDS)), 1) if expected else None}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("api")
    ap.add_argument("folder", nargs="?", default="test-posters")
    ap.add_argument("--again", action="store_true", help="redo posters already in results.json")
    ap.add_argument("--yes", action="store_true", help="do not ask before calling the API")
    args = ap.parse_args()

    folder = Path(args.folder)
    results_file = folder / "results.json"
    results = json.loads(results_file.read_text()) if results_file.exists() else {}
    posters = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"))
    todo = [p for p in posters if args.again or results.get(p.name, {}).get("status") != "ok"]
    if not todo:
        print("Nothing new to send.")
    elif not args.yes:
        answer = input(f"{len(todo)} poster(s) to send: up to {2 * len(todo)} Bedrock calls. Continue? [y/N] ")
        if answer.strip().lower() != "y":
            sys.exit("Stopped; nothing was sent.")

    for path in todo:
        image = shrink(path)
        row = {"status": "failed"}
        code, data, row["extract_s"] = post(args.api, "/extract", {"image": image})
        if code == 200:
            found = data["concerts"]
            row["cached"] = bool(data.get("cached"))
            code, checked, row["check_s"] = post(args.api, "/check", {"image": image, "concerts": found})
            row.update(status="ok", concerts=checked["concerts"] if code == 200 else found,
                       check_ok=code == 200, found=len(found))
            row["flagged"] = sum(bool(c.get("unclear")) for c in row["concerts"])
        else:
            row["error"] = f"{code}: {data.get('error') or data.get('message')}"
        expected = path.with_suffix(".expected.json")
        if row["status"] == "ok" and expected.exists():
            row["accuracy"] = accuracy(row["concerts"], json.loads(expected.read_text()))
        results[path.name] = row
        results_file.write_text(json.dumps(results, indent=2, ensure_ascii=False))
        print(f"{path.name}: {row['status']}")

    lines = ["| Poster | Status | Read s | Check s | Found | Flagged | Matched / expected | Fields correct |",
             "|---|---|---|---|---|---|---|---|"]
    for name, r in sorted(results.items()):
        acc = r.get("accuracy") or {}
        slow = any(r.get(k, 0) >= SLOW_S for k in ("extract_s", "check_s"))
        lines.append(f"| {name} | {r['status']}{' SLOW' if slow else ''}{' (cached)' if r.get('cached') else ''}"
                     f" | {r.get('extract_s', 0):.1f} | {r.get('check_s', 0):.1f} | {r.get('found', '-')}"
                     f" | {r.get('flagged', '-')} | {acc.get('matched', '-')} / {acc.get('expected', '-')}"
                     f" | {acc.get('fields_correct_pct', '-')}{'%' if acc else ''} |"
                     + (f" {r['error']}" if r.get("error") else ""))
    (folder / "results.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
