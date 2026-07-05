"""Telemetry seam: drone state at a given moment.

Offline it comes from the SRT sidecar next to a recorded clip; live it comes
from the MSDK bridge (T2). Either way the pipeline just asks `at(timestamp)`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from dronemind.types import DroneState


class TelemetrySource(ABC):
    @abstractmethod
    def at(self, timestamp: float) -> DroneState | None:
        """Best drone state at/just-before `timestamp` (source-relative seconds)."""

    def close(self) -> None:  # pragma: no cover - trivial default
        ...
