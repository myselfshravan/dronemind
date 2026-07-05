from pathlib import Path

from dronemind.telemetry.srt import SrtTelemetry, parse_srt

FIX = Path(__file__).parent / "fixtures" / "sample.SRT"


def test_parse_extracts_all_blocks():
    states = parse_srt(FIX)
    assert len(states) == 3
    assert [round(s.timestamp) for s in states] == [0, 1, 2]


def test_parse_fields():
    first = parse_srt(FIX)[0]
    assert first.latitude == 12.971599
    assert first.longitude == 77.594566
    assert first.rel_altitude_m == 1.5
    assert first.abs_altitude_m == 812.3
    assert first.iso == 100
    assert first.shutter == "1/500.0"
    assert first.fnum == 1.7


def test_telemetry_nearest_preceding_lookup():
    tel = SrtTelemetry(FIX)
    assert len(tel) == 3
    # before the first sample -> clamp to first
    assert tel.at(-1.0).rel_altitude_m == 1.5
    # between samples -> take the preceding one
    assert tel.at(1.5).rel_altitude_m == 8.2
    # after the last -> last sample
    assert tel.at(99.0).rel_altitude_m == 15.4
