"""LiveTelemetry: drone state straight off the MSDK bridge.

`drone_state_from_json` is the one place the bridge's /telemetry JSON is turned
into a DroneState. Both this class (advisory overlay of real telemetry) and the
VirtualStickController (autonomy) use it, so the contract is parsed once.

Bridge-only fields that are not drone state (`armed`, `telemetry_age_s`,
`home_set`) are read by the controller straight from the JSON.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from dronemind.telemetry.base import TelemetrySource
from dronemind.types import DroneState

_FLOAT_FIELDS = (
    "latitude",
    "longitude",
    "rel_altitude_m",
    "abs_altitude_m",
    "speed_mps",
    "heading_deg",
    "battery_pct",
    "dist_from_home_m",
)


def drone_state_from_json(data: dict) -> DroneState:
    """Parse a bridge /telemetry body. Missing or null fields stay None, so an
    older bridge that omits the newer fields still parses."""
    values: dict[str, float] = {}
    for key in _FLOAT_FIELDS:
        v = data.get(key)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            values[key] = float(v)
    ts = data.get("timestamp", 0.0)
    return DroneState(timestamp=float(ts) if isinstance(ts, (int, float)) else 0.0, **values)


def fetch_json(url: str, timeout: float = 0.5) -> dict | None:
    """GET a JSON object, or None on any network or parse failure."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            data = json.loads(r.read())
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


class LiveTelemetry(TelemetrySource):
    """Polls GET {bridge}/telemetry on each `at()` call. Returns None when the
    bridge does not answer, so the HUD never shows stale numbers as live."""

    def __init__(self, bridge_url: str, *, timeout: float = 0.5) -> None:
        self._url = bridge_url.rstrip("/") + "/telemetry"
        self._timeout = timeout

    def at(self, timestamp: float) -> DroneState | None:
        data = fetch_json(self._url, self._timeout)
        return drone_state_from_json(data) if data is not None else None
