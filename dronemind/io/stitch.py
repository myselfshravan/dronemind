"""Stitch recorded clips into a single video via ffmpeg.

The Recorder writes same-codec chunks (`runs/<run>/clips/clip_*.mp4`), so we use
ffmpeg's concat demuxer with stream-copy (`-c copy`) — instant, no re-encode.
If the clips somehow differ (mixed sources), we fall back to a re-encode.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path


def find_clips(path: str | Path) -> list[Path]:
    """Resolve `path` to an ordered clip list: a single file, a run dir (uses its
    clips/ subfolder), or any folder of mp4s."""
    p = Path(path)
    if p.is_file():
        return [p]
    clips_dir = p / "clips" if (p / "clips").is_dir() else p
    return sorted(clips_dir.glob("*.mp4"))


def stitch(clips: list[Path], output: str | Path, *, reencode: bool = False) -> Path:
    """Concatenate `clips` (in order) into `output`. Returns the output path."""
    clips = [Path(c) for c in clips]
    if not clips:
        raise FileNotFoundError("no clips to stitch")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found — install it (brew install ffmpeg)")

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)

    listfile = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False)
    try:
        for c in clips:
            listfile.write(f"file '{c.resolve()}'\n")
        listfile.close()
        base = ["-f", "concat", "-safe", "0", "-i", listfile.name]

        if not reencode:
            r = _run(ffmpeg, [*base, "-c", "copy", str(output)])
            if r.returncode == 0:
                return output  # fast path worked

        # Re-encode fallback (mixed codecs/params).
        r = _run(ffmpeg, [*base, "-c:v", "libx264", "-pix_fmt", "yuv420p", str(output)])
        if r.returncode != 0:
            raise RuntimeError(f"ffmpeg stitch failed:\n{r.stderr[-800:]}")
        return output
    finally:
        Path(listfile.name).unlink(missing_ok=True)


def _run(ffmpeg: str, args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([ffmpeg, "-y", *args], capture_output=True, text=True)
