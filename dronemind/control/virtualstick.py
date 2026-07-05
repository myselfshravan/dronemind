"""VirtualStickController: commands a real Mini 3 via the Android MSDK bridge.

The bridge (see bridge-android/) is a thin Kotlin app that connects to the drone
over MSDK V5 Virtual Stick and exposes a tiny local HTTP contract:

    POST /command   {type, vx, vy, vz, yaw_rate}   -> apply for one tick
    POST /arm       {}                              -> enable motion
    POST /rth       {}                              -> return to home / abort
    GET  /telemetry                                 -> current DroneState json

We keep Safety on THIS side too (defence in depth — the bridge enforces its own
on-device rails independently). Uses stdlib urllib so the base install needs no
HTTP dependency. Real flight is T2: until the bridge runs, calls simply fail to
connect, which is the safe default.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from dronemind.config import ControlConfig
from dronemind.control.base import Controller
from dronemind.control.safety import Safety
from dronemind.types import DroneState, Intent, IntentType, WorldState


class VirtualStickController(Controller):
    name = "virtualstick"

    def __init__(self, cfg: ControlConfig) -> None:
        self._base = cfg.bridge_url.rstrip("/")
        self._safety = Safety(cfg.safety)
        self._armed = False
        self._last: DroneState | None = None
        self.last_violations: list[str] = []

    def arm(self) -> None:
        self._post("/arm", {})
        self._armed = True

    def disarm(self) -> None:
        self._post("/rth", {})
        self._armed = False

    def execute(self, intent: Intent, world: WorldState) -> None:
        self._refresh_telemetry()
        result = self._safety.review(intent, self._last, armed=self._armed)
        self.last_violations = result.violations
        eff = result.intent
        if eff.type == IntentType.RTH:
            self._post("/rth", {})
            return
        self._post("/command", {"type": eff.type.value, **eff.params})

    def state(self) -> DroneState | None:
        return self._last

    # -- transport ----------------------------------------------------------

    def _refresh_telemetry(self) -> None:
        data = self._get("/telemetry")
        if data:
            self._last = DroneState(timestamp=data.get("timestamp", 0.0), **{
                k: data[k] for k in (
                    "latitude", "longitude", "rel_altitude_m", "abs_altitude_m",
                    "speed_mps", "heading_deg", "battery_pct",
                ) if k in data
            })

    def _post(self, path: str, body: dict) -> None:
        req = urllib.request.Request(
            self._base + path,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urllib.request.urlopen(req, timeout=0.5).read()
        except (urllib.error.URLError, OSError) as e:  # pragma: no cover - needs bridge
            print(f"[virtualstick] bridge unreachable ({path}): {e}")

    def _get(self, path: str) -> dict | None:
        try:
            with urllib.request.urlopen(self._base + path, timeout=0.5) as r:
                return json.loads(r.read())
        except (urllib.error.URLError, OSError, json.JSONDecodeError):  # pragma: no cover
            return None
