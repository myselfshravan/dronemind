"""Perceptors + a factory that assembles the active ones from config."""

from __future__ import annotations

from dronemind.config import PerceptionConfig
from dronemind.perception.base import MultiPerceptor, Perceptor

__all__ = ["Perceptor", "MultiPerceptor", "build_perceptor"]


def build_perceptor(cfg: PerceptionConfig) -> Perceptor:
    """Assemble the enabled perceptors into one. Imports are local so an unused
    perceptor never drags in its heavy dependency."""
    perceptors: list[Perceptor] = []

    if cfg.yolo.enabled:
        from dronemind.perception.yolo import YoloPerceptor

        perceptors.append(YoloPerceptor(cfg.yolo))

    if cfg.vlm.enabled:
        from dronemind.perception.vlm import VlmPerceptor

        perceptors.append(VlmPerceptor(cfg.vlm))

    if not perceptors:
        raise ValueError("no perceptor enabled — enable perception.yolo or perception.vlm")

    return perceptors[0] if len(perceptors) == 1 else MultiPerceptor(perceptors)
