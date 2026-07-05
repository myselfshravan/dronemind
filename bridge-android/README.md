# dronemind-bridge — Android MSDK Virtual-Stick bridge (T2)

A thin Kotlin app that connects to a **DJI Mini 3** over **MSDK V5** and exposes a
tiny HTTP contract so the Python `VirtualStickController` can fly it. All the
perception/reasoning stays on the laptop; this app is a *dumb, safe command
executor* with its own on-device safety rails.

Built fresh (not the giant DJI UXSDK sample), but every MSDK symbol here was
verified against `dji-sdk/Mobile-SDK-Android-V5`.

## The HTTP contract (served on the phone at `:8790`)

| Method / path   | Body                                    | Effect |
|-----------------|-----------------------------------------|--------|
| `GET  /telemetry` | —                                     | current `DroneState` JSON |
| `POST /arm`       | `{}`                                  | enable virtual stick + advanced mode |
| `POST /command`   | intent `{type,vx,vy,vz,yaw_rate}`     | applied for one tick (re-sent at 10 Hz) |
| `POST /takeoff`   | `{}`                                  | auto-takeoff |
| `POST /land`      | `{}`                                  | auto-landing |
| `POST /rth`       | `{}`                                  | return to home / abort |

## Video — the app streams it (no DJI Fly)

DJI Fly and this app can't both hold the drone at once, so the bridge provides the
video itself: on aircraft-connect it uses MSDK's `LiveStreamManager` to push **RTMP
to your laptop's mediamtx** (`LAPTOP_RTMP` in local.properties, default the Mac's
LAN IP). The laptop's dronemind reads `rtmp://localhost:1935/live/mini3` exactly as
before — so **one app gives you video + control together**, and there's no RTMP to
type into DJI Fly.

## Prerequisites (one-time)

1. **DJI Developer app + Aircraft App Key** — at [developer.dji.com](https://developer.dji.com):
   create an app, choose type **Mobile SDK**, and set **Package Name = `com.dronemind`**
   (must match `applicationId` in `app/build.gradle`). Copy the generated **App Key**.
2. **Android Studio** (current version is fine).
3. **RC-N1** controller + your Android phone (Android 7+/64-bit).

## Build & install

```bash
# 1. put your key where the build can read it (git-ignored)
cp local.properties.example local.properties
#    edit local.properties -> DJI_API_KEY=your_real_key

# 2. open this folder in Android Studio -> let it sync (it creates the Gradle wrapper)
#    then Run ▶ onto your phone over USB.
# (CLI alternative, once a wrapper exists: ./gradlew installDebug)
```

On first launch, grant the location/phone permissions. The screen shows MSDK
status; plug the phone into the RC-N1 (drone + RC powered on) and it should print
**"aircraft connected ✓"** and **"bridge: http://<phone-ip>:8790"**.

## Staged flight test — do these IN ORDER

Never jump to step 5. Each step earns the next.

1. **Telemetry only.** Drone on the ground, props on is fine. On the laptop:
   ```
   curl http://<phone-ip>:8790/telemetry
   ```
   You should see real battery/altitude/GPS. This proves registration + connection.

2. **Props OFF — control path.** Remove the propellers. Tap **TAKEOFF** is NOT
   needed; instead arm + nudge:
   ```
   curl -X POST http://<phone-ip>:8790/arm
   curl -X POST http://<phone-ip>:8790/command -d '{"type":"yaw","yaw_rate":20}'
   ```
   Motors should spin/yaw-try. Confirms the virtual-stick pipe end to end. `POST /rth`
   or just stop sending (deadman stops it in <1 s).

3. **Props on, hover.** Wide open space, hand on the RC. Tap **TAKEOFF** on the
   phone. It should hover. Send `{"type":"hover"}` from the laptop — stays put.

4. **Manual nudges.** Send small `move` commands (`vx:0.5` etc.) and confirm the
   drone responds sanely and the geofence/altitude caps hold.

5. **Full autonomy.** Point the laptop's dronemind at it:
   ```
   uv run --extra yolo dronemind copilot --source rtmp://localhost:1935/live/mini3 \
       --brain rules --control virtualstick
   ```
   Now the RuleBrain centers the subject by commanding the drone. Keep the RC in
   hand — the physical sticks always override.

## Safety (enforced on-device, always)

`OnboardSafety` clamps speed/yaw, holds an altitude ceiling and a geofence radius
(from takeoff point), forces **RTH on low battery**, and a **deadman** timer stops
motion within ~0.7 s and RTHs if the laptop goes quiet. The big red button RTHs
immediately. The Mini 3 has **no obstacle avoidance** in virtual-stick mode — fly
with clearance.

## Notes

- `MSDK_VERSION` is set in `gradle.properties` (default 5.15.0). Bump if needed.
- If `com.secneo.sdk.Helper` fails to resolve, your MSDK version renamed it to
  `com.cySdkyc.clx.Helper` — swap the import in `BridgeApplication.kt`.
- A couple of MSDK call sites are marked `VERIFY` in comments — Android Studio
  will flag any that drifted in your exact version; the fix is always a rename.
