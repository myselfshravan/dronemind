"""FollowBrain: lock onto a subject and follow it (ActiveTrack-style).

Selects a target (by class, default "person"), then commands three axes to hold
the framing:
  - yaw   -> keep the subject horizontally centered
  - vz    -> keep it vertically centered
  - vx    -> move forward/back so it stays the same SIZE in frame (i.e. distance)

Emits real motion intents; Safety (Python + on-device) clamps everything. Marks
the locked target in world.facts so the HUD can highlight it.
"""

from __future__ import annotations

from dronemind.brain.base import Brain, Cooldown, guidance
from dronemind.config import BrainConfig
from dronemind.types import Decision, Intent, IntentType, Severity, Track, WorldState

_YAW_GAIN = 55.0    # deg/s per unit horizontal offset (offset in [-0.5, 0.5])
_VZ_GAIN = 1.2      # m/s per unit vertical offset
_DIST_GAIN = 4.0    # m/s per unit fill error (how far the subject size is from target)


class FollowBrain(Brain):
    name = "follow"

    def __init__(self, cfg: BrainConfig) -> None:
        self._cfg = cfg
        self._cd = Cooldown(cfg.cooldown_s)

    def decide(self, world: WorldState) -> Decision:
        target = self._select(world)
        world.facts["target_track_id"] = target.track_id if target else None

        if target is None:
            what = self._cfg.track_class
            msg = [guidance(f"searching for {what}…", Severity.INFO, "search")] \
                if self._cd.ready("search", world.timestamp) else []
            return Decision(guidance=msg, intent=Intent(IntentType.HOVER, reason="no target"))

        ncx, ncy = target.bbox.normalized_center(world.frame_width, world.frame_height)
        dx, dy = ncx - 0.5, ncy - 0.5
        fill = target.bbox.height / world.frame_height
        dist_err = self._cfg.follow_fill - fill   # +ve => subject too small/far => move forward

        dz = self._cfg.follow_deadzone
        centered = abs(dx) <= dz and abs(dy) <= dz and abs(dist_err) <= dz
        note = f"following {target.label} #{target.track_id}"
        msg = [guidance(note, Severity.TIP, "follow")] if self._cd.ready("follow", world.timestamp) else []

        if centered:
            return Decision(guidance=msg, intent=Intent(IntentType.HOLD, reason="locked on target"))

        intent = Intent(
            IntentType.MOVE,
            params={
                "vx": _DIST_GAIN * dist_err,   # forward/back to hold distance
                "vy": 0.0,
                "vz": -_VZ_GAIN * dy,          # subject low in frame -> descend
                "yaw_rate": _YAW_GAIN * dx,    # subject right -> yaw right
            },
            reason=note,
        )
        return Decision(guidance=msg, intent=intent)

    def _select(self, world: WorldState) -> Track | None:
        """Most prominent track matching the target class (longest-lived, largest)."""
        want = self._cfg.track_class.lower()
        candidates = [
            t for t in world.tracks
            if want in ("", "any") or t.label.lower() == want
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda t: (t.hits, t.bbox.area))
