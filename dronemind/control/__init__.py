"""Controllers + Safety + a factory selecting one from config."""

from __future__ import annotations

from dronemind.config import ControlConfig
from dronemind.control.base import Controller
from dronemind.control.safety import Safety, SafetyResult

__all__ = ["Controller", "Safety", "SafetyResult", "build_controller"]


def build_controller(cfg: ControlConfig) -> Controller:
    if cfg.kind == "advisory":
        from dronemind.control.advisory import AdvisoryController

        return AdvisoryController()
    if cfg.kind == "sim":
        from dronemind.control.sim import SimController

        return SimController(cfg.safety)
    if cfg.kind == "virtualstick":
        from dronemind.control.virtualstick import VirtualStickController

        return VirtualStickController(cfg)
    raise ValueError(f"unknown control kind: {cfg.kind!r} (want advisory|sim|virtualstick)")
