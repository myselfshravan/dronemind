"""dronemind CLI — two ways into the same pipeline.

    dronemind offline clip.mp4        # recorded feed, no hardware (dev/test/eval)
    dronemind copilot --source URL    # live RTMP feed off the drone

Flags layer over an optional --config YAML, so quick runs need no file.
"""

from __future__ import annotations

from pathlib import Path

import click

from dronemind.config import Config
from dronemind.pipeline import Pipeline

_BRAINS = ["advisory", "rules", "follow", "llm_planner"]
_CONTROLS = ["advisory", "sim", "virtualstick"]


def _apply_common(cfg: Config, brain: str, control: str, speak: bool,
                  window: bool, classes: str | None, track: str | None,
                  bridge_url: str | None) -> Config:
    cfg.brain.kind = brain
    cfg.control.kind = control
    cfg.io.speak = speak
    cfg.io.show_window = window
    if classes:
        cfg.perception.yolo.classes = [c.strip() for c in classes.split(",") if c.strip()]
    if track:
        cfg.brain.track_class = track
    if bridge_url:
        cfg.control.bridge_url = bridge_url
    return cfg


_common = [
    click.option("--config", "config_path", type=click.Path(exists=True),
                 help="YAML config; flags below override it."),
    click.option("--brain", type=click.Choice(_BRAINS), default="advisory", show_default=True),
    click.option("--control", type=click.Choice(_CONTROLS), default="advisory", show_default=True),
    click.option("--speak/--no-speak", default=False, show_default=True,
                 help="Speak guidance aloud (macOS say). Off by default; it always shows on the HUD."),
    click.option("--window/--no-window", default=True, show_default=True,
                 help="Show the annotated preview window."),
    click.option("--classes", default=None,
                 help="Comma-separated labels to keep, e.g. 'person,car'."),
    click.option("--track", default=None,
                 help="For --brain follow: class to lock onto (default person; 'any' = biggest)."),
    click.option("--bridge-url", default=None,
                 help="For --control virtualstick: the phone bridge, e.g. http://172.20.10.6:8790."),
]


def _with_common(fn):
    for opt in reversed(_common):
        fn = opt(fn)
    return fn


@click.group()
@click.version_option(package_name="dronemind")
def cli() -> None:
    """Model-agnostic DJI Mini 3 agent platform."""


@cli.command()
@click.argument("video", type=click.Path(exists=True))
@click.option("--srt", type=click.Path(exists=True), help="SRT telemetry sidecar.")
@click.option("--loop", is_flag=True, help="Loop the clip (dev convenience).")
@_with_common
def offline(video, srt, loop, config_path, brain, control, speak, window, classes, track, bridge_url) -> None:
    """Run the pipeline on a recorded clip — the same loop that runs live."""
    cfg = Config.load(config_path)
    cfg.source.kind = "file"
    cfg.source.uri = video
    cfg.source.loop = loop
    if srt:
        cfg.telemetry.kind = "srt"
        cfg.telemetry.srt_path = srt
    cfg = _apply_common(cfg, brain, control, speak, window, classes, track, bridge_url)
    Pipeline(cfg).run()


@cli.command()
@click.option("--source", "uri", default="rtmp://localhost:1935/live/mini3",
              show_default=True, help="RTMP/RTSP URL of the drone feed.")
@click.option("--fps-limit", type=float, default=None,
              help="Cap processed FPS to reduce latency/CPU.")
@_with_common
def copilot(uri, fps_limit, config_path, brain, control, speak, window, classes, track, bridge_url) -> None:
    """Live AI co-pilot over the drone's RTMP feed."""
    cfg = Config.load(config_path)
    cfg.source.kind = "rtmp"
    cfg.source.uri = uri
    cfg.source.fps_limit = fps_limit
    cfg = _apply_common(cfg, brain, control, speak, window, classes, track, bridge_url)
    click.echo(f"co-pilot listening on {uri} … press q in the window to stop")
    Pipeline(cfg).run()


@cli.command()
@click.argument("path", type=click.Path(exists=True))
@click.option("-o", "--output", default=None, help="Output file (default <path>/stitched.mp4).")
@click.option("--reencode", is_flag=True, help="Force re-encode instead of fast stream-copy.")
def stitch(path, output, reencode) -> None:
    """Stitch a run's highlight clips (or any folder of mp4s) into one video."""
    from dronemind.io.stitch import find_clips, stitch as do_stitch

    src = Path(path)
    clips = find_clips(src)
    if not clips:
        raise click.ClickException(f"no .mp4 clips found under {src}")
    out = Path(output) if output else (
        src / "stitched.mp4" if src.is_dir() else src.with_name("stitched.mp4")
    )
    click.echo(f"stitching {len(clips)} clips …")
    do_stitch(clips, out, reencode=reencode)
    click.echo(f"done → {out}")


if __name__ == "__main__":
    cli()
