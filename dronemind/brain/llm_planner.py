"""LlmPlannerBrain: natural-language autonomy (T3 drop-in).

The intended shape: take `cfg.goal` ("orbit the building", "follow the person in
red") + the WorldState (tracks, scene, telemetry), ask an LLM to emit the next
Intent, and let Safety clamp it. Deliberately unbuilt in T1 — the interface is
here so wiring it later is a one-file change plus a factory branch.
"""

from __future__ import annotations

from dronemind.brain.base import Brain
from dronemind.config import BrainConfig
from dronemind.types import Decision, WorldState


class LlmPlannerBrain(Brain):
    name = "llm_planner"

    def __init__(self, cfg: BrainConfig) -> None:
        self._cfg = cfg

    def decide(self, world: WorldState) -> Decision:  # pragma: no cover - stub
        raise NotImplementedError(
            "LlmPlannerBrain is a T3 drop-in. Implement decide(): serialise "
            "world.tracks/scene/drone + cfg.goal -> LLM -> Intent."
        )
