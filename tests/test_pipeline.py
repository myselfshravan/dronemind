"""End-to-end Pipeline.run on a synthetic clip, with a fake perceptor swapped in
for YOLO — verifies the full glue (source -> ... -> recorder) with no torch."""

import json

from dronemind import pipeline as pipeline_mod
from dronemind.config import Config
from dronemind.pipeline import Pipeline


def test_pipeline_runs_and_records(monkeypatch, synthetic_clip, fake_perceptor_cls):
    monkeypatch.setattr(pipeline_mod, "build_perceptor", lambda cfg: fake_perceptor_cls())

    cfg = Config()
    cfg.source.kind = "file"
    cfg.source.uri = str(synthetic_clip)
    cfg.brain.kind = "rules"
    cfg.control.kind = "sim"
    cfg.io.show_window = False
    cfg.io.speak = False
    cfg.io.save_annotated = True

    run_dir = Pipeline(cfg, run_name="test_run").run()

    assert run_dir is not None and run_dir.exists()
    events = (run_dir / "events.jsonl").read_text().strip().splitlines()
    assert len(events) > 10  # most of the ~40 frames logged
    first = json.loads(events[0])
    assert "intent" in first and "guidance" in first
    assert (run_dir / "annotated.mp4").exists()
