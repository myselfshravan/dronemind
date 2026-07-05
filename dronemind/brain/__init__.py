"""Brains + a factory selecting one from config."""

from __future__ import annotations

from dronemind.brain.base import Brain
from dronemind.config import BrainConfig

__all__ = ["Brain", "build_brain"]


def build_brain(cfg: BrainConfig) -> Brain:
    if cfg.kind == "advisory":
        from dronemind.brain.advisory import AdvisoryBrain

        return AdvisoryBrain(cfg)
    if cfg.kind == "rules":
        from dronemind.brain.rules import RuleBrain

        return RuleBrain(cfg)
    if cfg.kind == "follow":
        from dronemind.brain.follow import FollowBrain

        return FollowBrain(cfg)
    if cfg.kind == "llm_planner":
        from dronemind.brain.llm_planner import LlmPlannerBrain

        return LlmPlannerBrain(cfg)
    raise ValueError(f"unknown brain kind: {cfg.kind!r} (want advisory|rules|llm_planner)")
