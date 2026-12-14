"""The single output contract of the tracker."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass
class Frame:
    t: float
    profile: str
    # VRM 1.0 normalized bone name -> local rotation [x, y, z, w]
    bones: dict[str, np.ndarray] = field(default_factory=dict)
    # hips offset in metres, avatar space (FULL profile only)
    root: np.ndarray = field(default_factory=lambda: np.zeros(3))
    # VRM 1.0 preset expression name (and optional raw ARKit names) -> 0..1
    expressions: dict[str, float] = field(default_factory=dict)
    # degrees; yaw > 0 looks to the avatar's own left, pitch > 0 looks up
    look_at: tuple[float, float] = (0.0, 0.0)
    confidence: dict[str, float] = field(default_factory=dict)
    # per-stage timings in milliseconds (diagnostics)
    timings: dict[str, float] = field(default_factory=dict)

    def to_dict(self, precision: int = 4) -> dict[str, Any]:
        r = precision
        return {
            "t": round(self.t, 4),
            "profile": self.profile,
            "bones": {k: [round(float(c), r) for c in v] for k, v in self.bones.items()},
            "root": [round(float(c), r) for c in self.root],
            "expressions": {k: round(float(v), 3) for k, v in self.expressions.items()},
            "lookAt": [round(self.look_at[0], 2), round(self.look_at[1], 2)],
            "confidence": {k: round(float(v), 3) for k, v in self.confidence.items()},
            "timings": {k: round(float(v), 2) for k, v in self.timings.items()},
        }
