"""Hand solver: MediaPipe hand world landmarks -> wrist and finger rotations.

Fingers use curl-only rotations about the palm's side axis, which is far more
stable than raw directions; the thumb uses direction-based rotations because
it moves on more than one axis.
"""

from __future__ import annotations

import math

import numpy as np

from ..mathx import (
    normalize,
    q_clamp_angle,
    q_from_axis_angle,
    q_from_basis,
    q_from_two_vectors,
    q_inv,
    q_mul,
    q_rotate,
)
from .body import to_avatar
from .rig import FINGERS, HAND_CHAINS, Y, arm_rest_dir, side_sign, thumb_rest_dir

# Max curl per joint (radians): proximal, intermediate, distal
_CURL_MAX = (math.radians(95), math.radians(110), math.radians(90))
_THUMB_MAX = math.radians(60)
_SPREAD_MAX = math.radians(20)


def _wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def hand_world_rotation(p: np.ndarray, side: str) -> np.ndarray:
    """World rotation of the hand from palm landmarks (avatar space)."""
    wrist, index_mcp, middle_mcp, pinky_mcp = p[0], p[5], p[9], p[17]
    v1, v2 = index_mcp - wrist, pinky_mcp - wrist
    # Back-of-hand normal maps to rest +Y (palms face down in the T-pose).
    back = np.cross(v1, v2) if side == "left" else np.cross(v2, v1)
    primary = (middle_mcp - wrist) * side_sign(side)
    return q_from_basis(primary, back)


def curl_axis(side: str) -> np.ndarray:
    # Rotating the rest direction towards the palm (-Y).
    return normalize(np.cross(arm_rest_dir(side), -Y))


def solve_hand(world_lm: np.ndarray, side: str, depth_weight: float = 1.0) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Return (hand world rotation, finger local rotations keyed by VRM bone name)."""
    p = to_avatar(world_lm, depth_weight)
    hand_w = hand_world_rotation(p, side)
    axis = curl_axis(side)
    local: dict[str, np.ndarray] = {}

    # Fingers: measure each segment in the hand's own frame. Pitch below the
    # palm plane is curl, sideways angle on the proximal segment is spread.
    inv_hand = q_inv(hand_w)
    fwd = arm_rest_dir(side)
    spread_sign = -side_sign(side)
    for finger in FINGERS[1:]:
        mcp, pip, dip, tip = HAND_CHAINS[finger]
        pitches = []
        yaw = 0.0
        for a, b in ((mcp, pip), (pip, dip), (dip, tip)):
            v = q_rotate(inv_hand, p[b] - p[a])
            f = float(np.dot(v, fwd))
            pitches.append(math.atan2(-v[1], f))
            if a == mcp:
                yaw = math.atan2(v[2], max(f, 1e-6))
        # joint angles = pitch differences, wrapped so a fist (> 180 deg total) works
        curls = [pitches[0], _wrap(pitches[1] - pitches[0]), _wrap(pitches[2] - pitches[1])]
        for i, name in enumerate(("Proximal", "Intermediate", "Distal")):
            curl = min(max(curls[i], 0.0), _CURL_MAX[i])
            q = q_from_axis_angle(axis, curl)
            if i == 0:
                spread = max(-_SPREAD_MAX, min(_SPREAD_MAX, yaw))
                q = q_mul(q_from_axis_angle(Y, spread_sign * spread), q)
            local[f"{side}{finger}{name}"] = q

    # Thumb: directions in the hand's local frame, then a hinge chain.
    c, m, ip, tip = HAND_CHAINS["Thumb"]
    d = [q_rotate(inv_hand, p[b] - p[a]) for a, b in ((c, m), (m, ip), (ip, tip))]
    rest = thumb_rest_dir(side)
    meta = q_clamp_angle(q_from_two_vectors(rest, d[0]), _THUMB_MAX)
    prox_acc = q_mul(q_from_two_vectors(q_rotate(meta, rest), d[1]), meta)
    prox = q_clamp_angle(q_mul(q_inv(meta), prox_acc), _THUMB_MAX)
    prox_acc = q_mul(meta, prox)
    dist_acc = q_mul(q_from_two_vectors(q_rotate(prox_acc, rest), d[2]), prox_acc)
    dist = q_clamp_angle(q_mul(q_inv(prox_acc), dist_acc), _THUMB_MAX)
    local[f"{side}ThumbMetacarpal"] = meta
    local[f"{side}ThumbProximal"] = prox
    local[f"{side}ThumbDistal"] = dist
    return hand_w, local
