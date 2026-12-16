"""Untracked limbs go to the idle pose (never the T-pose), and fade there."""

import numpy as np
from helpers import pose

from vtrack.config import TrackerConfig
from vtrack.detect.runner import Detections
from vtrack.mathx import q_angle, q_inv, q_mul
from vtrack.pipeline import Tracker
from vtrack.solve.body import BodySolver
from vtrack.solve.rig import IDLE_POSE, P


def _image_from_world(world: np.ndarray) -> np.ndarray:
    """Rough normalized image coords for synthetic world landmarks (all in frame)."""
    img = np.zeros_like(world)
    img[:, 0] = 0.5 + world[:, 0] * 0.6
    img[:, 1] = 0.5 + world[:, 1] * 0.6
    return img


class FakeDetector:
    def __init__(self):
        self.next = Detections()

    def detect(self, rgb, t_ms, *, pose, pose_full=False, hands=False):
        return self.next

    def close(self):
        pass


def _dets(arm_in_frame=True):
    world, vis = pose(arm_left=([0.0, -0.28, 0.0], [0.0, -0.25, 0.0]))  # left arm hanging down
    img = _image_from_world(world)
    if not arm_in_frame:
        img[[P.L_ELBOW, P.L_WRIST], 1] = 1.2  # below the bottom edge
    return Detections(
        face_blendshapes={},
        face_matrix=np.eye(4),
        pose_image=img,
        pose_world=world,
        pose_visibility=vis,
    )


def _angle_to_idle(frame, bone):
    return q_angle(q_mul(q_inv(IDLE_POSE[bone]), frame.bones[bone]))


def test_body_solver_skips_arm_outside_image():
    world, vis = pose()
    img = _image_from_world(world)
    img[P.L_ELBOW, 0] = 1.1
    w = BodySolver().solve(world, vis, full=False, image_lm=img)
    assert "leftUpperArm" not in w and "rightUpperArm" in w


def test_face_profile_uses_idle_not_tpose():
    fake = FakeDetector()
    fake.next = Detections(face_blendshapes={}, face_matrix=np.eye(4))
    tr = Tracker(TrackerConfig(profile="face"), detector=fake)
    f = tr.process(np.zeros((8, 8, 3), np.uint8), 0.0)
    for bone in ("leftUpperArm", "rightUpperArm", "leftIndexProximal"):
        assert _angle_to_idle(f, bone) < 1e-6, bone
        assert q_angle(f.bones[bone]) > 0.1, bone  # not identity / T-pose


def test_arm_leaving_frame_holds_then_fades_to_idle():
    fake = FakeDetector()
    cfg = TrackerConfig(profile="upper", hold_seconds=0.5, fade_seconds=0.5)
    tr = Tracker(cfg, detector=fake)
    img = np.zeros((8, 8, 3), np.uint8)
    fake.next = _dets(arm_in_frame=True)
    for i in range(10):
        tracked = tr.process(img, i / 30)
    tracked_q = tracked.bones["leftUpperArm"]
    fake.next = _dets(arm_in_frame=False)
    held = tr.process(img, 10 / 30 + 0.3)  # inside the hold window
    assert q_angle(q_mul(q_inv(tracked_q), held.bones["leftUpperArm"])) < 1e-3
    mid = tr.process(img, 10 / 30 + 0.75)  # halfway through the fade
    end = tr.process(img, 10 / 30 + 1.2)  # fully faded
    assert _angle_to_idle(end, "leftUpperArm") < 1e-6
    assert 0 < _angle_to_idle(mid, "leftUpperArm") < _angle_to_idle(held, "leftUpperArm")
    # the other arm stayed tracked the whole time
    assert end.confidence["pose"] == 1.0
