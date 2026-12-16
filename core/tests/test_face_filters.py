import math

import numpy as np

from vtrack.config import FilterParams, TrackerConfig
from vtrack.filter.confidence import HoldFade
from vtrack.filter.one_euro import OneEuro, OneEuroQuat
from vtrack.mathx import q_angle, q_from_axis_angle, q_identity, q_to_matrix
from vtrack.profiles import AutoProfile, Profile
from vtrack.solve.body import head_and_neck
from vtrack.solve.face import FaceCalibration, solve_face, swap_sides


def test_identity_matrix_is_neutral_head():
    sol = solve_face({}, np.eye(4), TrackerConfig())
    assert q_angle(sol.head_world) < 1e-9


def test_head_rotation_from_matrix():
    q = q_from_axis_angle(np.array([0, 1.0, 0]), 0.4)
    m = np.eye(4)
    m[:3, :3] = q_to_matrix(q)
    sol = solve_face({}, m, TrackerConfig())
    assert abs(abs(float(np.dot(sol.head_world, q))) - 1) < 1e-9


def test_calibration_removes_neutral_offset():
    q0 = q_from_axis_angle(np.array([1.0, 0, 0]), 0.3)
    m = np.eye(4)
    m[:3, :3] = q_to_matrix(q0)
    calib = FaceCalibration(head=q0, baseline={"mouthSmileLeft": 0.3, "mouthSmileRight": 0.3}, manual=True)
    sol = solve_face({"mouthSmileLeft": 0.3, "mouthSmileRight": 0.3}, m, TrackerConfig(), calib)
    assert q_angle(sol.head_world) < 1e-9
    assert sol.expressions["happy"] < 1e-9


def test_expressions():
    cfg = TrackerConfig()
    e = solve_face({"jawOpen": 0.22, "eyeBlinkLeft": 0.9, "eyeBlinkRight": 0.1}, np.eye(4), cfg).expressions
    assert math.isclose(e["aa"], 0.5, abs_tol=1e-6)  # range 0.04..0.40
    assert e["blinkLeft"] == 1.0 and e["blinkRight"] == 0.0
    assert "jawOpen" in e  # perfect-sync passthrough
    assert all(0.0 <= v <= 1.0 for v in e.values())


def test_gaze_sign():
    # Looking to the user's own left: left eye looks out, right eye looks in.
    bs = {"eyeLookOutLeft": 0.6, "eyeLookInRight": 0.6, "eyeLookUpLeft": 0.4, "eyeLookUpRight": 0.4}
    yaw, pitch = solve_face(bs, np.eye(4), TrackerConfig()).look_at
    assert yaw > 0 and pitch > 0


def test_swap_sides():
    assert swap_sides({"eyeBlinkLeft": 1.0, "jawOpen": 0.5}) == {"eyeBlinkRight": 1.0, "jawOpen": 0.5}


def test_head_neck_split():
    head = q_from_axis_angle(np.array([0, 1.0, 0]), 1.0)
    neck, h = head_and_neck(head, q_identity(), 0.4)
    assert math.isclose(q_angle(neck), 0.4, abs_tol=1e-6)
    assert math.isclose(q_angle(h), 0.6, abs_tol=1e-6)


def test_one_euro_smooths_noise_and_follows_steps():
    rng = np.random.default_rng(1)
    f = OneEuro(FilterParams(1.0, 0.3))
    out = [f(1.0 + rng.normal(0, 0.05), i / 30) for i in range(120)]
    assert np.std(out[30:]) < 0.02
    g = OneEuro(FilterParams(1.0, 0.3))
    vals = [g(0.0 if i < 10 else 1.0, i / 30) for i in range(40)]
    assert vals[-1] > 0.95


def test_quat_filter_hemisphere():
    f = OneEuroQuat(FilterParams(1.0, 0.3))
    q = q_from_axis_angle(np.array([0, 1.0, 0]), 0.5)
    f(q, 0.0)
    out = f(-q, 1 / 30)  # same rotation, opposite sign
    assert q_angle(out) < 0.51


def test_hold_then_fade():
    h = HoldFade(hold=0.5, fade=0.5)
    q = q_from_axis_angle(np.array([1.0, 0, 0]), 1.0)
    h.update(0.0, {"head": q}, {"aa": 1.0})
    assert h.weight(0.4) == 1.0
    bones, vals, w = h.current(0.75)
    assert math.isclose(w, 0.5) and math.isclose(vals["aa"], 0.5)
    assert math.isclose(q_angle(bones["head"]), 0.5, abs_tol=1e-6)
    assert h.weight(1.1) == 0.0


def test_auto_profile_hysteresis():
    a = AutoProfile(up_frames=3, down_frames=2)
    upper = np.zeros(33)
    upper[[11, 12]] = 0.9
    full = np.full(33, 0.9)
    assert [a.update(upper) for _ in range(3)][-1] == Profile.UPPER
    assert [a.update(full) for _ in range(3)][-1] == Profile.FULL
    assert a.update(None) == Profile.FULL  # one bad frame does not drop
    assert a.update(None) == Profile.UPPER


def test_visemes_compete():
    from vtrack.solve.face import VISEMES, compete_visemes

    e = {"aa": 0.8, "ih": 0.0, "ou": 0.4, "ee": 0.1, "oh": 0.0}
    compete_visemes(e, 4.0)
    assert sum(e[k] for k in VISEMES) <= 0.8 + 1e-9
    assert e["aa"] > 0.7 and e["ou"] < 0.1


def test_baseline_removes_resting_bias_keeps_peaks():
    from vtrack.solve.face import BaselineTracker

    b = BaselineTracker(window=10.0)
    rng = np.random.default_rng(0)
    out = None
    for i in range(300):  # 10 s at 30 fps, resting pucker ~0.45 with a few spikes
        t = i / 30
        pucker = 0.45 + rng.normal(0, 0.01) + (0.5 if i % 60 == 0 else 0.0)
        out = b.update({"mouthPucker": pucker, "eyeBlinkLeft": 0.3}, t)
    assert out["mouthPucker"] < 0.05  # resting value now reads as ~0
    assert out["eyeBlinkLeft"] == 0.3  # blinks untouched
    peak = b.update({"mouthPucker": 0.95, "eyeBlinkLeft": 0.3}, 10.1)
    assert peak["mouthPucker"] > 0.85


def test_auto_baseline_fixes_ou_at_rest():
    from vtrack.solve.face import BaselineTracker

    cfg = TrackerConfig()
    b = BaselineTracker()
    e = None
    for i in range(90):
        e = solve_face({"mouthPucker": 0.5}, np.eye(4), cfg, baseline=b, t=i / 30).expressions
    assert e["ou"] < 0.05


def _matrix(rot=None, t=(0.0, 0.0, -60.0)):
    m = np.eye(4)
    if rot is not None:
        m[:3, :3] = q_to_matrix(rot)
    m[:3, 3] = t
    return m


def test_perspective_fix_face_below_camera_looking_at_it():
    from vtrack.mathx import q_from_two_vectors
    from vtrack.solve.face import perspective_fix

    t = np.array([0.0, -20.0, -60.0])  # face below the camera axis
    to_cam = -t / np.linalg.norm(t)
    look_at_camera = q_from_two_vectors(np.array([0, 0, 1.0]), to_cam)  # face turned up towards it
    m = _matrix(look_at_camera, t)
    sol = solve_face({}, m, TrackerConfig(auto_neutral=False))
    assert math.degrees(q_angle(sol.head_world)) < 0.5
    assert q_angle(perspective_fix(_matrix())) < 1e-9  # centred face: no change


def test_auto_neutral_learns_constant_pitch():
    from vtrack.solve.face import NeutralPitch

    cfg = TrackerConfig(perspective_correction=False)
    pitched = q_from_axis_angle(np.array([1.0, 0, 0]), math.radians(-12))  # constantly looking up
    n = NeutralPitch(window=30, max_deg=20)
    sol = None
    for i in range(10 * 30):
        sol = solve_face({}, _matrix(pitched), cfg, neutral=n, t=i / 30)
    assert math.degrees(q_angle(sol.head_world)) < 0.5
    # a nod on top of it still shows
    nod = q_from_axis_angle(np.array([1.0, 0, 0]), math.radians(-12 + 20))
    sol = solve_face({}, _matrix(nod), cfg, neutral=n, t=10.01)
    assert math.isclose(math.degrees(q_angle(sol.head_world)), 20, abs_tol=0.5)
