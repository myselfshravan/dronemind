"""Declarative config: which implementation fills each seam, and its params.

A config file is optional — every field has a sensible default, so
`Config()` yields a working offline-friendly setup. Load overrides from YAML
with `Config.load(path)`. The CLI layers a few flags on top of this.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class SourceConfig(BaseModel):
    kind: str = "file"                       # file | rtmp | rtsp
    uri: str = ""
    fps_limit: float | None = None           # throttle processing (None = source rate)
    loop: bool = False                        # loop a file source (dev convenience)


class YoloConfig(BaseModel):
    enabled: bool = True
    model: str = "yolo11n.pt"                # nano — downloaded on first use
    conf: float = 0.35
    track: bool = True                        # ByteTrack across frames
    classes: list[str] | None = None         # keep only these labels (None = all)


class VlmConfig(BaseModel):
    enabled: bool = False
    provider: str = "gemini"                 # gemini | gpt | claude
    model: str = ""                           # provider default if empty
    every_s: float = 5.0                      # throttle: at most one call per N seconds
    prompt: str = (
        "You are a drone cinematographer's eye. In one short sentence, describe "
        "the scene and note anything notable for framing or safety."
    )


class PerceptionConfig(BaseModel):
    yolo: YoloConfig = Field(default_factory=YoloConfig)
    vlm: VlmConfig = Field(default_factory=VlmConfig)


class WorldConfig(BaseModel):
    center_deadzone: float = 0.15            # frac of frame that still counts as "centered"
    drift_speed_px: float = 40.0             # px/s above which a subject is "drifting"
    max_track_age_s: float = 1.5             # drop tracks unseen this long
    edge_margin: float = 0.08                # frac from edge that counts as "at edge"


class SafetyConfig(BaseModel):
    """Hard envelope for any real controller. Advisory/sim ignore most of it,
    but it is always present so autonomy is a config flip, not a rewrite."""

    max_speed_mps: float = 3.0
    max_yaw_rate_dps: float = 45.0
    max_altitude_m: float = 60.0
    max_distance_m: float = 100.0            # from home
    min_battery_pct: float = 20.0
    require_arm: bool = True                 # must be explicitly armed to move
    link_timeout_s: float = 1.0              # no telemetry this long -> RTH


class BrainConfig(BaseModel):
    kind: str = "advisory"                   # advisory | rules | follow | llm_planner
    goal: str = ""                            # natural-language goal (autonomy brains)
    cooldown_s: float = 3.0                  # min seconds between repeating a guidance tag
    # follow brain
    track_class: str = "person"              # label to lock onto ("any" = biggest of any class)
    follow_fill: float = 0.45                # desired subject height as fraction of frame (distance)
    follow_deadzone: float = 0.08            # tolerance band before issuing a correction


class ControlConfig(BaseModel):
    kind: str = "advisory"                   # advisory | sim | virtualstick
    bridge_url: str = "http://localhost:8790"  # Android MSDK bridge (T2)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)


class IoConfig(BaseModel):
    overlay: bool = True                     # draw boxes + HUD on frames
    show_window: bool = True                 # cv2 preview window (live/offline)
    speak: bool = False                      # macOS `say` TTS (off by default; guidance still shows on HUD)
    voice: str | None = None                 # TTS voice name (None = system default)
    record_dir: str = "runs"
    save_annotated: bool = False             # write annotated video alongside events
    clip_seconds: float = 6.0                # highlight clip length


class TelemetryConfig(BaseModel):
    kind: str = "none"                       # none | srt | live
    srt_path: str = ""                       # sidecar for a file source


class Config(BaseModel):
    source: SourceConfig = Field(default_factory=SourceConfig)
    perception: PerceptionConfig = Field(default_factory=PerceptionConfig)
    world: WorldConfig = Field(default_factory=WorldConfig)
    brain: BrainConfig = Field(default_factory=BrainConfig)
    control: ControlConfig = Field(default_factory=ControlConfig)
    io: IoConfig = Field(default_factory=IoConfig)
    telemetry: TelemetryConfig = Field(default_factory=TelemetryConfig)

    @classmethod
    def load(cls, path: str | Path | None) -> "Config":
        """Load config from YAML; return defaults if path is None/missing."""
        if path is None:
            return cls()
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"config not found: {p}")
        data = yaml.safe_load(p.read_text()) or {}
        return cls.model_validate(data)
