"""Wire the seams by hand and confirm they cooperate — no torch, no hardware."""

from dronemind.brain.advisory import AdvisoryBrain
from dronemind.brain.rules import RuleBrain
from dronemind.config import BrainConfig, SafetyConfig, WorldConfig
from dronemind.control.sim import SimController
from dronemind.types import BBox, Detection, Frame, IntentType, Perception, Severity
from dronemind.world import WorldModel

W, H = 320, 240


def _perc(cx_frac, t, tid=1, label="person"):
    cx, cy = cx_frac * W, H / 2
    return Perception(
        frame_index=int(t * 30), timestamp=t, source="t",
        detections=[Detection(label, 0.9, BBox(cx - 20, cy - 30, cx + 20, cy + 30), 0, tid)],
    )


def test_rule_brain_drives_sim_to_track_offcenter_subject():
    wm = WorldModel(WorldConfig())
    brain = RuleBrain(BrainConfig())
    ctrl = SimController(SafetyConfig(require_arm=True))
    ctrl.arm()

    # subject sitting to the right of center -> expect a yaw-right MOVE, heading grows
    for t in (0.0, 0.1, 0.2, 0.3):
        world = wm.update(_perc(0.8, t), W, H, ctrl.state())
        decision = brain.decide(world)
        ctrl.execute(decision.intent, world)

    assert decision.intent.type == IntentType.MOVE
    assert ctrl.state().heading_deg > 0  # sim actually turned toward the subject


def test_sim_low_battery_triggers_rth_via_safety():
    wm = WorldModel(WorldConfig())
    brain = RuleBrain(BrainConfig())
    ctrl = SimController(SafetyConfig(require_arm=False, min_battery_pct=99.9))
    world = wm.update(_perc(0.8, 0.0), W, H, ctrl.state())
    ctrl.execute(brain.decide(world).intent, world)  # first tick sets clock
    world = wm.update(_perc(0.8, 1.0), W, H, ctrl.state())
    ctrl.execute(brain.decide(world).intent, world)
    assert ctrl.last_violations  # battery below threshold was flagged


def test_advisory_brain_warns_when_subject_at_edge():
    wm = WorldModel(WorldConfig())
    brain = AdvisoryBrain(BrainConfig(cooldown_s=0.0))
    world = wm.update(_perc(0.02, 0.0), W, H)  # jammed against left edge
    decision = brain.decide(world)
    assert decision.intent.type == IntentType.NONE  # advisory never controls
    assert any(g.severity == Severity.WARN for g in decision.guidance)
