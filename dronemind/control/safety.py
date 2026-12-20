"""Safety: the hard envelope around any real motion command.

Non-motion intents (NONE/HOLD/HOVER/RTH) pass through untouched. Motion intents
(MOVE/YAW/ORBIT) are gated: must be armed, must respect altitude / battery /
distance limits, and are clamped to max speed + yaw rate. A blocked or unsafe
command is downgraded — to HOVER when merely disallowed, to RTH when the
situation is unsafe (low battery, lost link). This object is deliberately dumb,
deterministic, and unit-tested — it is the last line of defence.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from dronemind.config import SafetyConfig
from dronemind.types import DroneState, Intent, IntentType

_MOTION = {IntentType.MOVE, IntentType.YAW, IntentType.ORBIT}


@dataclass(slots=True)
class SafetyResult:
    intent: Intent
    violations: list[str] = field(default_factory=list)

    @property
    def modified(self) -> bool:
        return bool(self.violations)


class Safety:
    def __init__(self, cfg: SafetyConfig) -> None:
        self._cfg = cfg

    def review(
        self,
        intent: Intent,
        drone: DroneState | None,
        *,
        armed: bool,
        link_age_s: float | None = None,
    ) -> SafetyResult:
        """`link_age_s` is how old the newest telemetry is. None means the
        caller has no link to measure (sim), so the check is skipped."""
        if intent.type not in _MOTION:
            return SafetyResult(intent)

        violations: list[str] = []
        c = self._cfg

        # Unsafe situation -> abort to RTH, ignore the requested motion entirely.
        if drone is not None:
            if drone.battery_pct is not None and drone.battery_pct < c.min_battery_pct:
                return SafetyResult(
                    Intent(IntentType.RTH, reason="battery below minimum"),
                    [f"battery {drone.battery_pct:.0f}% < {c.min_battery_pct:.0f}%"],
                )
        if link_age_s is not None and link_age_s > c.link_timeout_s:
            return SafetyResult(
                Intent(IntentType.RTH, reason="link stale"),
                [f"telemetry {link_age_s:.1f}s old > {c.link_timeout_s:.1f}s"],
            )
        if (
            drone is not None
            and drone.dist_from_home_m is not None
            and drone.dist_from_home_m > c.max_distance_m
        ):
            return SafetyResult(
                Intent(IntentType.RTH, reason="too far from home"),
                [f"{drone.dist_from_home_m:.0f} m from home > {c.max_distance_m:.0f} m"],
            )

        # Disallowed (but not dangerous) -> hover in place.
        if c.require_arm and not armed:
            return SafetyResult(
                Intent(IntentType.HOVER, reason="not armed"), ["not armed"]
            )

        p = dict(intent.params)
        for axis in ("vx", "vy", "vz"):
            if axis in p:
                clamped = _clamp(p[axis], c.max_speed_mps)
                if clamped != p[axis]:
                    violations.append(f"{axis} clamped to +/-{c.max_speed_mps}")
                p[axis] = clamped
        if "yaw_rate" in p:
            clamped = _clamp(p["yaw_rate"], c.max_yaw_rate_dps)
            if clamped != p["yaw_rate"]:
                violations.append(f"yaw_rate clamped to +/-{c.max_yaw_rate_dps}")
            p["yaw_rate"] = clamped

        # Altitude ceiling: forbid further climb (vz>0 is up in body frame here).
        if drone is not None and drone.rel_altitude_m is not None:
            if drone.rel_altitude_m >= c.max_altitude_m and p.get("vz", 0.0) > 0:
                p["vz"] = 0.0
                violations.append(f"altitude ceiling {c.max_altitude_m} m")

        return SafetyResult(
            Intent(intent.type, params=p, reason=intent.reason), violations
        )


def _clamp(v: float, limit: float) -> float:
    return max(-limit, min(limit, v))
