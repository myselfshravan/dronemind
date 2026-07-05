"""Brain seam: WorldState in, Decision (guidance + control intent) out.

Advisory brains emit guidance and a NONE/HOLD intent. Autonomy brains (rules,
llm_planner) emit motion intents — which then pass through Safety before any
real controller sees them. Same interface either way.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from dronemind.types import Decision, Guidance, Severity, WorldState


class Brain(ABC):
    name: str = "brain"

    @abstractmethod
    def decide(self, world: WorldState) -> Decision:
        ...


class Cooldown:
    """Rate-limits repeated messages by tag, using the world clock (not wall
    time) so it behaves identically on recorded and live feeds."""

    def __init__(self, seconds: float) -> None:
        self._seconds = seconds
        self._last: dict[str, float] = {}

    def ready(self, tag: str, now: float) -> bool:
        last = self._last.get(tag)
        if last is None or now - last >= self._seconds:
            self._last[tag] = now
            return True
        return False


def guidance(message: str, severity: Severity, *tags: str) -> Guidance:
    return Guidance(message=message, severity=severity, tags=tags)
