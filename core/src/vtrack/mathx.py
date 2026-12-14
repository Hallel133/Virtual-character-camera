"""Small quaternion / vector helpers.

Conventions used across vtrack:
- Quaternions are numpy arrays ``[x, y, z, w]``.
- Avatar space is the VRM 1.0 normalized humanoid space as used by three-vrm:
  right-handed, +Y up, the avatar faces +Z (towards the viewer), the
  avatar's own left side is +X.
"""

from __future__ import annotations

import math

import numpy as np

EPS = 1e-9
IDENTITY = np.array([0.0, 0.0, 0.0, 1.0])


def normalize(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    if n < EPS:
        return np.zeros_like(v, dtype=float)
    return np.asarray(v, dtype=float) / n


def q_identity() -> np.ndarray:
    return IDENTITY.copy()


def q_normalize(q: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(q))
    if n < EPS:
        return q_identity()
    return np.asarray(q, dtype=float) / n


def q_mul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Hamilton product a * b (apply b first, then a)."""
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array(
        [
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz,
        ]
    )


def q_conj(q: np.ndarray) -> np.ndarray:
    return np.array([-q[0], -q[1], -q[2], q[3]])


def q_inv(q: np.ndarray) -> np.ndarray:
    return q_conj(q) / max(float(np.dot(q, q)), EPS)


def q_rotate(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    p = np.array([v[0], v[1], v[2], 0.0])
    return q_mul(q_mul(q, p), q_conj(q))[:3]


def q_from_axis_angle(axis: np.ndarray, angle: float) -> np.ndarray:
    a = normalize(np.asarray(axis, dtype=float))
    if not a.any():
        return q_identity()
    s = math.sin(angle / 2.0)
    return np.array([a[0] * s, a[1] * s, a[2] * s, math.cos(angle / 2.0)])


def q_angle(q: np.ndarray) -> float:
    """Rotation angle of q in radians, in [0, pi]."""
    w = min(1.0, abs(float(q_normalize(q)[3])))
    return 2.0 * math.acos(w)


def q_from_two_vectors(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Shortest-arc rotation taking direction a onto direction b."""
    a = normalize(a)
    b = normalize(b)
    if not a.any() or not b.any():
        return q_identity()
    d = float(np.dot(a, b))
    if d < -1.0 + 1e-6:
        # Opposite vectors: rotate 180 degrees about any perpendicular axis.
        axis = np.cross(a, [1.0, 0.0, 0.0])
        if np.linalg.norm(axis) < 1e-6:
            axis = np.cross(a, [0.0, 1.0, 0.0])
        return q_from_axis_angle(axis, math.pi)
    c = np.cross(a, b)
    return q_normalize(np.array([c[0], c[1], c[2], 1.0 + d]))


def q_from_matrix(m: np.ndarray) -> np.ndarray:
    """Quaternion from a 3x3 rotation matrix (columns are the rotated basis)."""
    m = np.asarray(m, dtype=float)[:3, :3]
    tr = m[0, 0] + m[1, 1] + m[2, 2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, 0.25 * s]
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        q = [0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        q = [(m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
    else:
        s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        q = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s]
    return q_normalize(np.array(q))


def q_to_matrix(q: np.ndarray) -> np.ndarray:
    x, y, z, w = q_normalize(q)
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def q_from_basis(x_axis: np.ndarray, y_hint: np.ndarray) -> np.ndarray:
    """Rotation whose image of +X is ``x_axis`` and whose +Y is as close as
    possible to ``y_hint`` (Gram-Schmidt). Returns identity if degenerate."""
    x = normalize(x_axis)
    y = np.asarray(y_hint, dtype=float) - np.dot(y_hint, x) * x
    y = normalize(y)
    if not x.any() or not y.any():
        return q_identity()
    z = np.cross(x, y)
    return q_from_matrix(np.column_stack([x, y, z]))


def q_slerp(a: np.ndarray, b: np.ndarray, t: float) -> np.ndarray:
    a = q_normalize(a)
    b = q_normalize(b)
    d = float(np.dot(a, b))
    if d < 0.0:
        b = -b
        d = -d
    if d > 0.9995:
        return q_normalize(a + t * (b - a))
    theta = math.acos(min(1.0, d))
    s = math.sin(theta)
    return (math.sin((1 - t) * theta) / s) * a + (math.sin(t * theta) / s) * b


def q_clamp_angle(q: np.ndarray, max_angle: float) -> np.ndarray:
    """Limit the rotation angle of q to max_angle radians, keeping its axis."""
    q = q_normalize(q)
    if q[3] < 0:
        q = -q
    ang = q_angle(q)
    if ang <= max_angle or ang < EPS:
        return q
    return q_slerp(q_identity(), q, max_angle / ang)


def q_from_euler(x: float, y: float, z: float) -> np.ndarray:
    """Intrinsic rotation, applied in Y (yaw) -> X (pitch) -> Z (roll) order."""
    qy = q_from_axis_angle(np.array([0.0, 1.0, 0.0]), y)
    qx = q_from_axis_angle(np.array([1.0, 0.0, 0.0]), x)
    qz = q_from_axis_angle(np.array([0.0, 0.0, 1.0]), z)
    return q_mul(q_mul(qy, qx), qz)


def q_to_euler(q: np.ndarray) -> tuple[float, float, float]:
    """Inverse of q_from_euler: returns (pitch_x, yaw_y, roll_z) in radians."""
    m = q_to_matrix(q)
    pitch = math.asin(max(-1.0, min(1.0, -m[1, 2])))
    yaw = math.atan2(m[0, 2], m[2, 2])
    roll = math.atan2(m[1, 0], m[1, 1])
    return pitch, yaw, roll


def angle_between(a: np.ndarray, b: np.ndarray) -> float:
    a = normalize(a)
    b = normalize(b)
    if not a.any() or not b.any():
        return 0.0
    return math.acos(max(-1.0, min(1.0, float(np.dot(a, b)))))
