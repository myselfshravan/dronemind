"""Spoken guidance. Non-blocking: messages queue onto a worker thread that
shells out to macOS `say` one at a time, so the video loop never waits on audio.

If the queue backs up (speech slower than events) we drop the oldest, keeping
guidance current rather than stale. Falls back to console printing where `say`
isn't available.
"""

from __future__ import annotations

import queue
import shutil
import subprocess
import threading


class Speaker:
    def __init__(self, *, enabled: bool = True, voice: str | None = None, max_queue: int = 3) -> None:
        self._voice = voice
        self._say = shutil.which("say")
        self._enabled = enabled and self._say is not None
        self._q: queue.Queue[str] = queue.Queue(maxsize=max_queue)
        self._stop = threading.Event()
        self._worker: threading.Thread | None = None
        if self._enabled:
            self._worker = threading.Thread(target=self._run, daemon=True)
            self._worker.start()

    def say(self, text: str) -> None:
        if not text:
            return
        if not self._enabled:
            print(f"[say] {text}")
            return
        try:
            self._q.put_nowait(text)
        except queue.Full:
            _drain_one(self._q)  # drop oldest, keep guidance fresh
            try:
                self._q.put_nowait(text)
            except queue.Full:
                pass

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                text = self._q.get(timeout=0.2)
            except queue.Empty:
                continue
            cmd = [self._say]
            if self._voice:
                cmd += ["-v", self._voice]
            cmd.append(text)
            try:
                subprocess.run(cmd, check=False)
            except OSError:
                pass

    def close(self) -> None:
        self._stop.set()
        if self._worker is not None:
            self._worker.join(timeout=1.0)


def _drain_one(q: "queue.Queue[str]") -> None:
    try:
        q.get_nowait()
    except queue.Empty:
        pass
