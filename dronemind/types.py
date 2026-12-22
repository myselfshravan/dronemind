"""The shared vocabulary of the pipeline.

Every seam (source, perceptor, world model, brain, controller) speaks *only*
these types. Keep them plain, immutable-where-sensible dataclasses so the hot
per-frame loop stays cheap and any implementation is trivially interchangeable.

Nothing here imports a heavy dependency on purpose: numpy is the only one, and
frames carry their pixels as a numpy array (`ndarray`, shape HxWx3, BGR).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import numpy as np

# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class BBox:
    """Axis-aligned box in pixel coordinates (x1, y1) top-left, (x2, y2) bottom-right."""

    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def width(self) -> float:
        return self.x2 - self.x1

    @property
    def height(self) -> float:
        return self.y2 - self.y1

    @property
    def area(self) -> float:
        return max(0.0, self.width) * max(0.0, self.height)

    @property
    def center(self) -> tuple[float, float]:
        return (self.x1 + self.x2) / 2.0, (self.y1 + self.y2) / 2.0

    def normalized_center(self, frame_w: int, frame_h: int) -> tuple[float, float]:
        """Center as fractions of frame size, so it is resolution-independent.

        (0.5, 0.5) is dead center. Handy for framing/composition logic.
        """
        cx, cy = self.center
        return cx / frame_w, cy / frame_h


# ---------------------------------------------------------------------------
# Vision
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class Frame:
    """A single video frame flowing through the pipeline."""

    index: int
    """Monotonic frame counter from the source (0-based)."""
    timestamp: float
    """Seconds since the source started (monotonic, source-relative)."""
    image: np.ndarray
    """HxWx3 BGR pixels (OpenCV convention)."""

    @property
    def height(self) -> int:
        return self.image.shape[0]

    @property
    def width(self) -> int:
        return self.image.shape[1]


@dataclass(frozen=True, slots=True)
class Detection:
    """One object a perceptor found in a frame."""

    label: str
    confidence: float
    bbox: BBox
    class_id: int = -1
    track_id: int | None = None
    """Stable id across frames when the perceptor also tracks (e.g. YOLO+ByteTrack)."""


@dataclass(slots=True)
class Perception:
    """Everything one perceptor extracted from one frame.

    A fast detector (YOLO) fills `detections`; a slower VLM fills `scene`. Both
    return this same shape so the world model does not care which produced it.
    """

    frame_index: int
    timestamp: float
    source: str
    detections: list[Detection] = field(default_factory=list)
    scene: str | None = None
    """Optional free-text scene description from a VLM perceptor."""


# ---------------------------------------------------------------------------
# Telemetry / drone state
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class DroneState:
    """Drone telemetry at a moment in time. Any field may be None if unknown.

    Sourced offline from an SRT sidecar, or live from the MSDK bridge (T2).
    """

    timestamp: float
    latitude: float | None = None
    longitude: float | None = None
    rel_altitude_m: float | None = None
    """Altitude above takeoff point (metres)."""
    abs_altitude_m: float | None = None
    speed_mps: float | None = None
    heading_deg: float | None = None
    battery_pct: float | None = None
    # camera settings (present in SRT telemetry)
    iso: int | None = None
    shutter: str | None = None
    fnum: float | None = None
    # live bridge only: metres from the takeoff point, computed on the phone
    dist_from_home_m: float | None = None


# ---------------------------------------------------------------------------
# World model output
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class Track:
    """A persistent object the world model is following across frames."""

    track_id: int
    label: str
    bbox: BBox
    first_seen: float
    last_seen: float
    hits: int = 1
    """How many frames this track has been observed in."""
    velocity_px: tuple[float, float] = (0.0, 0.0)
    """Center motion in pixels/second (image space), smoothed."""


@dataclass(slots=True)
class WorldState:
    """The fused understanding at one instant — the Brain's only input.

    Produced by the WorldModel from perceptions over time + telemetry. The
    `facts` dict holds cheap derived booleans/scalars (subject centered?
    drifting? new object?) so brains stay declarative.
    """

    timestamp: float
    frame_width: int
    frame_height: int
    tracks: list[Track] = field(default_factory=list)
    scene: str | None = None
    drone: DroneState | None = None
    facts: dict[str, object] = field(default_factory=dict)

    @property
    def primary(self) -> Track | None:
        """The most salient track (longest-lived, largest) — the framing subject."""
        if not self.tracks:
            return None
        return max(self.tracks, key=lambda t: (t.hits, t.bbox.area))


# ---------------------------------------------------------------------------
# Brain output
# ---------------------------------------------------------------------------


class Severity(str, Enum):
    INFO = "info"
    TIP = "tip"
    WARN = "warn"


@dataclass(frozen=True, slots=True)
class Guidance:
    """A human-facing message from an advisory brain (spoken + overlaid)."""

    message: str
    severity: Severity = Severity.INFO
    tags: tuple[str, ...] = ()


class IntentType(str, Enum):
    """Control intents. Advisory brains emit HOLD/NONE; autonomy brains emit motion."""

    NONE = "none"
    HOLD = "hold"
    HOVER = "hover"
    MOVE = "move"          # body-frame velocity vx, vy, vz (m/s)
    YAW = "yaw"            # yaw_rate (deg/s)
    ORBIT = "orbit"        # radius_m, speed_mps around primary subject
    RTH = "rth"            # return to home / abort


@dataclass(frozen=True, slots=True)
class Intent:
    """A control decision. Params are validated + clamped by the Safety envelope
    before ever reaching a real controller."""

    type: IntentType
    params: dict[str, float] = field(default_factory=dict)
    reason: str = ""


@dataclass(slots=True)
class Decision:
    """A brain's full output for one tick: what to say and what to do."""

    guidance: list[Guidance] = field(default_factory=list)
    intent: Intent = field(default_factory=lambda: Intent(IntentType.NONE))
