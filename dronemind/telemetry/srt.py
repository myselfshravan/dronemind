"""Parse a DJI .SRT flight-telemetry sidecar into timestamped DroneStates.

DJI Fly (with "Video Subtitles" on) writes an .SRT next to each clip whose
caption blocks carry bracketed key:value telemetry, e.g.:

    [iso : 100] [shutter : 1/500.0] [fnum : 1.7] [ev : 0] [focal_len : 24.00]
    [latitude: 12.345678] [longitude: 77.123456] [rel_alt: 1.500 abs_alt: 800.1]

Layouts vary across firmware/models, so we parse defensively: strip brackets,
then pull every `key: value` (single-token value) pair we recognise. The block
start time (HH:MM:SS,mmm) is the video-relative timestamp, aligning with frames.
"""

from __future__ import annotations

import bisect
import re
from pathlib import Path

from dronemind.telemetry.base import TelemetrySource
from dronemind.types import DroneState

_TIME_RE = re.compile(r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->")
_KV_RE = re.compile(r"(\w+)\s*:\s*(\S+)")


def _to_float(v: str) -> float | None:
    try:
        return float(v)
    except ValueError:
        return None


def parse_srt(path: str | Path) -> list[DroneState]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"SRT sidecar not found: {p}")

    text = p.read_text(errors="ignore")
    # Split into subtitle blocks on blank lines.
    blocks = re.split(r"\n\s*\n", text)
    states: list[DroneState] = []

    for block in blocks:
        tmatch = _TIME_RE.search(block)
        if not tmatch:
            continue
        h, m, s, ms = (int(x) for x in tmatch.groups())
        ts = h * 3600 + m * 60 + s + ms / 1000.0

        flat = block.replace("[", " ").replace("]", " ")
        kv = {k.lower(): v for k, v in _KV_RE.findall(flat)}

        states.append(
            DroneState(
                timestamp=ts,
                latitude=_to_float(kv.get("latitude", "")),
                longitude=_to_float(kv.get("longitude", "")),
                rel_altitude_m=_to_float(kv.get("rel_alt", "")),
                abs_altitude_m=_to_float(kv.get("abs_alt", "")),
                iso=int(float(kv["iso"])) if kv.get("iso", "").replace(".", "").isdigit() else None,
                shutter=kv.get("shutter"),
                fnum=_to_float(kv.get("fnum", "")),
            )
        )

    states.sort(key=lambda d: d.timestamp)
    return states


class SrtTelemetry(TelemetrySource):
    """Serves parsed SRT states by nearest-preceding timestamp lookup."""

    def __init__(self, path: str | Path) -> None:
        self._states = parse_srt(path)
        self._times = [d.timestamp for d in self._states]

    def at(self, timestamp: float) -> DroneState | None:
        if not self._states:
            return None
        i = bisect.bisect_right(self._times, timestamp) - 1
        if i < 0:
            return self._states[0]
        return self._states[i]

    def __len__(self) -> int:
        return len(self._states)
