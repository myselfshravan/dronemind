"""Persist a run: a JSONL event log every tick + auto-clipped highlights.

Every tick appends one JSON line (timestamp, guidance, intent, object counts) —
a machine-readable flight record. When something notable fires (a WARN or a new
object), we save a short clip around it, using a ring buffer so the moments just
*before* the trigger are included too.
"""

from __future__ import annotations

import json
from collections import deque
from dataclasses import asdict
from pathlib import Path

import cv2
import numpy as np

from dronemind.types import Decision, Severity, WorldState


class Recorder:
    def __init__(
        self,
        out_dir: str | Path,
        run_name: str,
        *,
        fps: float = 15.0,
        clip_seconds: float = 6.0,
        save_annotated: bool = False,
    ) -> None:
        self._dir = Path(out_dir) / run_name
        self._dir.mkdir(parents=True, exist_ok=True)
        self._clips_dir = self._dir / "clips"
        self._events = (self._dir / "events.jsonl").open("w")
        self._fps = fps
        self._pre = int(fps * clip_seconds / 2)
        self._post_target = int(fps * clip_seconds / 2)
        self._ring: deque[np.ndarray] = deque(maxlen=max(1, self._pre))
        self._writer: cv2.VideoWriter | None = None
        self._post_left = 0
        self._clip_idx = 0
        self._save_annotated = save_annotated
        self._annotated: cv2.VideoWriter | None = None

    def record(self, annotated: np.ndarray, world: WorldState, decision: Decision) -> None:
        self._log_event(world, decision)
        self._ring.append(annotated)
        if self._save_annotated:
            self._write_annotated(annotated)

        if self._is_highlight(decision) and self._writer is None:
            self._start_clip(annotated)
        elif self._writer is not None:
            self._writer.write(annotated)
            self._post_left -= 1
            if self._post_left <= 0:
                self._finish_clip()

    # -- events -------------------------------------------------------------

    def _log_event(self, world: WorldState, decision: Decision) -> None:
        record = {
            "t": round(world.timestamp, 3),
            "objects": world.facts.get("object_count", 0),
            "counts": world.facts.get("counts_by_label", {}),
            "guidance": [
                {"severity": g.severity.value, "message": g.message} for g in decision.guidance
            ],
            "intent": {"type": decision.intent.type.value, **decision.intent.params},
            "scene": world.scene,
        }
        self._events.write(json.dumps(record) + "\n")

    # -- highlight clips ----------------------------------------------------

    @staticmethod
    def _is_highlight(decision: Decision) -> bool:
        return any(g.severity == Severity.WARN for g in decision.guidance) or any(
            "new_object" in g.tags for g in decision.guidance
        )

    def _start_clip(self, frame: np.ndarray) -> None:
        self._clips_dir.mkdir(exist_ok=True)
        self._clip_idx += 1
        path = self._clips_dir / f"clip_{self._clip_idx:04d}.mp4"
        self._writer = self._open_writer(path, frame)
        for buffered in self._ring:  # pre-roll
            self._writer.write(buffered)
        self._post_left = self._post_target

    def _finish_clip(self) -> None:
        if self._writer is not None:
            self._writer.release()
            self._writer = None

    def _write_annotated(self, frame: np.ndarray) -> None:
        if self._annotated is None:
            self._annotated = self._open_writer(self._dir / "annotated.mp4", frame)
        self._annotated.write(frame)

    def _open_writer(self, path: Path, frame: np.ndarray) -> cv2.VideoWriter:
        h, w = frame.shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        return cv2.VideoWriter(str(path), fourcc, self._fps, (w, h))

    def close(self) -> None:
        self._finish_clip()
        if self._annotated is not None:
            self._annotated.release()
        self._events.close()

    @property
    def path(self) -> Path:
        return self._dir
