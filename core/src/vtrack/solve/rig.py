"""VRM 1.0 humanoid bone definitions used by the solvers.

All rotations vtrack produces are *local* rotations of VRM 1.0 normalized
human bones (three-vrm ``getNormalizedBoneNode``). In the normalized rig every
bone's rest rotation is identity and the rest pose is a T-pose, so a bone's
world rotation is just the product of the local rotations down its chain.
"""

from __future__ import annotations

import numpy as np

from ..mathx import normalize

FINGERS = ("Thumb", "Index", "Middle", "Ring", "Little")
SIDES = ("left", "right")

# bone -> parent (only the bones vtrack drives, plus required intermediates)
PARENT: dict[str, str | None] = {
    "hips": None,
    "spine": "hips",
    "chest": "spine",
    "neck": "chest",
    "head": "neck",
}
for _s in SIDES:
    PARENT[f"{_s}Shoulder"] = "chest"
    PARENT[f"{_s}UpperArm"] = f"{_s}Shoulder"
    PARENT[f"{_s}LowerArm"] = f"{_s}UpperArm"
    PARENT[f"{_s}Hand"] = f"{_s}LowerArm"
    PARENT[f"{_s}UpperLeg"] = "hips"
    PARENT[f"{_s}LowerLeg"] = f"{_s}UpperLeg"
    PARENT[f"{_s}Foot"] = f"{_s}LowerLeg"
    PARENT[f"{_s}ThumbMetacarpal"] = f"{_s}Hand"
    PARENT[f"{_s}ThumbProximal"] = f"{_s}ThumbMetacarpal"
    PARENT[f"{_s}ThumbDistal"] = f"{_s}ThumbProximal"
    for _f in FINGERS[1:]:
        PARENT[f"{_s}{_f}Proximal"] = f"{_s}Hand"
        PARENT[f"{_s}{_f}Intermediate"] = f"{_s}{_f}Proximal"
        PARENT[f"{_s}{_f}Distal"] = f"{_s}{_f}Intermediate"

BONES: tuple[str, ...] = tuple(PARENT)

X = np.array([1.0, 0.0, 0.0])
Y = np.array([0.0, 1.0, 0.0])
Z = np.array([0.0, 0.0, 1.0])


def side_sign(side: str) -> float:
    """+1 for the avatar's left (+X), -1 for its right."""
    return 1.0 if side == "left" else -1.0


def arm_rest_dir(side: str) -> np.ndarray:
    return side_sign(side) * X


def thumb_rest_dir(side: str) -> np.ndarray:
    # VRM 1.0 T-pose: thumb 45 degrees between the arm axis and forward.
    return normalize(np.array([side_sign(side), 0.0, 1.0]))


# MediaPipe pose landmark indices
class P:
    NOSE = 0
    L_SHOULDER, R_SHOULDER = 11, 12
    L_ELBOW, R_ELBOW = 13, 14
    L_WRIST, R_WRIST = 15, 16
    L_PINKY, R_PINKY = 17, 18
    L_INDEX, R_INDEX = 19, 20
    L_HIP, R_HIP = 23, 24
    L_KNEE, R_KNEE = 25, 26
    L_ANKLE, R_ANKLE = 27, 28
    L_HEEL, R_HEEL = 29, 30
    L_FOOT, R_FOOT = 31, 32


# MediaPipe hand landmark chains: (mcp, pip, dip, tip) per finger
HAND_CHAINS = {
    "Thumb": (1, 2, 3, 4),
    "Index": (5, 6, 7, 8),
    "Middle": (9, 10, 11, 12),
    "Ring": (13, 14, 15, 16),
    "Little": (17, 18, 19, 20),
}

# VRM 1.0 name -> Unity HumanBodyBones name (used by the VMC protocol).
# VRM 1.0 thumbs are Metacarpal/Proximal/Distal; Unity's are Proximal/Intermediate/Distal.
_UNITY_THUMB = {"ThumbMetacarpal": "ThumbProximal", "ThumbProximal": "ThumbIntermediate"}


def unity_bone_name(vrm_name: str) -> str:
    for side in SIDES:
        if vrm_name.startswith(side):
            rest = vrm_name[len(side) :]
            rest = _UNITY_THUMB.get(rest, rest)
            return side.capitalize() + rest
    return vrm_name[0].upper() + vrm_name[1:]


# -- Idle pose ----------------------------------------------------------------
# Relaxed standing pose used for every bone that is not tracked (arms out of
# frame, fingers when no hand is seen, legs in the upper-body profile). Without
# it an untracked bone keeps the identity rotation, which in the normalized rig
# is the T-pose. Values are local rotations.

# Bone groups: each group is held and faded to idle as one unit.
GROUPS: dict[str, tuple[str, ...]] = {
    "torso": ("hips", "spine", "chest"),
    "leftArm": ("leftUpperArm", "leftLowerArm"),
    "rightArm": ("rightUpperArm", "rightLowerArm"),
    "leftHand": ("leftHand",)
    + tuple(f"left{f}{j}" for f in FINGERS[1:] for j in ("Proximal", "Intermediate", "Distal"))
    + ("leftThumbMetacarpal", "leftThumbProximal", "leftThumbDistal"),
    "rightHand": ("rightHand",)
    + tuple(f"right{f}{j}" for f in FINGERS[1:] for j in ("Proximal", "Intermediate", "Distal"))
    + ("rightThumbMetacarpal", "rightThumbProximal", "rightThumbDistal"),
    "leftLeg": ("leftUpperLeg", "leftLowerLeg", "leftFoot"),
    "rightLeg": ("rightUpperLeg", "rightLowerLeg", "rightFoot"),
}


def _axis_angle(axis, deg: float) -> np.ndarray:
    import math

    from ..mathx import q_from_axis_angle

    return q_from_axis_angle(np.asarray(axis, dtype=float), math.radians(deg))


def _build_idle(
    arm_down: float = 70.0, arm_forward: float = 8.0, elbow: float = 20.0, finger_curl=(15.0, 20.0, 10.0)
) -> dict[str, np.ndarray]:
    from ..mathx import q_mul

    pose: dict[str, np.ndarray] = {}
    for side in SIDES:
        s = side_sign(side)
        # Lower the arm about Z, then swing it slightly forward about Y.
        pose[f"{side}UpperArm"] = q_mul(_axis_angle(Y, -s * arm_forward), _axis_angle(Z, -s * arm_down))
        # Elbow hinge: forearm bends towards +Z in the arm's own frame.
        pose[f"{side}LowerArm"] = _axis_angle(Y, -s * elbow)
        curl_axis = -s * Z  # rest direction x (-Y), see hands.curl_axis
        for f in FINGERS[1:]:
            for j, deg in zip(("Proximal", "Intermediate", "Distal"), finger_curl, strict=True):
                pose[f"{side}{f}{j}"] = _axis_angle(curl_axis, deg)
        pose[f"{side}ThumbProximal"] = _axis_angle(curl_axis, 10.0)
        pose[f"{side}ThumbDistal"] = _axis_angle(curl_axis, 10.0)
    return pose


IDLE_POSE: dict[str, np.ndarray] = _build_idle()


def idle(bone: str) -> np.ndarray:
    from ..mathx import q_identity

    q = IDLE_POSE.get(bone)
    return q.copy() if q is not None else q_identity()
