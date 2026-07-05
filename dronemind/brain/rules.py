"""RuleBrain: the first taste of autonomy — deterministic control laws.

Ships one behavior, "keep the subject centered": a proportional yaw (+ gentle
forward/back to hold subject size) that drives the primary track to frame
center. It emits real motion intents, which Safety clamps before any controller
acts — so it is exercised end-to-end today against the SimController, and drops
straight onto VirtualStick in T2. Orbit/follow are future siblings of this.
"""

from __future__ import annotations

from dronemind.brain.base import Brain
from dronemind.config import BrainConfig
from dronemind.types import Decision, Intent, IntentType, WorldState

# Proportional gains (units: command per unit of normalized offset).
_YAW_GAIN = 60.0   # deg/s per unit horizontal offset
_VZ_GAIN = 1.5     # m/s per unit vertical offset


class RuleBrain(Brain):
    name = "rules"

    def __init__(self, cfg: BrainConfig) -> None:
        self._cfg = cfg

    def decide(self, world: WorldState) -> Decision:
        f = world.facts
        if not f.get("subject_present"):
            return Decision(intent=Intent(IntentType.HOVER, reason="no subject"))
        if f.get("subject_centered"):
            return Decision(intent=Intent(IntentType.HOLD, reason="subject centered"))

        dx, dy = f.get("subject_offset", (0.0, 0.0))  # type: ignore[misc]
        # +dx means subject is right of center -> yaw right (positive) to catch it.
        # +dy means subject is below center -> descend (negative vz) to frame it.
        yaw_rate = _YAW_GAIN * dx
        vz = -_VZ_GAIN * dy
        return Decision(
            intent=Intent(
                IntentType.MOVE,
                params={"vx": 0.0, "vy": 0.0, "vz": vz, "yaw_rate": yaw_rate},
                reason=f"center {f.get('subject_label', 'subject')}",
            )
        )
