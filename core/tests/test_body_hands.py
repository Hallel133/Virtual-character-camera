import math

import numpy as np
from helpers import flat_hand, pose

from vtrack.mathx import q_angle, q_rotate
from vtrack.pipeline import compose_world
from vtrack.solve.body import BodySolver, local_from_world
from vtrack.solve.hands import solve_hand

X, Y, Z = np.eye(3)


def world(**kw):
    pts, vis = pose(**kw)
    return BodySolver().solve(pts, vis, full=True)


def test_tpose_is_rest():
    w = world()
    for bone in (
        "hips",
        "spine",
        "chest",
        "leftUpperArm",
        "leftLowerArm",
        "rightUpperArm",
        "rightLowerArm",
        "leftUpperLeg",
        "rightLowerLeg",
    ):
        assert q_angle(w[bone]) < 1e-3, bone


def test_arms_down():
    w = world(arm_left=([0, -0.28, 0], [0, -0.25, 0]), arm_right=([0, -0.28, 0], [0, -0.25, 0]))
    assert np.allclose(q_rotate(w["leftUpperArm"], X), -Y, atol=1e-6)
    assert np.allclose(q_rotate(w["rightUpperArm"], -X), -Y, atol=1e-6)


def test_elbow_bent_forward():
    # Upper arm out to the side, forearm pointing at the camera (+Z).
    w = world(arm_left=([0.28, 0, 0], [0, 0, 0.25]))
    assert np.allclose(q_rotate(w["leftLowerArm"], X), Z, atol=1e-6)
    local = local_from_world(w)
    assert math.isclose(q_angle(local["leftLowerArm"]), math.pi / 2, abs_tol=1e-6)
    # elbow is a hinge: the upper arm keeps its rest direction
    assert np.allclose(q_rotate(w["leftUpperArm"], X), X, atol=1e-6)


def test_local_world_roundtrip():
    w = world(arm_left=([0.1, 0.2, 0.15], [0.0, 0.1, 0.2]))
    local = local_from_world(w)
    for bone in ("leftUpperArm", "leftLowerArm"):
        assert abs(abs(float(np.dot(compose_world(local, bone), w[bone]))) - 1) < 1e-6


def test_torso_yaw():
    pts, vis = pose()
    # rotate shoulders: left shoulder moves towards the camera
    from vtrack.solve.rig import P

    pts[P.L_SHOULDER, 2] -= 0.1  # mp z towards camera is negative
    pts[P.R_SHOULDER, 2] += 0.1
    w = BodySolver().solve(pts, vis, full=False)
    # chest +X (left) now points partly forward (+Z): a negative yaw
    assert q_rotate(w["chest"], X)[2] > 0.3


def test_knee_bends_backwards():
    w = world(legs=([0, -0.42, 0], [0, 0, -0.42]))  # shin points backwards (-Z)
    assert np.allclose(q_rotate(w["leftLowerLeg"], -Y), -Z, atol=1e-6)


def test_flat_hand_rest():
    for side in ("left", "right"):
        hand_w, local = solve_hand(flat_hand(side), side)
        assert q_angle(hand_w) < 1e-3, side
        for name in ("IndexProximal", "MiddleIntermediate", "LittleDistal"):
            assert q_angle(local[side + name]) < 1e-3, (side, name)


def test_finger_curl():
    for side in ("left", "right"):
        _, local = solve_hand(flat_hand(side, curl_index_deg=60), side)
        q = local[f"{side}IndexIntermediate"]
        assert math.isclose(math.degrees(q_angle(q)), 60, abs_tol=0.5)
        # curling moves the finger towards the palm (-Y)
        rest = X if side == "left" else -X
        assert q_rotate(q, rest)[1] < -0.5


def test_fist_curls_every_joint():
    from helpers import to_mp

    from vtrack.solve.rig import HAND_CHAINS

    side = "left"
    pts = flat_hand(side)
    av = np.column_stack([pts[:, 0], -pts[:, 1], -pts[:, 2]])
    for finger in ("Index", "Middle", "Ring", "Little"):
        mcp, pip, dip, tip = HAND_CHAINS[finger]
        # each joint bends 80 degrees further towards the palm
        pos = av[mcp].copy()
        for k, idx in enumerate((pip, dip, tip)):
            a = np.radians(80 * k)
            pos = pos + 0.03 * np.array([np.cos(a), -np.sin(a), 0])
            av[idx] = pos
    _, local = solve_hand(to_mp(av), side)
    for name, want in (("Proximal", 0), ("Intermediate", 80), ("Distal", 80)):
        got = math.degrees(q_angle(local[f"{side}Index{name}"]))
        assert math.isclose(got, want, abs_tol=0.5), (name, got)
