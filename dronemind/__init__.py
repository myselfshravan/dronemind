"""dronemind — a model-agnostic DJI Mini 3 agent platform.

Public API: the config, the pipeline, and the shared types. Each seam
(sources, perception, world, brain, control, telemetry) is its own subpackage
with a `build_*` factory, so implementations stay swappable via config.
"""

from dronemind.config import Config
from dronemind.pipeline import Pipeline
from dronemind.types import (
    BBox,
    Decision,
    Detection,
    DroneState,
    Frame,
    Guidance,
    Intent,
    IntentType,
    Perception,
    Severity,
    Track,
    WorldState,
)

__version__ = "0.1.0"

__all__ = [
    "Config",
    "Pipeline",
    "Frame",
    "BBox",
    "Detection",
    "Perception",
    "DroneState",
    "Track",
    "WorldState",
    "Guidance",
    "Severity",
    "Intent",
    "IntentType",
    "Decision",
]
