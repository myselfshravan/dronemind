"""A stdlib HTTP stand-in for the Android bridge, on 127.0.0.1 in a thread.

It speaks the same contract as bridge-android/ (POST-only mutations, 405 on the
wrong method, /arm answers 200 or 503) and records every request, so tests can
assert exactly what the laptop sent. Knobs are plain attributes.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_POST_PATHS = {"/arm", "/disarm", "/command", "/takeoff", "/land", "/rth"}


class FakeBridge:
    def __init__(self) -> None:
        self.arm_succeeds = True
        self.armed = False
        self.telemetry: dict = {"timestamp": 0.0, "battery_pct": 80.0, "rel_altitude_m": 5.0}
        self.report_armed = True        # False = behave like an old bridge (no field)
        self.telemetry_down = False     # True = /telemetry answers 500
        self.requests: list[tuple[str, str, dict]] = []
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._thread = threading.Thread(
            target=self._server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
        )

    @property
    def url(self) -> str:
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def paths(self, method: str = "POST") -> list[str]:
        return [p for m, p, _ in self.requests if m == method]

    def commands(self) -> list[dict]:
        return [b for m, p, b in self.requests if m == "POST" and p == "/command"]

    def __enter__(self) -> "FakeBridge":
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()

    # -- contract -----------------------------------------------------------

    def _handle(self, method: str, path: str, body: dict) -> tuple[int, dict]:
        self.requests.append((method, path, body))
        if path == "/telemetry":
            if method != "GET":
                return 405, {"status": "method not allowed"}
            if self.telemetry_down:
                return 500, {"status": "down"}
            out = dict(self.telemetry)
            if self.report_armed:
                out["armed"] = self.armed
            return 200, out
        if path not in _POST_PATHS:
            return 404, {"status": "no such endpoint"}
        if method != "POST":
            return 405, {"status": "method not allowed"}
        if path == "/arm":
            if self.arm_succeeds:
                self.armed = True
                return 200, {"status": "armed", "armed": True}
            return 503, {"status": "arm failed: refused", "armed": False}
        if path in ("/disarm", "/rth"):
            self.armed = False
        return 200, {"status": "ok", "armed": self.armed}

    def _handler(self):
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def _serve(self, method: str) -> None:
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n else b""
                try:
                    body = json.loads(raw) if raw else {}
                except ValueError:
                    body = {}
                code, out = bridge._handle(method, self.path.rstrip("/") or "/", body)
                data = json.dumps(out).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:
                self._serve("GET")

            def do_POST(self) -> None:
                self._serve("POST")

            def log_message(self, *args) -> None:  # keep test output clean
                pass

        return Handler
