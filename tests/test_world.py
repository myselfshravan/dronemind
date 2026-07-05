from dronemind.config import WorldConfig
from dronemind.types import BBox, Detection, Perception
from dronemind.world import WorldModel

W, H = 640, 480


def det(cx_frac, cy_frac, *, label="person", tid=1, size=60):
    cx, cy = cx_frac * W, cy_frac * H
    half = size / 2
    return Detection(
        label=label,
        confidence=0.9,
        bbox=BBox(cx - half, cy - half, cx + half, cy + half),
        track_id=tid,
    )


def perc(dets, t=0.0):
    return Perception(frame_index=int(t * 30), timestamp=t, source="test", detections=dets)


def test_centered_subject():
    wm = WorldModel(WorldConfig())
    state = wm.update(perc([det(0.5, 0.5)]), W, H)
    assert state.facts["subject_present"] is True
    assert state.facts["subject_centered"] is True
    assert state.facts["subject_at_edge"] is False


def test_offcenter_and_edge():
    wm = WorldModel(WorldConfig())
    state = wm.update(perc([det(0.03, 0.5)]), W, H)  # hard against left edge
    dx, _ = state.facts["subject_offset"]
    assert dx < 0  # left of center
    assert state.facts["subject_centered"] is False
    assert state.facts["subject_at_edge"] is True


def test_drifting_detected_from_velocity():
    wm = WorldModel(WorldConfig())
    wm.update(perc([det(0.5, 0.5)], t=0.0), W, H)
    state = wm.update(perc([det(0.7, 0.5)], t=0.1), W, H)  # 128px in 0.1s = 1280px/s
    assert state.facts["subject_drifting"] is True


def test_new_object_only_reported_once():
    wm = WorldModel(WorldConfig())
    s1 = wm.update(perc([det(0.5, 0.5, tid=7)], t=0.0), W, H)
    assert "person" in s1.facts["new_labels"]
    s2 = wm.update(perc([det(0.5, 0.5, tid=7)], t=0.1), W, H)
    assert s2.facts["new_labels"] == []


def test_counts_by_label():
    wm = WorldModel(WorldConfig())
    state = wm.update(
        perc([det(0.3, 0.5, tid=1), det(0.6, 0.5, tid=2), det(0.8, 0.5, label="car", tid=3)]),
        W, H,
    )
    assert state.facts["counts_by_label"] == {"person": 2, "car": 1}
    assert state.facts["object_count"] == 3


def test_stale_tracks_expire():
    wm = WorldModel(WorldConfig(max_track_age_s=1.0))
    wm.update(perc([det(0.5, 0.5, tid=1)], t=0.0), W, H)
    # much later, a different object; the old track should have expired
    state = wm.update(perc([det(0.5, 0.5, tid=2)], t=5.0), W, H)
    ids = {t.track_id for t in state.tracks}
    assert ids == {2}
