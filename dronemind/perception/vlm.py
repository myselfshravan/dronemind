"""VlmPerceptor: slow, rich scene understanding from a big multimodal model.

A VLM is far too slow to call every frame, so it runs on a background worker
that samples the latest frame at most once every `every_s` and caches a
one-line scene description. `perceive()` returns instantly, attaching whatever
description is currently cached — the video loop never blocks on the model.

The model itself is behind the `VlmClient` seam (perception/vlm_clients/), so
Gemini / GPT / Claude are interchangeable.
"""

from __future__ import annotations

import threading
import time

import numpy as np

from dronemind.config import VlmConfig
from dronemind.perception.base import Perceptor
from dronemind.perception.vlm_clients.base import VlmClient, build_vlm_client
from dronemind.types import Frame, Perception


class VlmPerceptor(Perceptor):
    name = "vlm"

    def __init__(self, cfg: VlmConfig, client: VlmClient | None = None) -> None:
        self._cfg = cfg
        self._client = client or build_vlm_client(cfg)
        self._latest: np.ndarray | None = None
        self._scene: str | None = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._worker = threading.Thread(target=self._run, daemon=True)
        self._worker.start()

    def perceive(self, frame: Frame) -> Perception:
        with self._lock:
            self._latest = frame.image  # hand the worker the freshest frame
            scene = self._scene
        return Perception(
            frame_index=frame.index,
            timestamp=frame.timestamp,
            source=self.name,
            scene=scene,
        )

    def _run(self) -> None:
        while not self._stop.wait(self._cfg.every_s):
            with self._lock:
                img = None if self._latest is None else self._latest.copy()
            if img is None:
                continue
            try:
                scene = self._client.describe(img, self._cfg.prompt)
            except Exception as e:  # keep the loop alive on transient API errors
                scene = None
                print(f"[vlm] describe failed: {e}")
            if scene:
                with self._lock:
                    self._scene = scene

    def close(self) -> None:
        self._stop.set()
        self._worker.join(timeout=2.0)
        # give the loop a beat to exit its wait()
        time.sleep(0)
