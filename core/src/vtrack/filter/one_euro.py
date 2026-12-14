"""One Euro filter (Casiez, Roussel, Vogel 2012).

Low jitter when still, low lag when moving: the cutoff frequency rises with
the signal's speed.  ``min_cutoff`` sets smoothing at rest (lower = smoother),
``beta`` sets how fast the cutoff opens up with speed (higher = less lag).
"""

from __future__ import annotations

import math

import numpy as np

from ..config import FilterParams
from ..mathx import q_normalize


def _alpha(cutoff: float, dt: float) -> float:
    tau = 1.0 / (2.0 * math.pi * cutoff)
    return 1.0 / (1.0 + tau / dt)


class OneEuro:
    """Filters a scalar or a numpy vector."""

    def __init__(self, params: FilterParams):
        self.p = params
        self._x: np.ndarray | None = None
        self._dx: np.ndarray | None = None
        self._t: float | None = None

    def reset(self) -> None:
        self._x = self._dx = self._t = None

    def __call__(self, x, t: float):
        x = np.asarray(x, dtype=float)
        if self._x is None or self._t is None or t <= self._t:
            if self._x is None or self._t is None:
                self._x = x.copy()
                self._dx = np.zeros_like(x)
                self._t = t
            return self._x.copy() if x.ndim else float(self._x)
        dt = t - self._t
        self._t = t
        dx = (x - self._x) / dt
        a_d = _alpha(self.p.d_cutoff, dt)
        self._dx = a_d * dx + (1 - a_d) * self._dx
        speed = float(np.linalg.norm(self._dx)) if self._dx.ndim else abs(float(self._dx))
        cutoff = self.p.min_cutoff + self.p.beta * speed
        a = _alpha(cutoff, dt)
        self._x = a * x + (1 - a) * self._x
        return self._x.copy() if x.ndim else float(self._x)


class OneEuroQuat:
    """One Euro on quaternion components with hemisphere continuity."""

    def __init__(self, params: FilterParams):
        self._f = OneEuro(params)
        self._last: np.ndarray | None = None

    def reset(self) -> None:
        self._f.reset()
        self._last = None

    def __call__(self, q: np.ndarray, t: float) -> np.ndarray:
        q = q_normalize(q)
        if self._last is not None and float(np.dot(q, self._last)) < 0.0:
            q = -q
        out = q_normalize(self._f(q, t))
        self._last = out
        return out


class FilterBank:
    """Lazily creates one filter per key."""

    def __init__(self, params: FilterParams, quat: bool = False):
        self.params = params
        self.quat = quat
        self._filters: dict[str, OneEuro | OneEuroQuat] = {}

    def __call__(self, key: str, value, t: float):
        f = self._filters.get(key)
        if f is None:
            f = OneEuroQuat(self.params) if self.quat else OneEuro(self.params)
            self._filters[key] = f
        return f(value, t)

    def reset(self) -> None:
        self._filters.clear()
