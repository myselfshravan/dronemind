# TODO

Rough roadmap. Loosely ordered by how much I want it.

## Autonomy

- [ ] Natural language goals. Wire up the `llm_planner` brain so I can say "orbit that tree" or "follow the red car" and it turns into flight commands. The interface is already there.
- [ ] Orbit mode. Circle a locked subject at a fixed radius while keeping it centered. Sits right next to the follow brain.
- [ ] Smarter target selection in follow mode. Right now it picks the most prominent person. Let me tap a target, or pick by description.
- [ ] Lead and predict. Follow where the subject is going, not where it was, to fight the video latency.

## Perception

- [ ] On device inference in the bridge app so control does not wait on the RTMP round trip.
- [ ] Vision language model layer for scene understanding and cleverer highlight picking. Client interface exists, providers are stubs.
- [ ] Re identification so a person who leaves and comes back keeps the same id.

## Flying and safety

- [ ] Real flight test log. Nothing past sim and a low hover has happened yet. Write down what actually works on the aircraft.
- [ ] Battery and distance aware return home that leaves margin, not just a hard floor.
- [ ] A proper preflight checklist in the bridge app before it will arm.
- [ ] Known issue: the laptop's virtualstick controller does a blocking GET and POST every tick (0.5 s timeout each). If the bridge stalls, ticks stall for up to a second. It fails safe, since the bridge deadman hovers and then RTHs, but a background telemetry poller would be smoother.
- [ ] Check on the aircraft: does the virtual stick state listener clear `armed` on a stick override, and do DJI key listeners keep firing while the drone sits still? Both are marked VERIFY.

## Interface

- [ ] Web dashboard instead of the OpenCV window. Annotated stream plus a live event feed in the browser.
- [ ] Auto stitch a highlight reel at the end of each copilot session.
- [ ] Save the full annotated video, not just highlights, as an option.

## Housekeeping

- [ ] CI that runs the tests on push.
- [ ] Pick a license. Probably MIT.
- [ ] Confirm the MSDK version bits against a real flight, clean up the VERIFY comments in the bridge.
- [ ] Screenshots and demo clips in the blog and readme.

## Done

- [x] Perceive, reason, act pipeline with swappable stages
- [x] Live co-pilot over RTMP with detection, tracking, and a HUD
- [x] Android MSDK bridge with a small HTTP control API
- [x] Follow a person, center plus hold distance
- [x] Simulator controller so the whole loop is testable with no hardware
- [x] Safety envelope on both the laptop and the phone
- [x] Editable laptop IP on the phone so a changing network needs no rebuild
- [x] Stitch highlight clips into one video
- [x] Bridge contract hardening: deadman counts from arming (no more instant RTH after `/arm`), `/arm` reports real success, `/disarm` hands control back, POST-only mutations, `armed` and link age in telemetry, laptop link-loss and distance rails, working `LiveTelemetry`
