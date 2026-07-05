"""FileSource: a recorded clip. Powers offline dev, tests, and eval — the
exact same pipeline that runs live, with zero hardware."""

from __future__ import annotations

from pathlib import Path

import cv2

from dronemind.sources.base import OpenCVSource


class FileSource(OpenCVSource):
    def __init__(
        self, path: str | Path, *, fps_limit: float | None = None, loop: bool = False
    ) -> None:
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"video file not found: {p}")
        super().__init__(str(p), fps_limit=fps_limit)
        self.name = f"file:{p.name}"
        self._loop = loop

    def _on_stream_end(self, cap: cv2.VideoCapture) -> bool:
        if self._loop:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            return True
        return False
