"""RtmpSource: the live feed off the drone.

DJI Fly -> Transmission -> Live Streaming Platforms -> RTMP, pointed at a local
server (see infra/mediamtx.md). We pull the republished stream here. A live
feed can hiccup, so we reconnect a few times before giving up. RTSP works too
via the same class (OpenCV handles both URL schemes).
"""

from __future__ import annotations

import time

import cv2

from dronemind.sources.base import OpenCVSource


class RtmpSource(OpenCVSource):
    def __init__(
        self,
        uri: str,
        *,
        fps_limit: float | None = None,
        reconnect_attempts: int = 5,
        reconnect_delay_s: float = 1.5,
        open_attempts: int = 40,
    ) -> None:
        super().__init__(uri, fps_limit=fps_limit)
        self.name = f"rtmp:{uri}"
        self._uri = uri
        self._attempts = reconnect_attempts
        self._delay = reconnect_delay_s
        self._open_attempts = open_attempts
        self._reconnects = 0

    def _open(self) -> cv2.VideoCapture:
        # FFMPEG backend is the reliable one for network streams.
        return cv2.VideoCapture(self._uri, cv2.CAP_FFMPEG)

    def _on_open_failed(self, attempt: int) -> bool:
        # Wait for a publisher: the pilot may tap "Start" in DJI Fly after us.
        if attempt > self._open_attempts:
            return False
        if attempt == 1:
            print(f"waiting for a stream on {self._uri} … (start it in DJI Fly)")
        time.sleep(self._delay)
        return True

    def _open_hint(self) -> str:
        return (
            "\n  hint: check the RTMP path matches DJI Fly exactly (e.g. /live/mini vs "
            "/live/mini3), that you tapped Start, and that mediamtx is running."
        )

    def _on_stream_end(self, cap: cv2.VideoCapture) -> bool:
        if self._reconnects >= self._attempts:
            return False
        self._reconnects += 1
        time.sleep(self._delay)
        # Re-open the same VideoCapture in place so the base loop keeps its ref.
        cap.open(self._uri, cv2.CAP_FFMPEG)
        return cap.isOpened()
