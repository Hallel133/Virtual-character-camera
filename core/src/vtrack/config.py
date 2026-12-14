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


def _default_filters() -> dict[str, FilterParams]:
    return {
        "head": FilterParams(1.0, 0.3),
        "expressions": FilterParams(1.5, 0.5),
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
    filters: dict[str, FilterParams] = field(default_factory=_default_filters)
    # Root (hips) translation scale, metres per unit of normalized image coords
    root_scale: float = 1.0

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)

    @classmethod
    def from_dict(cls, data: dict) -> TrackerConfig:
        names = {f.name for f in fields(cls)}
        kwargs = {k: v for k, v in data.items() if k in names}
        if "filters" in kwargs:
            merged = _default_filters()
            for k, v in kwargs["filters"].items():
                merged[k] = FilterParams(**v) if isinstance(v, dict) else v
            kwargs["filters"] = merged
        return cls(**kwargs)

    @classmethod
    def load(cls, path: str | Path) -> TrackerConfig:
        return cls.from_dict(json.loads(Path(path).read_text()))
