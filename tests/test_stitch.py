import shutil

import cv2
import numpy as np
import pytest

from dronemind.io.stitch import find_clips, stitch

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def _clip(path, n=15, w=160, h=120, fps=15):
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for i in range(n):
        frame = np.full((h, w, 3), i * 10 % 255, np.uint8)
        vw.write(frame)
    vw.release()


def test_find_clips_prefers_clips_subdir(tmp_path):
    (tmp_path / "clips").mkdir()
    _clip(tmp_path / "clips" / "clip_0001.mp4")
    _clip(tmp_path / "clips" / "clip_0002.mp4")
    (tmp_path / "annotated.mp4").touch()  # should be ignored (not in clips/)
    clips = find_clips(tmp_path)
    assert [c.name for c in clips] == ["clip_0001.mp4", "clip_0002.mp4"]


def test_stitch_produces_longer_video(tmp_path):
    c1, c2 = tmp_path / "a.mp4", tmp_path / "b.mp4"
    _clip(c1, n=15)
    _clip(c2, n=15)
    out = tmp_path / "stitched.mp4"
    stitch([c1, c2], out)
    assert out.exists() and out.stat().st_size > 0
    # stitched frame count ~= sum of inputs
    cap = cv2.VideoCapture(str(out))
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    assert frames >= 25  # ~30, allow for container rounding
