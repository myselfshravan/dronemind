"""VirtualStickController against a fake bridge: the laptop half of the T2
control contract. No hardware, loopback only."""

from __future__ import annotations

import socket

import pytest

from dronemind.config import ControlConfig, SafetyConfig
from dronemind.control.virtualstick import VirtualStickController
from dronemind.types import Intent, IntentType, WorldState

from fake_bridge import FakeBridge

MOVE = Intent(IntentType.MOVE, params={"vx": 1.0})
WORLD = WorldState(timestamp=0.0, frame_width=320, frame_height=240)


class Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def bridge():
    with FakeBridge() as b:
        yield b


def make(url: str, clock: Clock | None = None, **safety) -> VirtualStickController:
    cfg = ControlConfig(kind="virtualstick", bridge_url=url, safety=SafetyConfig(**safety))
    return VirtualStickController(cfg, clock=clock or Clock())


def dead_url() -> str:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()  # nothing listens here now
    return f"http://127.0.0.1:{port}"


def test_arm_success_then_motion_is_sent(bridge):
    c = make(bridge.url)
    c.arm()
    assert c.armed
    c.execute(MOVE, WORLD)
    assert bridge.commands()[-1] == {"type": "move", "vx": 1.0}


def test_refused_arm_stays_disarmed_and_hovers(bridge):
    bridge.arm_succeeds = False
    c = make(bridge.url)
    c.arm()
    assert not c.armed
    c.execute(MOVE, WORLD)
    assert bridge.commands()[-1]["type"] == "hover"
    assert "not armed" in c.last_violations


def test_unreachable_bridge_arm_stays_disarmed():
    c = make(dead_url())
    c.arm()
    assert not c.armed
    c.execute(MOVE, WORLD)  # must not raise
    assert c.state() is None


def test_bridge_reporting_disarmed_mid_run_downgrades_to_hover(bridge):
    c = make(bridge.url)
    c.arm()
    c.execute(MOVE, WORLD)
    assert bridge.commands()[-1]["type"] == "move"
    bridge.armed = False  # pilot touched the sticks, virtual stick dropped
    c.execute(MOVE, WORLD)
    assert bridge.commands()[-1]["type"] == "hover"
    assert "/rth" not in bridge.paths()
    bridge.armed = True   # bridge re-armed (e.g. after takeoff)
    c.execute(MOVE, WORLD)
    assert bridge.commands()[-1]["type"] == "move"


def test_old_bridge_without_armed_field_trusts_local_state(bridge):
    bridge.report_armed = False
    c = make(bridge.url)
    c.arm()
    c.execute(MOVE, WORLD)
    assert bridge.commands()[-1]["type"] == "move"


def test_stale_phone_telemetry_posts_rth(bridge):
    c = make(bridge.url, link_timeout_s=1.0)
    c.arm()
    bridge.telemetry["telemetry_age_s"] = 2.5
    c.execute(MOVE, WORLD)
    assert bridge.paths()[-1] == "/rth"
    assert not c.armed


def test_stale_phone_telemetry_on_the_ground_is_ignored(bridge):
    c = make(bridge.url, link_timeout_s=1.0)
    c.arm()
    bridge.telemetry.update(rel_altitude_m=0.0, telemetry_age_s=30.0)
    c.execute(MOVE, WORLD)
    assert "/rth" not in bridge.paths()
    assert bridge.commands()[-1]["type"] == "move"


def test_no_good_telemetry_for_too_long_posts_rth(bridge):
    clock = Clock()
    c = make(bridge.url, clock, link_timeout_s=1.0)
    c.arm()
    c.execute(MOVE, WORLD)
    assert bridge.paths()[-1] == "/command"
    bridge.telemetry_down = True
    clock.t += 0.5
    c.execute(MOVE, WORLD)
    assert bridge.paths()[-1] == "/command"  # still inside the timeout
    clock.t += 1.0
    c.execute(MOVE, WORLD)
    assert bridge.paths()[-1] == "/rth"


def test_link_age_not_checked_while_disarmed(bridge):
    clock = Clock()
    c = make(bridge.url, clock, link_timeout_s=1.0)
    bridge.telemetry_down = True
    clock.t += 10
    c.execute(MOVE, WORLD)
    assert "/rth" not in bridge.paths()
    assert bridge.commands()[-1]["type"] == "hover"


def test_too_far_from_home_posts_rth(bridge):
    c = make(bridge.url, max_distance_m=100.0)
    c.arm()
    bridge.telemetry["dist_from_home_m"] = 120.0
    c.execute(MOVE, WORLD)
    assert bridge.paths()[-1] == "/rth"
    assert any("from home" in v for v in c.last_violations)


def test_close_posts_disarm(bridge):
    c = make(bridge.url)
    c.arm()
    c.close()
    assert bridge.paths()[-1] == "/disarm"
    assert not bridge.armed
    assert not c.armed


def test_disarm_does_not_rth(bridge):
    c = make(bridge.url)
    c.arm()
    c.disarm()
    assert "/rth" not in bridge.paths()


def test_mutations_are_posts_only(bridge):
    c = make(bridge.url)
    c.arm()
    c.execute(MOVE, WORLD)
    c.close()
    assert set(bridge.paths("GET")) == {"/telemetry"}
