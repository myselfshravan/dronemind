"""VirtualStickController: commands a real Mini 3 via the Android MSDK bridge.

The bridge (see bridge-android/) is a thin Kotlin app that connects to the drone
over MSDK V5 Virtual Stick and exposes a tiny local HTTP contract:

    POST /command   {type, vx, vy, vz, yaw_rate}   -> apply for one tick
    POST /arm       {}                              -> enable virtual stick; 200 only if it worked
    POST /disarm    {}                              -> hand control back to the pilot's RC
    POST /rth       {}                              -> return to home / abort
    GET  /telemetry                                 -> DroneState json + armed, telemetry_age_s

We keep Safety on THIS side too (defence in depth, the bridge enforces its own
on-device rails independently). Uses stdlib urllib so the base install needs no
HTTP dependency. If the bridge is down, calls fail, the laptop stays or falls
back to disarmed, and the bridge's own deadman hovers and then RTHs.

Armed is only believed when the bridge says so. The effective state each tick is
"we armed it" AND "the bridge still reports armed", so a pilot stick override
(which drops virtual stick on the aircraft) stops all laptop motion at once.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable

from dronemind.config import ControlConfig
from dronemind.control.base import Controller
from dronemind.control.safety import Safety
from dronemind.telemetry.live import drone_state_from_json, fetch_json
from dronemind.types import DroneState, Intent, IntentType, WorldState

_TICK_TIMEOUT_S = 0.5
# The bridge waits up to 3 s for the aircraft to confirm virtual stick.
_ARM_TIMEOUT_S = 4.0
_GROUND_ALT_M = 0.5


class VirtualStickController(Controller):
    name = "virtualstick"

    def __init__(
        self, cfg: ControlConfig, *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._base = cfg.bridge_url.rstrip("/")
        self._safety = Safety(cfg.safety)
        self._clock = clock
        self._armed = False                     # we asked, and the bridge confirmed
        self._armed_at: float | None = None
        self._bridge_armed: bool | None = None  # None = old bridge, field absent
        self._bridge_age_s: float | None = None
        self._last_ok: float | None = None      # laptop clock of last good /telemetry
        self._last: DroneState | None = None
        self.last_violations: list[str] = []

    # -- lifecycle ----------------------------------------------------------

    def arm(self) -> None:
        body = self._post("/arm", {}, timeout=_ARM_TIMEOUT_S)
        if body is not None and body.get("armed") is True:
            self._armed = True
            self._armed_at = self._clock()
            self._bridge_armed = True
        else:
            self._armed = False
            status = body.get("status") if body else "no answer"
            print(f"[virtualstick] arm refused or unreachable ({status}); staying disarmed")

    def disarm(self) -> None:
        """Hand control back to the pilot. The aircraft hovers under the RC."""
        self._post("/disarm", {})
        self._armed = False

    def close(self) -> None:
        # Always, even if we think we are disarmed: an /arm that timed out here
        # may still have succeeded on the phone.
        self.disarm()

    @property
    def armed(self) -> bool:
        return self._armed and self._bridge_armed is not False

    # -- one tick -----------------------------------------------------------

    def execute(self, intent: Intent, world: WorldState) -> None:
        self._refresh_telemetry()
        result = self._safety.review(
            intent, self._last, armed=self.armed, link_age_s=self._link_age()
        )
        self.last_violations = result.violations
        eff = result.intent
        if eff.type == IntentType.RTH:
            print(f"[virtualstick] RTH: {'; '.join(result.violations) or eff.reason}")
            self._post("/rth", {})
            self._armed = False   # the bridge drops virtual stick on RTH too
            return
        body = self._post("/command", {"type": eff.type.value, **eff.params})
        if body is not None and isinstance(body.get("armed"), bool):
            self._bridge_armed = body["armed"]

    def state(self) -> DroneState | None:
        return self._last

    def _link_age(self) -> float | None:
        """Seconds since the newest telemetry, the worse of the laptop's view
        (time since a good GET) and the phone's view (age of the newest DJI
        key update). Only measured while armed: a grounded, disarmed drone
        with a flaky link is not an emergency."""
        if not self._armed:
            return None
        since = self._last_ok if self._last_ok is not None else self._armed_at
        local = self._clock() - since if since is not None else 0.0
        # MSDK key listeners may only fire on change, so a drone sitting armed on
        # the ground can look "stale" on the phone while the link is fine. The
        # phone-side age only counts once airborne (or when altitude is unknown).
        alt = self._last.rel_altitude_m if self._last is not None else None
        on_ground = alt is not None and alt < _GROUND_ALT_M
        bridge = 0.0 if on_ground else (self._bridge_age_s or 0.0)
        return max(local, bridge)

    # -- transport ----------------------------------------------------------

    def _refresh_telemetry(self) -> None:
        data = fetch_json(self._base + "/telemetry", _TICK_TIMEOUT_S)
        if data is None:
            return
        self._last = drone_state_from_json(data)
        self._last_ok = self._clock()
        armed = data.get("armed")
        self._bridge_armed = armed if isinstance(armed, bool) else None
        age = data.get("telemetry_age_s")
        self._bridge_age_s = float(age) if isinstance(age, (int, float)) else None

    def _post(self, path: str, body: dict, *, timeout: float = _TICK_TIMEOUT_S) -> dict | None:
        """POST JSON. Returns the parsed body on 2xx, else None (logged)."""
        req = urllib.request.Request(
            self._base + path,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            print(f"[virtualstick] bridge said {e.code} ({path}): {_safe_body(e)}")
            return None
        except (urllib.error.URLError, OSError) as e:
            print(f"[virtualstick] bridge unreachable ({path}): {e}")
            return None
        try:
            parsed = json.loads(raw) if raw else {}
        except ValueError:
            return {}
        return parsed if isinstance(parsed, dict) else {}


def _safe_body(e: urllib.error.HTTPError) -> str:
    try:
        return e.read().decode(errors="replace")[:200]
    except OSError:
        return ""
