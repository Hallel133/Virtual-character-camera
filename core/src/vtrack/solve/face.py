"""Face solver: head rotation, VRM expressions and eye gaze.

Input is a MediaPipe FaceLandmarker result reduced to plain data:
- ``blendshapes``: the 52 ARKit-named scores (0..1)
- ``matrix``: the 4x4 facial transformation matrix (canonical face -> camera)

The canonical face model is +Y up and faces +Z with the face's own left at +X,
and the camera space is +X right, +Y up, +Z towards the viewer. That is the
same frame vtrack uses for the avatar, so the matrix rotation is the head's
world rotation directly (the image has already been mirrored if requested).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..config import TrackerConfig
from ..mathx import (
    q_clamp_angle,
    q_from_axis_angle,
    q_from_matrix,
    q_from_two_vectors,
    q_identity,
    q_inv,
    q_mul,
    q_to_euler,
)

ARKIT_NAMES = (
    "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight",
    "cheekPuff", "cheekSquintLeft", "cheekSquintRight",
    "eyeBlinkLeft", "eyeBlinkRight", "eyeLookDownLeft", "eyeLookDownRight",
    "eyeLookInLeft", "eyeLookInRight", "eyeLookOutLeft", "eyeLookOutRight",
    "eyeLookUpLeft", "eyeLookUpRight", "eyeSquintLeft", "eyeSquintRight",
    "eyeWideLeft", "eyeWideRight",
    "jawForward", "jawLeft", "jawOpen", "jawRight",
    "mouthClose", "mouthDimpleLeft", "mouthDimpleRight", "mouthFrownLeft", "mouthFrownRight",
    "mouthFunnel", "mouthLeft", "mouthLowerDownLeft", "mouthLowerDownRight",
    "mouthPressLeft", "mouthPressRight", "mouthPucker", "mouthRight",
    "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper",
    "mouthSmileLeft", "mouthSmileRight", "mouthStretchLeft", "mouthStretchRight",
    "mouthUpperUpLeft", "mouthUpperUpRight", "noseSneerLeft", "noseSneerRight",
    "tongueOut",
)  # fmt: skip

VRM_PRESETS = (
    "aa", "ih", "ou", "ee", "oh",
    "blinkLeft", "blinkRight",
    "happy", "angry", "sad", "relaxed", "surprised",
)  # fmt: skip


def _clamp01(v: float) -> float:
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


def _remap(v: float, lo: float, hi: float) -> float:
    return _clamp01((v - lo) / max(hi - lo, 1e-6))


def swap_sides(bs: dict[str, float]) -> dict[str, float]:
    out = {}
    for k, v in bs.items():
        if k.endswith("Left"):
            out[k[:-4] + "Right"] = v
        elif k.endswith("Right"):
            out[k[:-5] + "Left"] = v
        else:
            out[k] = v
    return out


@dataclass
class FaceCalibration:
    head: np.ndarray = field(default_factory=q_identity)
    manual: bool = False  # True once the user pressed Calibrate
    # per-blendshape resting value, subtracted and rescaled
    baseline: dict[str, float] = field(default_factory=dict)

    def apply_blendshapes(self, bs: dict[str, float]) -> dict[str, float]:
        if not self.baseline:
            return bs
        out = {}
        for k, v in bs.items():
            b = self.baseline.get(k, 0.0)
            # Blinks and gaze are not offset: their rest value is meaningful.
            if b <= 0.0 or k.startswith("eyeBlink") or k.startswith("eyeLook"):
                out[k] = v
            else:
                out[k] = _clamp01((v - b) / max(1.0 - b, 1e-6))
        return out


@dataclass
class FaceSolution:
    head_world: np.ndarray
    expressions: dict[str, float]
    look_at: tuple[float, float]
    raw: dict[str, float]


def head_rotation(matrix: np.ndarray) -> np.ndarray:
    return q_from_matrix(np.asarray(matrix, dtype=float)[:3, :3])


_PERSPECTIVE_MAX = math.radians(30)


def perspective_fix(matrix: np.ndarray) -> np.ndarray:
    """Rotation that makes "looking at the camera" read as looking straight ahead.

    The matrix translation is the face position in camera space (cm, z < 0).
    A face above, below or beside the optical axis must turn towards the
    camera to look at it; without this fix that turn shows up on the avatar
    as a constant tilt.
    """
    t = np.asarray(matrix, dtype=float)[:3, 3]
    if t[2] >= -1e-6:
        return q_identity()
    to_camera = -t / np.linalg.norm(t)
    q = q_from_two_vectors(to_camera, np.array([0.0, 0.0, 1.0]))
    return q_clamp_angle(q, _PERSPECTIVE_MAX)


class NeutralPitch:
    """Learns the head pitch the user usually holds (camera above or below
    eye level) and removes it. Median over ``window`` seconds at 2 Hz,
    limited to +-``max_deg``."""

    def __init__(self, window: float = 30.0, max_deg: float = 20.0, ease: float = 2.0):
        self.window = window
        self.max = math.radians(max_deg)
        self.ease = ease  # seconds: the applied offset glides to the target, never jumps
        self._samples: list[tuple[float, float]] = []
        self._last_sample: float | None = None
        self._last_t: float | None = None
        self.target = 0.0
        self.pitch = 0.0

    def reset(self) -> None:
        self._samples.clear()
        self._last_sample = self._last_t = None
        self.target = self.pitch = 0.0

    def update(self, head: np.ndarray, t: float) -> np.ndarray:
        if self._last_sample is None or t - self._last_sample >= 0.5:
            self._last_sample = t
            self._samples.append((t, q_to_euler(head)[0]))
            self._samples = [(ts, p) for ts, p in self._samples if t - ts <= self.window]
            if len(self._samples) >= 6:  # ~3 s before it starts correcting
                med = float(np.median([p for _, p in self._samples]))
                self.target = max(-self.max, min(self.max, med))
        if self._last_t is not None and t > self._last_t:
            k = 1.0 - math.exp(-(t - self._last_t) / self.ease)
            self.pitch += (self.target - self.pitch) * k
        self._last_t = t
        return q_mul(q_from_axis_angle(np.array([1.0, 0.0, 0.0]), -self.pitch), head)


VISEMES = ("aa", "ih", "ou", "ee", "oh")


def compete_visemes(e: dict[str, float], sharpness: float) -> None:
    """Let the strongest mouth shape dominate, in place.

    Weights are v_i^k / sum(v_j^k); the total is the strongest value, so the
    mouth opens as much as before but one shape leads instead of a blur of all
    five (which looks mushy on most VRM models).
    """
    vals = np.array([e[k] for k in VISEMES])
    peak = float(vals.max())
    if peak <= 1e-6 or sharpness <= 0:
        return
    w = vals**sharpness
    w = w / w.sum()
    for k, wi in zip(VISEMES, w, strict=True):
        e[k] = float(wi * peak)


def vrm_expressions(bs: dict[str, float], cfg: TrackerConfig) -> dict[str, float]:
    g = bs.get
    jaw = g("jawOpen", 0.0)
    funnel = g("mouthFunnel", 0.0)
    pucker = g("mouthPucker", 0.0)
    smile = 0.5 * (g("mouthSmileLeft", 0.0) + g("mouthSmileRight", 0.0))
    stretch = 0.5 * (g("mouthStretchLeft", 0.0) + g("mouthStretchRight", 0.0))
    frown = 0.5 * (g("mouthFrownLeft", 0.0) + g("mouthFrownRight", 0.0))
    brow_down = 0.5 * (g("browDownLeft", 0.0) + g("browDownRight", 0.0))
    brow_up = g("browInnerUp", 0.0)
    wide = 0.5 * (g("eyeWideLeft", 0.0) + g("eyeWideRight", 0.0))

    raw = {
        "aa": jaw,
        "oh": jaw * funnel,
        "ou": max(pucker, funnel) * (1.0 - jaw),
        "ee": stretch,
        "ih": smile * (1.0 - jaw),
        "happy": smile,
        "angry": brow_down,
        "sad": frown * brow_up,
        "surprised": brow_up * wide,
    }
    e = {}
    for k, v in raw.items():
        lo, hi = cfg.expression_ranges.get(k, (0.0, 1.0))
        e[k] = _remap(v, lo, hi)
    e["blinkLeft"] = _remap(g("eyeBlinkLeft", 0.0), cfg.blink_low, cfg.blink_high)
    e["blinkRight"] = _remap(g("eyeBlinkRight", 0.0), cfg.blink_low, cfg.blink_high)
    e["relaxed"] = 0.0
    for k, gain in cfg.expression_gain.items():
        if k in e:
            e[k] = _clamp01(e[k] * gain)
    compete_visemes(e, cfg.viseme_sharpness)
    return e


class BaselineTracker:
    """Learns each blendshape's resting value from recent history.

    Keeps ~10 samples a second over ``window`` seconds and takes a low
    percentile as the resting value, which is then subtracted and rescaled.
    Someone whose mouth reads ``mouthPucker = 0.4`` at rest gets 0 there,
    while talking still reaches 1. Blinks and gaze are left alone.
    """

    def __init__(self, window: float = 20.0, percentile: float = 5.0, cap: float = 0.6, rate: float = 10.0):
        self.window = window
        self.percentile = percentile
        self.cap = cap
        self.period = 1.0 / rate
        self.size = max(int(window * rate), 10)
        self._buf: dict[str, np.ndarray] = {}
        self._n = 0
        self._last_t: float | None = None
        self._first_t: float | None = None
        self.baseline: dict[str, float] = {}

    @staticmethod
    def _skip(k: str) -> bool:
        return k.startswith("eyeBlink") or k.startswith("eyeLook")

    def reset(self) -> None:
        self._buf.clear()
        self._n = 0
        self._last_t = self._first_t = None
        self.baseline = {}

    def update(self, bs: dict[str, float], t: float) -> dict[str, float]:
        if self._first_t is None:
            self._first_t = t
        if self._last_t is None or t - self._last_t >= self.period:
            self._last_t = t
            i = self._n % self.size
            for k, v in bs.items():
                if self._skip(k):
                    continue
                buf = self._buf.get(k)
                if buf is None:
                    buf = self._buf[k] = np.full(self.size, np.nan)
                buf[i] = v
            self._n += 1
            if self._n % 5 == 0 or self._n == 10:
                self.baseline = {
                    k: min(float(np.nanpercentile(b, self.percentile)), self.cap) for k, b in self._buf.items()
                }
        # Wait for ~1 s of history before correcting anything.
        if self._n < 10:
            return bs
        out = {}
        for k, v in bs.items():
            b = self.baseline.get(k, 0.0)
            out[k] = v if b <= 0.0 else _clamp01((v - b) / max(1.0 - b, 1e-6))
        return out


def gaze(bs: dict[str, float], cfg: TrackerConfig) -> tuple[float, float]:
    g = bs.get
    yaw = 0.5 * (
        (g("eyeLookOutLeft", 0.0) - g("eyeLookInLeft", 0.0)) + (g("eyeLookInRight", 0.0) - g("eyeLookOutRight", 0.0))
    )
    pitch = 0.5 * (
        (g("eyeLookUpLeft", 0.0) - g("eyeLookDownLeft", 0.0)) + (g("eyeLookUpRight", 0.0) - g("eyeLookDownRight", 0.0))
    )
    return yaw * cfg.gaze_yaw_deg, pitch * cfg.gaze_pitch_deg


def solve_face(
    blendshapes: dict[str, float],
    matrix: np.ndarray,
    cfg: TrackerConfig,
    calib: FaceCalibration | None = None,
    baseline: BaselineTracker | None = None,
    t: float = 0.0,
    neutral: NeutralPitch | None = None,
) -> FaceSolution:
    bs = swap_sides(blendshapes) if cfg.swap_eye_sides else dict(blendshapes)
    if calib and calib.manual and calib.baseline:
        bs = calib.apply_blendshapes(bs)  # manual calibration wins
    elif baseline is not None and cfg.auto_baseline:
        bs = baseline.update(bs, t)
    head = head_rotation(matrix)
    if cfg.perspective_correction:
        head = q_mul(perspective_fix(matrix), head)
    if calib and calib.manual:
        head = q_mul(q_inv(calib.head), head)
    elif neutral is not None and cfg.auto_neutral:
        head = neutral.update(head, t)
    expr = vrm_expressions(bs, cfg)
    if cfg.perfect_sync:
        for k in ARKIT_NAMES:
            if k in bs:
                expr[k] = bs[k]
    return FaceSolution(head_world=head, expressions=expr, look_at=gaze(bs, cfg), raw=bs)
