"""Telemetry sources + a factory selecting one from config."""

from __future__ import annotations

from dronemind.config import ControlConfig, TelemetryConfig
from dronemind.telemetry.base import TelemetrySource
from dronemind.telemetry.srt import SrtTelemetry, parse_srt

__all__ = ["TelemetrySource", "SrtTelemetry", "parse_srt", "build_telemetry"]


def build_telemetry(
    cfg: TelemetryConfig, control: ControlConfig | None = None
) -> TelemetrySource | None:
    if cfg.kind == "none":
        return None
    if cfg.kind == "srt":
        return SrtTelemetry(cfg.srt_path)
    if cfg.kind == "live":
        from dronemind.telemetry.live import LiveTelemetry

        bridge = control.bridge_url if control else ""
        return LiveTelemetry(bridge)
    raise ValueError(f"unknown telemetry kind: {cfg.kind!r} (want none|srt|live)")
