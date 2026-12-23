# dronemind

[![CI](https://github.com/myselfshravan/dronemind/actions/workflows/ci.yml/badge.svg)](https://github.com/myselfshravan/dronemind/actions/workflows/ci.yml)

Turn a DJI Mini 3 into an AI agent. It watches its own video feed, decides what to do, and can fly itself to follow a subject. The runtime brain is swappable, so it can be YOLO, a big vision language model, or plain rules.

![DroneMind's detector following a person from the drone's camera at dusk](docs/media/person-tracking.gif)

There is a longer story in [BLOG.md](BLOG.md), and the roadmap lives in [TODO.md](TODO.md).

```
video  ->  perception  ->  world model  ->  brain  ->  controller  ->  drone
 RTMP/file  YOLO / VLM     tracks + facts   advisory   advisory / sim /
                                            follow      virtualstick (+ safety)
```

Every stage is an interface, so the same pipeline runs three ways without changing the middle:

1. Offline on a recorded clip. Zero hardware. Great for dev and tests.
2. Live as an advisory co-pilot on the drone's RTMP feed. It draws boxes and coaches you while you fly.
3. Autonomous. It commands the aircraft through an Android bridge and follows a person on its own.

## Quickstart

```bash
uv sync                       # light base install, no torch
uv run pytest                 # fast, torch free

uv sync --extra yolo          # add real time detection
uv run --extra yolo dronemind offline path/to/clip.mp4   # run it on a recording
```

Try the full autonomy loop safely against a simulated drone:

```bash
uv run --extra yolo dronemind offline clip.mp4 --brain follow --track person --control sim
```

The follow brain locks onto a person and drives a fake drone to keep them framed. Every command is clamped by the safety layer. Nothing spins.

## Live co-pilot

1. Run a local RTMP server. See [infra/mediamtx.md](infra/mediamtx.md).
2. In DJI Fly, point the RTMP live stream at your laptop, then run:

```bash
uv run --extra yolo dronemind copilot --source rtmp://localhost:1935/live/mini3
```

You get a live window with boxes, ids, and a heads up display. Add `--speak` if you want spoken guidance, or `--classes person,car` to filter what it shows.

## Autonomy

Real flight needs the Android bridge in [bridge-android/](bridge-android/), which talks to the drone over DJI's Mobile SDK v5. Once the bridge app is connected and streaming:

```bash
uv run --extra yolo dronemind copilot \
  --source rtmp://localhost:1935/live/mini3 \
  --brain follow --track person \
  --control virtualstick --bridge-url http://<phone-ip>:8790
```

Do the staged test in the bridge readme first. Start with `--control sim`, then props off, then a low hover with your hand on the controller. The Mini 3 has no obstacle avoidance in this mode, so fly with clearance.

## Highlight reels

The co-pilot auto saves a short clip whenever something notable happens. Stitch a whole run into one video:

```bash
uv run dronemind stitch runs/<run-name>
```

It also works on any folder of mp4 files. Uses ffmpeg stream copy, so it is instant and lossless.

## How it is built

- `dronemind/types.py` is the shared vocabulary. Every stage speaks only these types.
- `dronemind/config.py` picks which implementation fills each stage.
- Each stage is its own subpackage with a base interface and a `build_*` factory:
  - `sources/` file and rtmp video
  - `perception/` YOLO detector, optional vision language model
  - `world/` fuses detections into tracks and derived facts
  - `brain/` advisory, follow, rules, and an llm planner stub
  - `control/` advisory, sim, and the virtual stick bridge client, all behind a safety envelope
  - `telemetry/` parse the SRT sidecar or read live telemetry
- `io/` draws the overlay, speaks, records clips, and stitches them
- `bridge-android/` is the Kotlin app that actually flies the drone

Adding a new model is one file that returns the shared type, plus one line in that stage's factory. The pipeline never changes.

## Safety

Autonomy flies a real aircraft. The controller only moves when armed, clamps speed and yaw, holds an altitude ceiling and a geofence, returns home on low battery, and stops within about a second if the laptop goes quiet. The Android bridge enforces its own rails on top of that. You are still the pilot in command. Keep a hand on the sticks.

## Requirements

- Python 3.13 and uv
- ffmpeg
- For detection, the `yolo` extra which pulls torch
- For live video, a DJI Mini 3 and a local RTMP server
- For autonomy, Android Studio or the command line SDK tools, a DJI developer app key, and the RC-N1 controller

## License

[MIT](LICENSE)
