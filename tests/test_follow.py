"""FollowBrain: target selection + center/distance control laws (offline)."""

from dronemind.brain.follow import FollowBrain
from dronemind.config import BrainConfig, WorldConfig
from dronemind.types import BBox, Detection, Perception
from dronemind.world import WorldModel

W, H = 320, 240


def _world(cx_frac, cy_frac, box_h, *, label="person", tid=1, t=0.0):
    cx, cy = cx_frac * W, cy_frac * H
    hw, hh = 20, box_h / 2
    det = Detection(label, 0.9, BBox(cx - hw, cy - hh, cx + hw, cy + hh), 0, tid)
    wm = WorldModel(WorldConfig())
    return wm.update(Perception(0, t, "t", [det]), W, H)


def test_locks_onto_person_and_marks_target():
    brain = FollowBrain(BrainConfig(cooldown_s=0.0))
    world = _world(0.5, 0.5, 0.45 * H)   # centered, right size
    d = brain.decide(world)
    assert world.facts["target_track_id"] == 1
    assert d.intent.type.value == "hold"   # locked, no correction needed


def test_yaws_toward_offcenter_person():
    brain = FollowBrain(BrainConfig(cooldown_s=0.0))
    world = _world(0.8, 0.5, 0.45 * H)     # subject to the right
    d = brain.decide(world)
    assert d.intent.type.value == "move"
    assert d.intent.params["yaw_rate"] > 0  # yaw right toward subject


def test_moves_forward_when_subject_too_small():
    brain = FollowBrain(BrainConfig(cooldown_s=0.0, follow_fill=0.45))
    world = _world(0.5, 0.5, 0.15 * H)     # subject small => far => move forward
    d = brain.decide(world)
    assert d.intent.params["vx"] > 0


def test_ignores_non_target_class():
    brain = FollowBrain(BrainConfig(cooldown_s=0.0, track_class="person"))
    world = _world(0.5, 0.5, 0.5 * H, label="car")  # only a car present
    d = brain.decide(world)
    assert world.facts["target_track_id"] is None
    assert d.intent.type.value == "hover"


def test_any_class_locks_biggest():
    brain = FollowBrain(BrainConfig(cooldown_s=0.0, track_class="any"))
    world = _world(0.5, 0.5, 0.5 * H, label="car")
    d = brain.decide(world)
    assert world.facts["target_track_id"] == 1
