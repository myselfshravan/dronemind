"""WorldModel: fuse perceptions over time (+ telemetry) into a WorldState.

This is the pipeline's memory. YOLO gives per-frame detections with stable
track ids; we thread them into persistent `Track`s, estimate image-space
velocity, drop stale ones, and precompute the cheap `facts` a brain reasons
over (centered? drifting? at edge? new object?). Pure Python, fully testable.
"""

from __future__ import annotations

from dronemind.config import WorldConfig
from dronemind.types import (
    BBox,
    Detection,
    DroneState,
    Perception,
    Track,
    WorldState,
)

# EMA factor for velocity smoothing (0..1, higher = snappier, noisier).
_VEL_ALPHA = 0.5


class WorldModel:
    def __init__(self, cfg: WorldConfig) -> None:
        self._cfg = cfg
        self._tracks: dict[int, Track] = {}
        self._centers: dict[int, tuple[float, float, float]] = {}  # id -> (cx, cy, t)
        self._seen_ids: set[int] = set()
        self._ephemeral = -1  # ids for detections that arrive without a tracker id

    def update(
        self,
        perception: Perception,
        frame_width: int,
        frame_height: int,
        drone: DroneState | None = None,
    ) -> WorldState:
        now = perception.timestamp
        present_ids: set[int] = set()
        new_labels: list[str] = []

        for det in perception.detections:
            tid = det.track_id
            if tid is None:
                # No tracker id (e.g. tracking disabled): emit a one-frame track.
                tid = self._ephemeral
                self._ephemeral -= 1
            present_ids.add(tid)
            self._upsert(tid, det, now)
            if tid >= 0 and tid not in self._seen_ids:
                new_labels.append(det.label)
                self._seen_ids.add(tid)

        self._expire(now, keep=present_ids)

        state = WorldState(
            timestamp=now,
            frame_width=frame_width,
            frame_height=frame_height,
            tracks=list(self._tracks.values()),
            scene=perception.scene,
            drone=drone,
        )
        state.facts = self._derive_facts(state, new_labels)
        return state

    # -- internals ----------------------------------------------------------

    def _upsert(self, tid: int, det: Detection, now: float) -> None:
        cx, cy = det.bbox.center
        prev = self._centers.get(tid)
        if tid in self._tracks and prev is not None:
            pcx, pcy, pt = prev
            dt = now - pt
            if dt > 1e-6:
                vx = (cx - pcx) / dt
                vy = (cy - pcy) / dt
                ovx, ovy = self._tracks[tid].velocity_px
                vx = _VEL_ALPHA * vx + (1 - _VEL_ALPHA) * ovx
                vy = _VEL_ALPHA * vy + (1 - _VEL_ALPHA) * ovy
                self._tracks[tid].velocity_px = (vx, vy)
            t = self._tracks[tid]
            t.bbox = det.bbox
            t.label = det.label
            t.last_seen = now
            t.hits += 1
        else:
            self._tracks[tid] = Track(
                track_id=tid,
                label=det.label,
                bbox=det.bbox,
                first_seen=now,
                last_seen=now,
            )
        self._centers[tid] = (cx, cy, now)

    def _expire(self, now: float, keep: set[int]) -> None:
        stale = [
            tid
            for tid, t in self._tracks.items()
            if tid not in keep and now - t.last_seen > self._cfg.max_track_age_s
        ]
        # Ephemeral (untracked) detections never persist past their frame.
        stale += [tid for tid in self._tracks if tid < 0 and tid not in keep]
        for tid in stale:
            self._tracks.pop(tid, None)
            self._centers.pop(tid, None)

    def _derive_facts(self, state: WorldState, new_labels: list[str]) -> dict[str, object]:
        w, h = state.frame_width, state.frame_height
        counts: dict[str, int] = {}
        for t in state.tracks:
            counts[t.label] = counts.get(t.label, 0) + 1

        facts: dict[str, object] = {
            "object_count": len(state.tracks),
            "counts_by_label": counts,
            "new_labels": new_labels,
            "subject_present": False,
        }

        subject = state.primary
        if subject is None:
            return facts

        ncx, ncy = subject.bbox.normalized_center(w, h)
        dz = self._cfg.center_deadzone
        margin = self._cfg.edge_margin
        speed = (subject.velocity_px[0] ** 2 + subject.velocity_px[1] ** 2) ** 0.5

        facts.update(
            subject_present=True,
            subject_label=subject.label,
            subject_offset=(ncx - 0.5, ncy - 0.5),  # signed frac from center
            subject_centered=abs(ncx - 0.5) <= dz and abs(ncy - 0.5) <= dz,
            subject_drifting=speed > self._cfg.drift_speed_px,
            subject_speed_px=speed,
            subject_at_edge=(
                ncx < margin or ncx > 1 - margin or ncy < margin or ncy > 1 - margin
            ),
        )
        return facts
