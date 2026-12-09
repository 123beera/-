"""A small local server: the dashboard plus a live backend for trying triggers.

Standard library only. It binds to 127.0.0.1 and keeps everything in memory.
"""

from __future__ import annotations

import json
import mimetypes
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .events import (
    ANNUAL_PLANNING, BIRTH_REGISTERED, DIAGNOSIS_RECORDED, NURSERY_REGISTERED, SCHOOL_REGISTERED,
    TRIGGERS, Event,
)
from .scenario import play_scenario, profile_card
from .synthetic import FORECAST_TARGET

WEB = Path(__file__).resolve().parent.parent / "web"
MAX_BODY = 16_384


class Sandbox:
    """The system as the scenario left it, open to further triggers."""

    def __init__(self, summarizer=None):
        self.summarizer = summarizer
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> dict:
        self.system, self.snapshot = play_scenario(self.summarizer)
        self.today = date.fromisoformat(self.snapshot["meta"]["as_of"])
        return self.snapshot

    def children(self) -> list[dict]:
        pilot = sorted(c for c in self.system.profiles if c.startswith("CH"))
        return [profile_card(self.system.get(c), self.today) for c in pilot]

    def trigger(self, request: dict) -> dict:
        kind = request.get("type")
        if kind not in TRIGGERS:
            raise ValueError(f"unknown trigger: {kind!r}")
        self.today += timedelta(days=1)
        self.system.review(self.today)
        consent = bool(request.get("guardian_consent"))
        child_id = request.get("child_id")
        if kind == BIRTH_REGISTERED:
            taken = [int(c[2:]) for c in self.system.profiles if c.startswith("CH")]
            payload = {"child_id": f"CH{max(taken) + 1:03d}", "dob": self.today - timedelta(days=2),
                       "nationality": request.get("nationality", "emirati"),
                       "residency": request.get("residency", "sharjah_city")}
        elif kind == DIAGNOSIS_RECORDED:
            payload = {"child_id": child_id, "condition": request.get("condition"),
                       "status": request.get("status", "approved"),
                       "guardian_consent": ["schs"] if consent else []}
        elif kind in (NURSERY_REGISTERED, SCHOOL_REGISTERED):
            payload = {"child_id": child_id, "start_date": request.get("start_date") or date(2027, 8, 30),
                       "guardian_consent": consent}
        else:
            payload = {"target_date": request.get("target_date") or FORECAST_TARGET}
        result = self.system.dispatch(Event(kind, self.today, payload, TRIGGERS[kind]["source"]))
        return {
            "step": {"date": self.today.isoformat(), "trigger": {"type": kind, **TRIGGERS[kind]},
                     "actions": result["actions"], "notifications": result["notifications"]},
            "children": self.children(),
            "forecast": self.system.forecasts[-1] if kind == ANNUAL_PLANNING else None,
        }


def make_handler(sandbox: Sandbox):
    class Handler(BaseHTTPRequestHandler):
        def _json(self, body, status=200):
            data = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/api/scenario":
                with sandbox.lock:
                    return self._json(sandbox.reset())
            target = (WEB / ("index.html" if path == "/" else path.lstrip("/"))).resolve()
            if WEB not in target.parents or not target.is_file():
                return self.send_error(404)
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            if self.path != "/api/trigger":
                return self.send_error(404)
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                return self._json({"error": "request too large"}, 413)
            try:
                request = json.loads(self.rfile.read(length) or b"{}")
                with sandbox.lock:
                    return self._json(sandbox.trigger(request))
            except (ValueError, KeyError, TypeError) as exc:
                return self._json({"error": str(exc)}, 400)

        def log_message(self, *args):
            pass

    return Handler


def serve(port: int = 8360, summarizer=None) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(Sandbox(summarizer)))
    print(f"Ishraqa (Sharjah Child 360) is running at http://127.0.0.1:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
