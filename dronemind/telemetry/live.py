"""LiveTelemetry: drone state straight off the MSDK bridge (T2 drop-in).

Shape: poll (or subscribe to) the bridge's /telemetry endpoint and return the
latest DroneState. Unbuilt in T1 — in autonomous mode the VirtualStickController
already pulls telemetry itself; this exists for advisory/live overlay use of
real telemetry once the bridge is running.
"""

from __future__ import annotations

from dronemind.telemetry.base import TelemetrySource
from dronemind.types import DroneState


class LiveTelemetry(TelemetrySource):
    def __init__(self, bridge_url: str) -> None:
        self._bridge_url = bridge_url

    def at(self, timestamp: float) -> DroneState | None:  # pragma: no cover - stub
        raise NotImplementedError(
            "LiveTelemetry is a T2 drop-in: GET {bridge}/telemetry -> DroneState."
        )
