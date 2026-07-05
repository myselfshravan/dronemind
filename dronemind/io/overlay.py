"""Draw the co-pilot HUD onto a frame: detection boxes, telemetry, guidance.

Pure drawing — takes a frame image + the tick's world/decision and returns an
annotated copy. Kept separate from the pipeline so it can be toggled or swapped
(e.g. for the web dashboard) without touching control flow.
"""

from __future__ import annotations

import cv2
import numpy as np

from dronemind.types import Decision, Severity, WorldState

# BGR colors
_BOX = (80, 220, 80)
_SUBJECT = (60, 180, 255)
_HUD_BG = (30, 30, 30)
_TEXT = (240, 240, 240)
_SEV_COLOR = {
    Severity.INFO: (200, 200, 200),
    Severity.TIP: (120, 220, 120),
    Severity.WARN: (60, 60, 240),
}
_FONT = cv2.FONT_HERSHEY_SIMPLEX


def draw(image: np.ndarray, world: WorldState, decision: Decision) -> np.ndarray:
    img = image.copy()
    # Prefer the brain's locked target (follow); fall back to the generic primary.
    target_id = world.facts.get("target_track_id")
    if target_id is None and world.primary is not None:
        target_id = world.primary.track_id
    for track in world.tracks:
        _draw_box(img, track, is_subject=track.track_id == target_id)
    _draw_top_hud(img, world)
    _draw_guidance(img, decision)
    return img


def _draw_box(img: np.ndarray, track, is_subject: bool) -> None:
    b = track.bbox
    color = _SUBJECT if is_subject else _BOX
    p1, p2 = (int(b.x1), int(b.y1)), (int(b.x2), int(b.y2))
    cv2.rectangle(img, p1, p2, color, 2)
    tag = f"{track.label} #{track.track_id}" if track.track_id >= 0 else track.label
    cv2.putText(img, tag, (p1[0], max(12, p1[1] - 6)), _FONT, 0.5, color, 1, cv2.LINE_AA)


def _draw_top_hud(img: np.ndarray, world: WorldState) -> None:
    h, w = img.shape[:2]
    cv2.rectangle(img, (0, 0), (w, 28), _HUD_BG, -1)
    parts = [f"objects: {world.facts.get('object_count', 0)}"]
    d = world.drone
    if d is not None:
        if d.rel_altitude_m is not None:
            parts.append(f"alt {d.rel_altitude_m:.1f}m")
        if d.speed_mps is not None:
            parts.append(f"spd {d.speed_mps:.1f}m/s")
        if d.heading_deg is not None:
            parts.append(f"hdg {d.heading_deg:.0f}")
        if d.battery_pct is not None:
            parts.append(f"bat {d.battery_pct:.0f}%")
    cv2.putText(img, "  ".join(parts), (8, 19), _FONT, 0.5, _TEXT, 1, cv2.LINE_AA)


def _draw_guidance(img: np.ndarray, decision: Decision) -> None:
    if not decision.guidance:
        return
    h, w = img.shape[:2]
    lines = decision.guidance[-3:]  # most recent few
    bar_h = 22 * len(lines) + 8
    cv2.rectangle(img, (0, h - bar_h), (w, h), _HUD_BG, -1)
    for i, g in enumerate(lines):
        y = h - bar_h + 18 + i * 22
        color = _SEV_COLOR.get(g.severity, _TEXT)
        cv2.putText(img, f"[{g.severity.value}] {g.message}", (8, y), _FONT, 0.55, color, 1, cv2.LINE_AA)
