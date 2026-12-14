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
