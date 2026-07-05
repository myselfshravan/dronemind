"""The orchestrator: wire the seams from config and run the loop.

    frame -> perceive -> world.update -> brain.decide -> control.execute
          -> speak + overlay + record

The loop is intentionally ignorant of *which* implementation sits behind each
seam — file vs live, YOLO vs VLM, advisory vs autonomous. That is what makes it
a platform. Everything below just plumbs the shared types between stages.
"""

from __future__ import annotations

import time
from pathlib import Path

import cv2

from dronemind.brain import build_brain
from dronemind.config import Config
from dronemind.control import build_controller
from dronemind.io import overlay
from dronemind.io.recorder import Recorder
from dronemind.io.speech import Speaker
from dronemind.perception import build_perceptor
from dronemind.sources import build_source
from dronemind.telemetry import build_telemetry
from dronemind.world import WorldModel

_WINDOW = "dronemind"


class Pipeline:
    def __init__(self, config: Config, *, run_name: str | None = None) -> None:
        self.config = config
        self._run_name = run_name or f"run_{int(time.time())}"

        self.source = build_source(config.source)
        self.perceptor = build_perceptor(config.perception)
        self.world_model = WorldModel(config.world)
        self.brain = build_brain(config.brain)
        self.controller = build_controller(config.control)
        self.telemetry = build_telemetry(config.telemetry, config.control)
        self.speaker = Speaker(enabled=config.io.speak, voice=config.io.voice)
        self._recorder: Recorder | None = None

    def run(self) -> Path | None:
        """Run until the source is exhausted or interrupted. Returns the run dir."""
        io = self.config.io
        armed_autonomy = self.config.control.kind in ("sim", "virtualstick")
        if armed_autonomy:
            self.controller.arm()

        first_ts: float | None = None
        try:
            with self.source as source:
                for frame in source.frames():
                    self._tick(frame)
                    if first_ts is None:
                        first_ts = frame.timestamp
                    elif self._recorder is None:
                        self._init_recorder(frame, first_ts)
                    if io.show_window and self._show(frame):
                        break
        except KeyboardInterrupt:
            print("\ninterrupted — shutting down")
        finally:
            self._shutdown()
        return self._recorder.path if self._recorder else None

    # -- one tick -----------------------------------------------------------

    def _tick(self, frame) -> None:
        perception = self.perceptor.perceive(frame)
        drone = (
            self.telemetry.at(frame.timestamp)
            if self.telemetry is not None
            else self.controller.state()
        )
        world = self.world_model.update(perception, frame.width, frame.height, drone)
        decision = self.brain.decide(world)
        self.controller.execute(decision.intent, world)

        for g in decision.guidance:
            self.speaker.say(g.message)

        annotated = (
            overlay.draw(frame.image, world, decision)
            if self.config.io.overlay
            else frame.image
        )
        self._last_annotated = annotated
        self._last_world = world
        self._last_decision = decision
        if self._recorder is not None:
            self._recorder.record(annotated, world, decision)

    def _show(self, frame) -> bool:
        cv2.imshow(_WINDOW, getattr(self, "_last_annotated", frame.image))
        # 'q' or ESC to quit
        return cv2.waitKey(1) & 0xFF in (ord("q"), 27)

    def _init_recorder(self, frame, first_ts: float) -> None:
        dt = max(1e-3, frame.timestamp - first_ts)
        fps = min(60.0, max(5.0, 1.0 / dt))
        self._recorder = Recorder(
            self.config.io.record_dir,
            self._run_name,
            fps=fps,
            clip_seconds=self.config.io.clip_seconds,
            save_annotated=self.config.io.save_annotated,
        )
        # Record the very first frame we skipped while estimating fps.
        if hasattr(self, "_last_annotated"):
            self._recorder.record(self._last_annotated, self._last_world, self._last_decision)

    def _shutdown(self) -> None:
        self.perceptor.close()
        self.controller.close()
        self.speaker.close()
        if self._recorder is not None:
            self._recorder.close()
            print(f"run saved -> {self._recorder.path}")
        if self.config.io.show_window:
            cv2.destroyAllWindows()
