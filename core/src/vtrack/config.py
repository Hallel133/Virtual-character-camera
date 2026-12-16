"""Tracker configuration. Every value here is meant to become a UI setting."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path


@dataclass
class FilterParams:
    min_cutoff: float
    beta: float
    d_cutoff: float = 1.0


def _default_ranges() -> dict[str, list[float]]:
    # Raw input range of each expression formula mapped to 0..1 (see solve/face.py).
    return {
        "aa": [0.04, 0.40],
        "oh": [0.02, 0.20],
        "ou": [0.15, 0.60],
        "ee": [0.05, 0.40],
        "ih": [0.10, 0.50],
        "happy": [0.15, 0.70],
        "angry": [0.15, 0.60],
        "sad": [0.05, 0.40],
        "surprised": [0.05, 0.40],
    }


def _default_filters() -> dict[str, FilterParams]:
    return {
        "head": FilterParams(1.0, 0.3),
        "expressions": FilterParams(1.5, 0.5),
        "mouth": FilterParams(3.0, 1.0),
        "blink": FilterParams(4.0, 1.0),
        "gaze": FilterParams(2.0, 0.5),
        "body": FilterParams(0.8, 0.2),
        "fingers": FilterParams(1.2, 0.3),
        "root": FilterParams(0.8, 0.2),
    }


@dataclass
class TrackerConfig:
    # "auto" | "face" | "upper" | "full"
    profile: str = "auto"
    # Mirror the camera image so the avatar moves like a reflection.
    mirror: bool = True
    # Swap left/right eye blendshapes if MediaPipe's naming turns out to be
    # image-side rather than anatomical on a given platform (verify on device).
    swap_eye_sides: bool = False
    # Share of head rotation given to the neck (rest goes to the head).
    neck_share: float = 0.4
    # Scale applied to MediaPipe depth (z), which is noisier than x/y.
    depth_weight: float = 0.7
    # Hold last pose this long after tracking is lost, then fade to rest.
    hold_seconds: float = 0.5
    fade_seconds: float = 0.5
    # Auto profile hysteresis (frames)
    frames_to_upgrade: int = 30
    frames_to_downgrade: int = 15
    upper_visibility: float = 0.7
    full_visibility: float = 0.6
    hand_wrist_visibility: float = 0.5
    # Blink remap: raw blendshape value range mapped to 0..1
    blink_low: float = 0.15
    blink_high: float = 0.6
    # Max eye rotation in degrees for a fully saturated look blendshape
    gaze_yaw_deg: float = 20.0
    gaze_pitch_deg: float = 15.0
    # Pass raw 52 ARKit blendshapes through ("perfect sync" avatars)
    perfect_sync: bool = True
    # Per-expression gain multipliers, e.g. {"happy": 1.3}
    expression_gain: dict[str, float] = field(default_factory=dict)
    # Input range [low, high] of each expression mapped to 0..1
    expression_ranges: dict[str, list[float]] = field(default_factory=_default_ranges)
    # How strongly the strongest mouth shape (aa/ih/ou/ee/oh) wins over the others
    viseme_sharpness: float = 4.0
    # Learn each blendshape's resting value and subtract it (no Calibrate needed)
    auto_baseline: bool = True
    baseline_window: float = 20.0  # seconds of history
    baseline_percentile: float = 5.0
    baseline_cap: float = 0.6  # never treat more than this as "resting"
    filters: dict[str, FilterParams] = field(default_factory=_default_filters)
    # Treat "looking at the camera" as looking straight ahead
    perspective_correction: bool = True
    # Learn the usual head pitch (camera above/below eye level) and remove it
    auto_neutral: bool = True
    auto_neutral_window: float = 30.0
    auto_neutral_max_deg: float = 20.0
    # Inference: "auto" (GPU where possible), "gpu" or "cpu"
    delegate: str = "auto"
    # CPU threads per model; the three models run in parallel
    threads: dict[str, int] = field(default_factory=lambda: {"face": 2, "pose": 2, "hand": 3})
    # Camera frames wider than this are downscaled before detection (0 = never)
    process_width: int = 960
    # Root (hips) translation scale, metres per unit of normalized image coords
    root_scale: float = 1.0

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)

    @classmethod
    def from_dict(cls, data: dict) -> TrackerConfig:
        names = {f.name for f in fields(cls)}
        kwargs = {k: v for k, v in data.items() if k in names}
        if "expression_ranges" in kwargs:
            kwargs["expression_ranges"] = {**_default_ranges(), **kwargs["expression_ranges"]}
        if "filters" in kwargs:
            merged = _default_filters()
            for k, v in kwargs["filters"].items():
                merged[k] = FilterParams(**v) if isinstance(v, dict) else v
            kwargs["filters"] = merged
        return cls(**kwargs)

    @classmethod
    def load(cls, path: str | Path) -> TrackerConfig:
        return cls.from_dict(json.loads(Path(path).read_text()))
