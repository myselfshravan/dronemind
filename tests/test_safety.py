from dronemind.config import SafetyConfig
from dronemind.control.safety import Safety
from dronemind.types import DroneState, Intent, IntentType


def move(**params):
    return Intent(IntentType.MOVE, params=params)


def test_non_motion_passes_through():
    s = Safety(SafetyConfig())
    intent = Intent(IntentType.HOLD)
    result = s.review(intent, None, armed=True)
    assert result.intent is intent
    assert not result.modified


def test_unarmed_motion_downgraded_to_hover():
    s = Safety(SafetyConfig(require_arm=True))
    result = s.review(move(vx=1.0), None, armed=False)
    assert result.intent.type == IntentType.HOVER
    assert "not armed" in result.violations


def test_speed_and_yaw_clamped():
    s = Safety(SafetyConfig(max_speed_mps=2.0, max_yaw_rate_dps=30.0, require_arm=False))
    result = s.review(move(vx=10.0, yaw_rate=90.0), None, armed=True)
    assert result.intent.params["vx"] == 2.0
    assert result.intent.params["yaw_rate"] == 30.0
    assert result.modified


def test_low_battery_forces_rth():
    s = Safety(SafetyConfig(min_battery_pct=20.0, require_arm=False))
    drone = DroneState(timestamp=0.0, battery_pct=12.0)
    result = s.review(move(vx=1.0), drone, armed=True)
    assert result.intent.type == IntentType.RTH


def test_altitude_ceiling_blocks_climb():
    s = Safety(SafetyConfig(max_altitude_m=50.0, require_arm=False))
    drone = DroneState(timestamp=0.0, rel_altitude_m=50.0)
    result = s.review(move(vz=2.0), drone, armed=True)
    assert result.intent.params["vz"] == 0.0
    assert any("altitude" in v for v in result.violations)


def test_stale_link_forces_rth():
    s = Safety(SafetyConfig(link_timeout_s=1.0, require_arm=False))
    result = s.review(move(vx=1.0), None, armed=True, link_age_s=1.5)
    assert result.intent.type == IntentType.RTH
    assert result.intent.reason == "link stale"


def test_fresh_link_passes():
    s = Safety(SafetyConfig(link_timeout_s=1.0, require_arm=False))
    result = s.review(move(vx=1.0), None, armed=True, link_age_s=0.2)
    assert result.intent.type == IntentType.MOVE


def test_no_link_age_skips_the_check():
    s = Safety(SafetyConfig(require_arm=False))
    result = s.review(move(vx=1.0), None, armed=True)
    assert result.intent.type == IntentType.MOVE


def test_distance_limit_forces_rth():
    s = Safety(SafetyConfig(max_distance_m=100.0, require_arm=False))
    far = DroneState(timestamp=0.0, dist_from_home_m=101.0)
    near = DroneState(timestamp=0.0, dist_from_home_m=99.0)
    assert s.review(move(vx=1.0), far, armed=True).intent.type == IntentType.RTH
    assert s.review(move(vx=1.0), near, armed=True).intent.type == IntentType.MOVE


def test_rth_rails_apply_even_when_disarmed():
    s = Safety(SafetyConfig(link_timeout_s=1.0))
    result = s.review(move(vx=1.0), None, armed=False, link_age_s=5.0)
    assert result.intent.type == IntentType.RTH
