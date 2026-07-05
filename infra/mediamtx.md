# Live feed: DJI Mini 3 → local RTMP → dronemind

The drone can't be pulled from directly, but **DJI Fly can push an RTMP stream**
to a server you run. We use [MediaMTX](https://github.com/bluenviron/mediamtx) —
a single Go binary that ingests RTMP and re-serves it — because it's far simpler
than building NGINX-RTMP.

## 1. Run the server

```bash
# macOS (Apple Silicon)
brew install mediamtx        # or grab a release binary into ./infra/
mediamtx                     # listens on :1935 (RTMP) by default
```

MediaMTX accepts any stream path out of the box, so `rtmp://<ip>:1935/live/mini3`
just works — no config needed for a first run.

## 2. Find your laptop's LAN IP

```bash
ipconfig getifaddr en0       # e.g. 192.168.1.42
```

The phone/RC and the laptop must be on the **same network** (or the phone must be
able to reach the laptop — hotspot from the laptop also works).

## 3. Point DJI Fly at it

On the RC / phone running DJI Fly:

> GO FLY → **Transmission** → **Live Streaming Platforms** → **RTMP**

Set the address to (note the `/` between host and stream key):

```
rtmp://192.168.1.42:1935/live/mini3
```

Pick a bitrate (Android caps at ~5 Mbps) and tap **Start**.

## 4. Fly with the co-pilot

```bash
uv run dronemind copilot --source rtmp://localhost:1935/live/mini3
```

## Notes / gotchas

- **Latency** is ~1–3 s over RTMP. Perfect for advisory guidance; too laggy for
  tight closed-loop control (that's why autonomy uses the on-device MSDK feed —
  see `../bridge-android/`).
- **Controller**: RTMP livestream needs the RC-N1 (or RC-N2/N3). Screen-based
  DJI RC / RC 2 may require a mic inserted and a firmware ≥ V1.15.8.
- **Quick test without the drone**: push any file to the server and pull it back —
  `ffmpeg -re -stream_loop -1 -i clip.mp4 -c copy -f flv rtmp://localhost:1935/live/mini3`
  then run `dronemind copilot`.
