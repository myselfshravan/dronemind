# dronemind

A model-agnostic **DJI Mini 3 agent platform**: a flying camera in a
*perceive → reason → act* loop. Every stage is a swappable interface, so the
runtime AI stack is free (YOLO, a VLM, rules, an LLM planner) — and the same
code runs offline on a recorded clip, live as an advisory co-pilot, or (T2) as
real autonomous flight.

## The one idea

```
VideoSource → Perceptor → WorldModel → Brain → Controller
```

The pipeline (`dronemind/pipeline.py`) never knows which implementation sits
behind a seam. That is the whole design. **Adding a model = one new file that
returns the shared type + one line in that seam's `build_*` factory.** No
pipeline edits, ever.

## Layout

- `types.py` — the shared vocabulary (`Frame`, `Detection`, `Perception`,
  `WorldState`, `Intent`, `Guidance`, `DroneState`, …). Every seam speaks only these.
- `config.py` — pydantic config picking the impl + params for each seam. A file
  is optional; `Config()` is a working default.
- Each seam is a subpackage with a `base.py` (ABC) + impls + a `build_*` factory:
  - `sources/` — `FileSource` (offline/tests), `RtmpSource` (live).
  - `perception/` — `YoloPerceptor` (workhorse, `yolo` extra), `VlmPerceptor`
    (throttled, background thread; providers under `vlm_clients/`).
  - `world/` — `WorldModel`: fuses detections over time into tracks + derived
    `facts` (centered/drifting/at-edge/new-object). Pure, fully tested.
  - `brain/` — `AdvisoryBrain` (T1: guidance, no control), `RuleBrain`
    (proportional centering → real intents), `LlmPlannerBrain` (T3 stub).
  - `control/` — `AdvisoryController` (no-op), `SimController` (virtual drone
    for testing autonomy), `VirtualStickController` (T2 bridge client) + the
    `Safety` envelope every real motion intent must pass.
  - `telemetry/` — `SrtTelemetry` (parse the .SRT sidecar), `LiveTelemetry` (T2).
- `io/` — `overlay` (HUD), `Speaker` (macOS `say`, non-blocking), `Recorder`
  (JSONL event log + auto-clipped highlights).
- `bridge-android/` — the T2 Kotlin MSDK Virtual-Stick bridge. Built and hovered once;
  its HTTP contract is in `bridge-android/README.md`. Pure logic (`Deadman`,
  `OnboardSafety`, `http/Contract`) has JVM tests under `app/src/test/`.
- `schema/` — JSON contracts for the event log + control intent.
- `infra/mediamtx.md` — run the local RTMP server + DJI Fly setup.

## Conventions

- Python 3.13 + `uv`. Run everything via `uv run` from the repo root.
- **Base install is light and torch-free**; heavy/situational deps are extras
  (`yolo`, `vlm`, `dashboard`) imported lazily inside their impl. Tests never
  need them (a `FakePerceptor` stands in — see `tests/conftest.py`).
- `world`, `brain`, `control/safety` are pure + deterministic + unit-tested.
- **Safety is non-optional** on any real controller: arm-gating, velocity/yaw
  clamps, altitude/battery limits, RTH on danger. The Android bridge enforces
  its own rails too (defence in depth).
- Never fabricate: overlays/logs show only real detections + real telemetry.

## Commands

```bash
uv sync                     # light base (offline dev + tests)
uv sync --extra yolo        # add real-time detection (pulls torch)
uv run pytest               # world / safety / srt / integration / pipeline
uv run dronemind offline clip.mp4 --srt clip.SRT      # recorded, no hardware
uv run dronemind copilot --source rtmp://localhost:1935/live/mini3   # live
```

Brain/controller are `--brain {advisory|rules|llm_planner}` ×
`--control {advisory|sim|virtualstick}`. `rules`+`sim` runs the full autonomy
loop safely with a virtual drone.

## Roadmap

- **T1 (now)** — live advisory co-pilot over RTMP + offline analysis.
- **T2** — build `bridge-android/`, wire `VirtualStickController`; "orbit that",
  "follow the red jacket" via `RuleBrain`.
- **T3** — `LlmPlannerBrain`: natural-language goals → intents; post-flight
  semantic diff, 3D/photogrammetry.
