"""Controller seam: turn an Intent into drone action (or not).

AdvisoryController does nothing (the human flies). SimController integrates a
virtual drone so the autonomy loop can be watched safely. VirtualStickController
commands a real Mini 3 via the Android MSDK bridge (T2). Real controllers run
every motion intent through Safety first.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from dronemind.types import DroneState, Intent, WorldState


class Controller(ABC):
    name: str = "controller"

    @abstractmethod
    def execute(self, intent: Intent, world: WorldState) -> None:
        """Act on an intent for this tick."""

    def arm(self) -> None:
        """Enable motion. No-op for controllers that never move."""

    def disarm(self) -> None:
        ...

    def state(self) -> DroneState | None:
        """Latest known drone telemetry, if this controller has any."""
        return None

    def close(self) -> None:  # pragma: no cover - trivial default
        ...
