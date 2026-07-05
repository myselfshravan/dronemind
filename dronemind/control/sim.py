"""SimController: a virtual drone that integrates intents into motion.

Lets the full autonomy loop (RuleBrain -> Safety -> Controller) run and be
tested with zero hardware — position, heading, altitude, and battery evolve
from the commanded velocities. It reports telemetry back as a DroneState, so
the world model and safety checks see a realistic signal.
"""

from __future__ import annotations

import math

from dronemind.config import SafetyConfig
from dronemind.control.base import Controller
from dronemind.control.safety import Safety
from dronemind.types import DroneState, Intent, IntentType, WorldState

_BATTERY_DRAIN_PCT_PER_S = 0.2


class SimController(Controller):
    name = "sim"

    def __init__(self, safety_cfg: SafetyConfig) -> None:
        self._safety = Safety(safety_cfg)
        self._armed = False
        self._t: float | None = None
        # local ENU-ish frame (metres), heading in degrees (0 = +x/"north")
        self._x = 0.0
        self._y = 0.0
        self._alt = 0.0
        self._heading = 0.0
        self._battery = 100.0
        self._speed = 0.0
        self.last_violations: list[str] = []

    def arm(self) -> None:
        self._armed = True

    def disarm(self) -> None:
        self._armed = False

    def execute(self, intent: Intent, world: WorldState) -> None:
        now = world.timestamp
        dt = 0.0 if self._t is None else max(0.0, now - self._t)
        self._t = now
        self._battery = max(0.0, self._battery - _BATTERY_DRAIN_PCT_PER_S * dt)

        result = self._safety.review(intent, self.state(), armed=self._armed)
        self.last_violations = result.violations
        eff = result.intent
        self._speed = 0.0

        if eff.type == IntentType.MOVE and dt > 0:
            p = eff.params
            yaw_rate = p.get("yaw_rate", 0.0)
            self._heading = (self._heading + yaw_rate * dt) % 360.0
            vx, vy, vz = p.get("vx", 0.0), p.get("vy", 0.0), p.get("vz", 0.0)
            # rotate body velocity into the world frame by current heading
            rad = math.radians(self._heading)
            self._x += (vx * math.cos(rad) - vy * math.sin(rad)) * dt
            self._y += (vx * math.sin(rad) + vy * math.cos(rad)) * dt
            self._alt = max(0.0, self._alt + vz * dt)
            self._speed = math.hypot(vx, vy)
        elif eff.type == IntentType.YAW and dt > 0:
            self._heading = (self._heading + eff.params.get("yaw_rate", 0.0) * dt) % 360.0
        elif eff.type == IntentType.RTH and dt > 0:
            # crude homing: ease position + altitude toward zero
            self._x *= max(0.0, 1.0 - dt)
            self._y *= max(0.0, 1.0 - dt)
            self._alt = max(0.0, self._alt - 1.0 * dt)

    def state(self) -> DroneState:
        return DroneState(
            timestamp=self._t or 0.0,
            rel_altitude_m=self._alt,
            speed_mps=self._speed,
            heading_deg=self._heading,
            battery_pct=self._battery,
        )

    @property
    def position(self) -> tuple[float, float, float]:
        return self._x, self._y, self._alt
