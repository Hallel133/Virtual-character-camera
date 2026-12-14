"""Hold-then-fade behaviour when a tracking source is lost."""

from __future__ import annotations

import numpy as np

from ..mathx import q_identity, q_slerp


class HoldFade:
    """Keeps the last good values of one source (face, pose, a hand).

    While the source is visible, values pass through. After it is lost the
    last values are held for ``hold`` seconds, then blended to rest over
    ``fade`` seconds.
    """

    def __init__(self, hold: float, fade: float):
        self.hold = hold
        self.fade = fade
        self.last_seen: float | None = None
        self.bones: dict[str, np.ndarray] = {}
        self.values: dict[str, float] = {}

    def update(self, t: float, bones: dict[str, np.ndarray], values: dict[str, float] | None = None):
        self.last_seen = t
        self.bones = dict(bones)
        self.values = dict(values or {})

    def weight(self, t: float) -> float:
        """1.0 while fresh or held, falling to 0.0 at the end of the fade."""
        if self.last_seen is None:
            return 0.0
        age = t - self.last_seen
        if age <= self.hold:
            return 1.0
        if self.fade <= 0:
            return 0.0
        return max(0.0, 1.0 - (age - self.hold) / self.fade)

    def current(self, t: float) -> tuple[dict[str, np.ndarray], dict[str, float], float]:
        w = self.weight(t)
        if w >= 1.0:
            return self.bones, self.values, w
        bones = {k: q_slerp(q_identity(), q, w) for k, q in self.bones.items()} if w > 0 else {}
        values = {k: v * w for k, v in self.values.items()} if w > 0 else {}
        return bones, values, w
