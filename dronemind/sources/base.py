"""VideoSource seam: anything that yields frames the same way.

The pipeline iterates a source and never learns whether frames came from a
file on disk or a live RTMP feed off the drone — that is the whole point.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from collections.abc import Iterator

import cv2

from dronemind.types import Frame


class VideoSource(ABC):
    """A stream of `Frame`s. Use as a context manager or iterate directly."""

    name: str = "source"

    @abstractmethod
    def frames(self) -> Iterator[Frame]:
        """Yield frames until the stream ends (files) or is closed (live)."""

    def close(self) -> None:  # pragma: no cover - trivial default
        pass

    def __enter__(self) -> "VideoSource":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class OpenCVSource(VideoSource):
    """Shared base for any source OpenCV can open (file, rtmp, rtsp, webcam).

    Subclasses only decide the capture target and reconnect policy; the frame
    loop, timing, and fps throttling live here once.
    """

    def __init__(self, target: str | int, *, fps_limit: float | None = None) -> None:
        self._target = target
        self._fps_limit = fps_limit
        self._cap: cv2.VideoCapture | None = None

    # -- subclass hooks -----------------------------------------------------

    def _open(self) -> cv2.VideoCapture:
        return cv2.VideoCapture(self._target)

    def _on_stream_end(self, cap: cv2.VideoCapture) -> bool:
        """Called when a read fails. Return True to keep going (reconnect),
        False to stop. Files stop; live sources may reconnect."""
        return False

    def _on_open_failed(self, attempt: int) -> bool:
        """Called when the source won't open. Return True to retry (live sources
        wait for a publisher), False to give up. Files fail fast."""
        return False

    def _open_hint(self) -> str:
        return ""

    # -- loop ---------------------------------------------------------------

    def frames(self) -> Iterator[Frame]:
        self._cap = self._open()
        attempt = 0
        while not self._cap.isOpened():
            attempt += 1
            if not self._on_open_failed(attempt):
                raise RuntimeError(
                    f"could not open source: {self._target!r}{self._open_hint()}"
                )
            self._cap = self._open()

        index = 0
        start = time.monotonic()
        min_dt = 1.0 / self._fps_limit if self._fps_limit else 0.0
        next_at = start

        while True:
            ok, image = self._cap.read()
            if not ok:
                if self._on_stream_end(self._cap):
                    continue
                break

            now = time.monotonic()
            if min_dt and now < next_at:
                continue  # drop frame to honour fps_limit (keeps live latency low)
            next_at = now + min_dt

            yield Frame(index=index, timestamp=now - start, image=image)
            index += 1

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None
