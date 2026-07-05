"""Video sources + a factory that turns config into the right one."""

from __future__ import annotations

from dronemind.config import SourceConfig
from dronemind.sources.base import OpenCVSource, VideoSource
from dronemind.sources.file import FileSource
from dronemind.sources.rtmp import RtmpSource

__all__ = ["VideoSource", "OpenCVSource", "FileSource", "RtmpSource", "build_source"]


def build_source(cfg: SourceConfig) -> VideoSource:
    if cfg.kind == "file":
        return FileSource(cfg.uri, fps_limit=cfg.fps_limit, loop=cfg.loop)
    if cfg.kind in ("rtmp", "rtsp"):
        return RtmpSource(cfg.uri, fps_limit=cfg.fps_limit)
    raise ValueError(f"unknown source kind: {cfg.kind!r} (want file|rtmp|rtsp)")
