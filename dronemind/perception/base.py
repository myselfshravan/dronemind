"""Perceptor seam: frame in, `Perception` out.

A fast detector (YOLO) and a slow scene-describer (VLM) both implement this and
both return the same `Perception`, so downstream code is model-agnostic. A
`MultiPerceptor` fans one frame out to several and merges the results.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from dronemind.types import Frame, Perception


class Perceptor(ABC):
    name: str = "perceptor"

    @abstractmethod
    def perceive(self, frame: Frame) -> Perception:
        """Extract what this model sees in one frame. Must be cheap enough for
        the loop, or manage its own throttling internally (see VlmPerceptor)."""

    def close(self) -> None:  # pragma: no cover - trivial default
        pass


class MultiPerceptor(Perceptor):
    """Run several perceptors on the same frame and merge into one Perception.

    Detections are concatenated; the first non-empty `scene` wins. Order matters
    only for the source label (uses the first perceptor's name).
    """

    def __init__(self, perceptors: list[Perceptor]) -> None:
        if not perceptors:
            raise ValueError("MultiPerceptor needs at least one perceptor")
        self._perceptors = perceptors
        self.name = "+".join(p.name for p in perceptors)

    def perceive(self, frame: Frame) -> Perception:
        merged = Perception(
            frame_index=frame.index, timestamp=frame.timestamp, source=self.name
        )
        for p in self._perceptors:
            out = p.perceive(frame)
            merged.detections.extend(out.detections)
            if merged.scene is None and out.scene:
                merged.scene = out.scene
        return merged

    def close(self) -> None:
        for p in self._perceptors:
            p.close()
