from __future__ import annotations

from dronemind.config import ControlConfig, TelemetryConfig
from dronemind.telemetry import build_telemetry
from dronemind.telemetry.live import LiveTelemetry, drone_state_from_json

from fake_bridge import FakeBridge


def test_parses_full_contract():
    d = drone_state_from_json({
        "timestamp": 12.5, "latitude": 12.9, "longitude": 77.6, "rel_altitude_m": 4,
        "abs_altitude_m": 900.0, "speed_mps": 1.2, "heading_deg": 90.0,
        "battery_pct": 76.0, "dist_from_home_m": 33.0,
        "armed": True, "telemetry_age_s": 0.1, "home_set": True,
    })
    assert d.timestamp == 12.5
    assert d.rel_altitude_m == 4.0
    assert d.battery_pct == 76.0
    assert d.dist_from_home_m == 33.0


def test_old_bridge_and_nulls_parse_as_unknown():
    d = drone_state_from_json({"timestamp": 1.0, "battery_pct": 50, "dist_from_home_m": None})
    assert d.battery_pct == 50.0
    assert d.dist_from_home_m is None
    assert d.latitude is None


def test_junk_values_are_ignored():
    d = drone_state_from_json({"battery_pct": "lots", "heading_deg": True})
    assert d.battery_pct is None
    assert d.heading_deg is None
    assert d.timestamp == 0.0


def test_live_telemetry_reads_the_bridge():
    with FakeBridge() as b:
        b.telemetry = {"timestamp": 3.0, "rel_altitude_m": 7.5}
        t = build_telemetry(TelemetryConfig(kind="live"), ControlConfig(bridge_url=b.url))
        assert isinstance(t, LiveTelemetry)
        d = t.at(0.0)
        assert d is not None and d.rel_altitude_m == 7.5
        b.telemetry_down = True
        assert t.at(0.0) is None
