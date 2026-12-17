"""Local test server for the page: the real handler and planner, with the model calls replaced
by fixed answers. Usage: python tests/ui/fake_api.py .   (serves http://127.0.0.1:8765)"""
import json, sys
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

ROOT = Path(sys.argv[1])
sys.path.insert(0, str(ROOT / "backend"))
import app

POSTER = [
    {"artist": "Sample Artist A", "venue": "Example Hall", "date": "2026-12-20", "start": "10:00", "end": "12:00", "ragas": ["Kalyani"], "unclear": False},
    {"artist": "Sample Artist B", "venue": "Demo Sabha", "date": "2026-12-20", "start": "12:15", "end": "13:30", "ragas": [], "unclear": False},
    {"artist": "Sample Artist C", "venue": "Example Hall", "date": "2026-12-20", "start": "16:00", "end": "18:30", "ragas": ["Todi"], "unclear": False},
    {"artist": "Sample Artist D", "venue": "Demo Sabha", "date": "2026-12-20", "start": "17:00", "end": "19:00", "ragas": [], "unclear": False},
    {"artist": "Sample Artist E", "venue": "Example Hall", "date": "2026-12-21", "start": "18:00", "end": None, "ragas": [], "unclear": True},
]
POSTER2 = [
    {"artist": "Sample Artist F", "venue": "Third Hall", "date": "2026-12-20", "start": "19:15", "end": "21:00", "ragas": ["Todi"], "unclear": False},
    {"artist": "Sample Artist G", "venue": "Third Hall", "date": "2026-12-22", "start": "13:30", "end": "15:00", "ragas": [], "unclear": False},
]
STATE = {"calls": 0, "fail_next": False}
def fake_read(image):
    STATE["calls"] += 1
    if STATE["fail_next"]:
        STATE["fail_next"] = False
        raise TimeoutError("simulated Bedrock timeout")
    return [dict(c) for c in (POSTER if STATE["calls"] == 1 else POSTER2)]
app.read_poster = fake_read
app.read_prefs = lambda text: {"ragas": ["Todi"], "max_per_day": 3, "meal_from": "13:00", "meal_to": "14:00"}
app.check_poster = lambda image, found: found
app.explain_plan = lambda schedule: f"FAKE EXPLAINER: {len(schedule)} concerts."
app._store = lambda *a: None
app._cached = lambda image: None  # never touch real AWS
app._store_check = lambda *a: None

class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(ROOT / "frontend"), **k)
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/__reset":
            STATE.update(calls=0, fail_next=False)
            self.send_response(204); self.end_headers(); return
        if self.path == "/__fail":
            STATE["fail_next"] = True
            self.send_response(204); self.end_headers(); return
        if self.path in ("/", "/index.html"):
            body = (ROOT / "frontend/index.html").read_text().replace("PASTE_API_URL_HERE", "").encode()
            self.send_response(200); self.send_header("content-type", "text/html"); self.end_headers(); self.wfile.write(body)
        else: super().do_GET()
    def do_POST(self):
        raw = self.rfile.read(int(self.headers["content-length"])).decode()
        out = app.handler({"rawPath": self.path, "body": raw}, None)
        self.send_response(out["statusCode"]); self.send_header("content-type", "application/json"); self.end_headers()
        self.wfile.write(out["body"].encode())

HTTPServer(("127.0.0.1", 8765), H).serve_forever()
