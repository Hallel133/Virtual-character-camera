"""Synthetic landmark builders. Positions are written in avatar space (+X is
the avatar's left, +Y up, +Z towards the camera) and converted to MediaPipe
world coordinates (x right in the image, y down, z away from the camera)."""

from __future__ import annotations

import numpy as np

from vtrack.solve.rig import P


def to_mp(avatar_pts: np.ndarray) -> np.ndarray:
    a = np.asarray(avatar_pts, dtype=float)
    return np.column_stack([a[:, 0], -a[:, 1], -a[:, 2]])


def pose(arm_left=None, arm_right=None, legs=None) -> tuple[np.ndarray, np.ndarray]:
    """33 pose landmarks (MediaPipe world coords) + visibility.

    ``arm_left`` = (elbow_offset, wrist_offset) from the shoulder/elbow in avatar
    space; defaults to a T-pose.
    """
    pts = np.zeros((33, 3))
    pts[P.NOSE] = [0, 0.65, 0.08]
    pts[P.L_SHOULDER] = [0.18, 0.5, 0]
    pts[P.R_SHOULDER] = [-0.18, 0.5, 0]
    pts[P.L_HIP] = [0.1, 0, 0]
    pts[P.R_HIP] = [-0.1, 0, 0]
    al = arm_left or ([0.28, 0, 0], [0.25, 0, 0])
    ar = arm_right or ([-0.28, 0, 0], [-0.25, 0, 0])
    pts[P.L_ELBOW] = pts[P.L_SHOULDER] + al[0]
    pts[P.L_WRIST] = pts[P.L_ELBOW] + al[1]
    pts[P.R_ELBOW] = pts[P.R_SHOULDER] + ar[0]
    pts[P.R_WRIST] = pts[P.R_ELBOW] + ar[1]
    lg = legs or ([0, -0.42, 0], [0, -0.42, 0])
    for hip, knee, ankle, foot in ((P.L_HIP, P.L_KNEE, P.L_ANKLE, P.L_FOOT), (P.R_HIP, P.R_KNEE, P.R_ANKLE, P.R_FOOT)):
        pts[knee] = pts[hip] + lg[0]
        pts[ankle] = pts[knee] + lg[1]
        pts[foot] = pts[ankle] + [0, -0.05, 0.15]
    return to_mp(pts), np.ones(33)


def flat_hand(side: str, curl_index_deg: float = 0.0) -> np.ndarray:
    """21 hand landmarks for a flat hand in the T-pose (palm down, fingers along
    the arm axis), as MediaPipe world coordinates."""
    s = 1.0 if side == "left" else -1.0
    pts = np.zeros((21, 3))
    # finger bases spread along Z (index forward, little backward)
    bases = {5: 0.025, 9: 0.0, 13: -0.02, 17: -0.04}
    for base, z in bases.items():
        for j in range(4):
            pts[base + j] = [s * (0.09 + 0.03 * j), 0, z]
    if curl_index_deg:
        a = np.radians(curl_index_deg)
        # bend index at the PIP towards the palm (-Y)
        pip = pts[6].copy()
        for j, k in enumerate((7, 8), start=1):
            pts[k] = pip + 0.03 * j * np.array([s * np.cos(a), -np.sin(a), 0])
    # thumb: 45 degrees forward
    for j in range(4):
        pts[1 + j] = [s * (0.02 + 0.025 * j), 0, 0.04 + 0.025 * j]
    return to_mp(pts)
