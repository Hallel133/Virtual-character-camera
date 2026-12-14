"""Tracking profiles and the automatic profile selector."""

from __future__ import annotations

from enum import IntEnum

import numpy as np

from .solve.rig import P


class Profile(IntEnum):
    FACE = 0
    UPPER = 1
    FULL = 2

    @property
    def label(self) -> str:
        return self.name.lower()

    @classmethod
    def parse(cls, name: str) -> Profile | None:
        """``None`` means automatic."""
        name = name.lower()
        if name == "auto":
            return None
        return cls[name.upper()]


class AutoProfile:
    """Chooses FACE / UPPER / FULL from pose visibility, with hysteresis.

    Switching up needs ``up_frames`` consecutive frames that support the higher
    profile; switching down needs ``down_frames`` consecutive frames that do not
    support the current one. This stops flicker at the edge of the frame.
    """

    def __init__(self, up_frames: int = 30, down_frames: int = 15, upper_vis: float = 0.7, full_vis: float = 0.6):
        self.up_frames = up_frames
        self.down_frames = down_frames
        self.upper_vis = upper_vis
        self.full_vis = full_vis
        self.current = Profile.FACE
        self._up = 0
        self._down = 0

    def supported(self, visibility: np.ndarray | None) -> Profile:
        if visibility is None:
            return Profile.FACE
        v = np.asarray(visibility)
        if min(v[P.L_HIP], v[P.R_HIP], v[P.L_KNEE], v[P.R_KNEE]) > self.full_vis:
            return Profile.FULL
        if min(v[P.L_SHOULDER], v[P.R_SHOULDER]) > self.upper_vis:
            return Profile.UPPER
        return Profile.FACE

    def update(self, visibility: np.ndarray | None) -> Profile:
        target = self.supported(visibility)
        if target > self.current:
            self._up += 1
            self._down = 0
            if self._up >= self.up_frames:
                self.current = Profile(self.current + 1)
                self._up = 0
        elif target < self.current:
            self._down += 1
            self._up = 0
            if self._down >= self.down_frames:
                self.current = Profile(self.current - 1)
                self._down = 0
        else:
            self._up = self._down = 0
        return self.current
