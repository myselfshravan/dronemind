"""Shared test helpers: a torch-free fake perceptor and a synthetic clip.

These let the whole pipeline (sources -> world -> brain -> control -> io) be
exercised deterministically without YOLO/torch or any hardware.
"""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from dronemind.perception.base import Perceptor
from dronemind.types import BBox, Detection, Frame, Perception


class FakePerceptor(Perceptor):
    """Emits one 'person' whose horizontal position sweeps left->right over
    `sweep_frames`, so the subject predictably drifts and de-centers."""

    name = "fake"

    def __init__(self, sweep_frames: int = 30, w: int = 320, h: int = 240) -> None:
        self._n = sweep_frames
        self._w, self._h = w, h

    def perceive(self, frame: Frame) -> Perception:
        frac = (frame.index % self._n) / self._n  # 0..1
        cx = frac * self._w
        cy = self._h / 2
        box = BBox(cx - 20, cy - 30, cx + 20, cy + 30)
        return Perception(
            frame_index=frame.index,
            timestamp=frame.timestamp,
            source=self.name,
            detections=[Detection("person", 0.9, box, class_id=0, track_id=1)],
        )


@pytest.fixture
def fake_perceptor_cls():
    return FakePerceptor


@pytest.fixture
def synthetic_clip(tmp_path):
    """Write a tiny mp4 (a moving white square) and return its path."""
    path = tmp_path / "clip.mp4"
    w, h, fps, n = 320, 240, 30, 40
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for i in range(n):
        frame = np.zeros((h, w, 3), np.uint8)
        x = int((i / n) * (w - 40))
        cv2.rectangle(frame, (x, 100), (x + 40, 160), (255, 255, 255), -1)
        writer.write(frame)
    writer.release()
    assert path.exists()
    return path
