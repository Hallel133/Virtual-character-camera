"""Body solver: MediaPipe pose world landmarks -> VRM bone rotations.

Method: for every bone we build its *world* rotation from landmark directions
(primary = the bone axis, secondary = a bend plane or a side line to fix the
twist), then convert to local rotations with ``local = parent_world^-1 * world``.
In the VRM normalized rig every rest rotation is identity, so the rest
direction of each bone is fixed (see rig.py).
"""

from __future__ import annotations

import math

import numpy as np

from ..mathx import (
    normalize,
    q_clamp_angle,
    q_from_basis,
    q_from_matrix,
    q_from_two_vectors,
    q_identity,
    q_inv,
    q_mul,
    q_rotate,
    q_slerp,
)
from .rig import PARENT, P, Y, Z, arm_rest_dir, idle

# Landmarks closer than this to the image border (normalized coords) count as
# out of frame: MediaPipe still guesses them, often with high visibility.
FRAME_MARGIN = 0.02

# Minimum share of the forearm (or shin) that must be off the bone axis for
# the bend plane to define the twist. Below this the limb is "straight".
_BEND_MIN = 0.15


def to_avatar(points: np.ndarray, depth_weight: float = 1.0) -> np.ndarray:
    """MediaPipe (x right, y down, z away from camera) -> avatar space."""
    p = np.asarray(points, dtype=float)[:, :3]
    return np.column_stack([p[:, 0], -p[:, 1], -p[:, 2] * depth_weight])


def _limb_world(
    upper: np.ndarray, lower: np.ndarray, rest_dir: np.ndarray, bend_rest: np.ndarray, prev: np.ndarray | None
) -> tuple[np.ndarray, np.ndarray]:
    """World rotations for a two-segment limb (upper arm + forearm, thigh + shin).

    ``bend_rest`` is the direction the lower segment moves towards when the
    joint flexes, expressed in the rest pose.
    """
    a = normalize(upper)
    b_full = normalize(lower)
    b_perp = b_full - np.dot(b_full, a) * a
    if np.linalg.norm(b_perp) > _BEND_MIN:
        # rest frame: rest_dir, bend_rest, and their cross product
        rest_third = np.cross(rest_dir, bend_rest)
        rest_m = np.column_stack([rest_dir, bend_rest, rest_third])
        bend = normalize(b_perp)
        obs_m = np.column_stack([a, bend, np.cross(a, bend)])
        upper_w = q_from_matrix(obs_m @ rest_m.T)
    else:
        # Straight limb: keep the previous twist if we have one.
        base = prev if prev is not None else q_identity()
        cur = q_rotate(base, rest_dir)
        upper_w = q_mul(q_from_two_vectors(cur, a), base)
    # Hinge: rotate the upper's frame so its axis meets the lower segment.
    lower_w = q_mul(q_from_two_vectors(q_rotate(upper_w, rest_dir), b_full), upper_w)
    return upper_w, lower_w


def local_from_world(world: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Convert world rotations to parent-relative local rotations."""
    local: dict[str, np.ndarray] = {}
    for bone, q in world.items():
        parent = PARENT.get(bone)
        while parent is not None and parent not in world:
            parent = PARENT.get(parent)
        pw = world[parent] if parent is not None else q_identity()
        local[bone] = q_mul(q_inv(pw), q)
    return local


class BodySolver:
    def __init__(self) -> None:
        self._prev: dict[str, np.ndarray] = {}

    def solve(
        self,
        world_lm: np.ndarray,
        visibility: np.ndarray,
        full: bool,
        depth_weight: float = 1.0,
        vis_min: float = 0.5,
        image_lm: np.ndarray | None = None,
    ) -> dict[str, np.ndarray]:
        """Return *world* rotations for the torso and for every limb that is
        actually seen. A limb whose joints are not visible or lie outside the
        image (``image_lm``, normalized coords) is left out; the caller shows
        it in the idle pose."""
        p = to_avatar(world_lm, depth_weight)
        vis = np.asarray(visibility, dtype=float)
        W: dict[str, np.ndarray] = {}

        def seen(*idx: int) -> bool:
            if min(vis[i] for i in idx) < vis_min:
                return False
            if image_lm is None:
                return True
            lo, hi = FRAME_MARGIN, 1.0 - FRAME_MARGIN
            return all(lo <= image_lm[i, 0] <= hi and lo <= image_lm[i, 1] <= hi for i in idx)

        sh_l, sh_r = p[P.L_SHOULDER], p[P.R_SHOULDER]
        hip_l, hip_r = p[P.L_HIP], p[P.R_HIP]
        sh_mid, hip_mid = 0.5 * (sh_l + sh_r), 0.5 * (hip_l + hip_r)
        up = sh_mid - hip_mid
        if np.linalg.norm(up) < 1e-6:
            up = Y.copy()

        chest = q_from_basis(sh_l - sh_r, up)
        if full and seen(P.L_HIP, P.R_HIP):
            hips = q_from_basis(hip_l - hip_r, up)
        else:
            # Lower body not tracked: keep the hips at rest, the spine takes half.
            hips = q_identity()
        W["hips"] = hips
        W["spine"] = q_slerp(hips, chest, 0.5)
        W["chest"] = chest

        for side in ("left", "right"):
            s, e, w = (P.L_SHOULDER, P.L_ELBOW, P.L_WRIST) if side == "left" else (P.R_SHOULDER, P.R_ELBOW, P.R_WRIST)
            if not seen(s, e):
                continue
            prev = self._prev.get(f"{side}UpperArm")
            if seen(w):
                # Elbow flexion with palms down in the T-pose moves the forearm forward (+Z).
                upper, lower = _limb_world(p[e] - p[s], p[w] - p[e], arm_rest_dir(side), Z, prev)
            else:
                # Wrist out of view: aim the upper arm, give the forearm its idle bend.
                base = prev if prev is not None else q_identity()
                upper = q_mul(q_from_two_vectors(q_rotate(base, arm_rest_dir(side)), p[e] - p[s]), base)
                lower = q_mul(upper, idle(f"{side}LowerArm"))
            W[f"{side}UpperArm"] = upper
            W[f"{side}LowerArm"] = lower

        if full:
            for side in ("left", "right"):
                h, k, a, f = (
                    (P.L_HIP, P.L_KNEE, P.L_ANKLE, P.L_FOOT)
                    if side == "left"
                    else (P.R_HIP, P.R_KNEE, P.R_ANKLE, P.R_FOOT)
                )
                if not seen(h, k):
                    continue
                prev = self._prev.get(f"{side}UpperLeg")
                # Knee flexion moves the shin backwards (-Z).
                upper, lower = _limb_world(p[k] - p[h], p[a] - p[k], -Y, -Z, prev)
                if not seen(a):
                    lower = upper
                W[f"{side}UpperLeg"] = upper
                W[f"{side}LowerLeg"] = lower
                if seen(a, f):
                    foot_dir = p[f] - p[a]
                    W[f"{side}Foot"] = q_mul(q_from_two_vectors(q_rotate(lower, Z), foot_dir), lower)

        self._prev = W
        return W


# Joint limits (radians) applied to *local* rotations
LIMITS = {
    "spine": math.radians(30), "chest": math.radians(30),
    "neck": math.radians(40), "head": math.radians(60),
    "leftLowerArm": math.radians(155), "rightLowerArm": math.radians(155),
    "leftHand": math.radians(80), "rightHand": math.radians(80),
    "leftLowerLeg": math.radians(150), "rightLowerLeg": math.radians(150),
    "leftFoot": math.radians(50), "rightFoot": math.radians(50),
}  # fmt: skip


def apply_limits(local: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    return {k: q_clamp_angle(q, LIMITS[k]) if k in LIMITS else q for k, q in local.items()}


def head_and_neck(head_world: np.ndarray, chest_world: np.ndarray, neck_share: float) -> tuple[np.ndarray, np.ndarray]:
    """Split head rotation relative to the chest into neck and head locals."""
    rel = q_mul(q_inv(chest_world), head_world)
    neck = q_slerp(q_identity(), rel, neck_share)
    head = q_mul(q_inv(neck), rel)
    return neck, head
