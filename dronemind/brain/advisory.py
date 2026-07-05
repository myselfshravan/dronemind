"""AdvisoryBrain: the live co-pilot. Watches the world and coaches the human
pilot — it never touches control (intent stays NONE).

Turns the world model's derived facts into short, spoken-friendly guidance:
new subjects entering, the subject drifting or about to leave frame, good
framing to hold, and the occasional VLM scene note.
"""

from __future__ import annotations

from dronemind.brain.base import Brain, Cooldown, guidance
from dronemind.config import BrainConfig
from dronemind.types import Decision, Severity, WorldState


class AdvisoryBrain(Brain):
    name = "advisory"

    def __init__(self, cfg: BrainConfig) -> None:
        self._cd = Cooldown(cfg.cooldown_s)

    def decide(self, world: WorldState) -> Decision:
        now = world.timestamp
        out: list = []
        f = world.facts

        # A new tracked object entered the frame.
        for label in f.get("new_labels", []) or []:
            if self._cd.ready(f"new:{label}", now):
                out.append(
                    guidance(f"{label} entered the frame", Severity.INFO, "new_object")
                )

        if f.get("subject_present"):
            label = f.get("subject_label", "subject")
            dx, dy = f.get("subject_offset", (0.0, 0.0))  # type: ignore[misc]

            # About to leave frame — most urgent.
            if f.get("subject_at_edge") and self._cd.ready("edge", now):
                out.append(
                    guidance(
                        f"{label} at the edge — recenter {self._horiz(dx)}",
                        Severity.WARN,
                        "framing",
                    )
                )
            # Drifting — gently coach a pan.
            elif f.get("subject_drifting") and self._cd.ready("drift", now):
                out.append(
                    guidance(
                        f"{label} drifting {self._horiz(dx)} — pan {self._opp(dx)}",
                        Severity.TIP,
                        "framing",
                    )
                )
            # Well framed — reassure occasionally.
            elif f.get("subject_centered") and self._cd.ready("centered", now):
                out.append(
                    guidance(f"nice framing on the {label} — hold", Severity.TIP, "framing")
                )

        # Occasional VLM scene note.
        if world.scene and self._cd.ready("scene", now):
            out.append(guidance(world.scene, Severity.INFO, "scene"))

        return Decision(guidance=out)  # advisory: intent stays NONE

    @staticmethod
    def _horiz(dx: float) -> str:
        return "right" if dx > 0 else "left"

    @staticmethod
    def _opp(dx: float) -> str:
        return "left" if dx > 0 else "right"
