"""VMC protocol sender (OSC over UDP).

Spec: https://protocol.vmc.info/ . Receivers (VSeeFace, Warudo, VNyan,
VMC4B for Blender, ...) listen on UDP 39539 by default.

Coordinate conversion: vtrack uses the three-vrm / glTF frame (right-handed,
avatar faces +Z). Unity is left-handed with the same up and forward axes,
which is a mirror of the X axis: position (x, y, z) -> (-x, y, z) and
quaternion (x, y, z, w) -> (x, -y, -z, w).
"""

from __future__ import annotations

import numpy as np
from pythonosc.osc_bundle_builder import IMMEDIATELY, OscBundleBuilder
from pythonosc.osc_message_builder import OscMessageBuilder
from pythonosc.udp_client import SimpleUDPClient

from ..frame import Frame
from ..solve.face import ARKIT_NAMES
from ..solve.rig import unity_bone_name

DEFAULT_PORT = 39539

# VRM 1.0 preset -> VRM 0.x BlendShapePreset name (what most VMC receivers expect)
VRM0_EXPRESSIONS = {
    "aa": "A", "ih": "I", "ou": "U", "ee": "E", "oh": "O",
    "blinkLeft": "Blink_L", "blinkRight": "Blink_R",
    "happy": "Joy", "angry": "Angry", "sad": "Sorrow", "relaxed": "Fun",
    "surprised": "Surprised",
}  # fmt: skip


def to_unity_quat(q) -> tuple[float, float, float, float]:
    return float(q[0]), float(-q[1]), float(-q[2]), float(q[3])


def to_unity_pos(p) -> tuple[float, float, float]:
    return float(-p[0]), float(p[1]), float(p[2])


def _msg(address: str, *args):
    b = OscMessageBuilder(address=address)
    for a in args:
        b.add_arg(a)
    return b.build()


def build_messages(frame: Frame, hips_height: float = 1.0) -> list:
    msgs = [_msg("/VMC/Ext/OK", 1), _msg("/VMC/Ext/T", float(frame.t))]
    root = frame.root if frame.root is not None else np.zeros(3)
    msgs.append(_msg("/VMC/Ext/Root/Pos", "root", *to_unity_pos(np.zeros(3)), 0.0, 0.0, 0.0, 1.0))
    for name, q in frame.bones.items():
        # Bone positions are local offsets; receivers keep the avatar's own
        # proportions for every bone except Hips, so send zeros there.
        pos = (0.0, 0.0, 0.0)
        if name == "hips":
            pos = to_unity_pos(np.array([root[0], hips_height + root[1], root[2]]))
        msgs.append(_msg("/VMC/Ext/Bone/Pos", unity_bone_name(name), *pos, *to_unity_quat(q)))
    for name, v in frame.expressions.items():
        out = VRM0_EXPRESSIONS.get(name)
        if out is None and name in ARKIT_NAMES:
            # Perfect-sync avatars name these with a capital first letter in Unity.
            out = name[0].upper() + name[1:]
        if out is not None:
            msgs.append(_msg("/VMC/Ext/Blend/Val", out, float(v)))
    msgs.append(_msg("/VMC/Ext/Blend/Apply"))
    return msgs


class VMCSender:
    def __init__(
        self, host: str = "127.0.0.1", port: int = DEFAULT_PORT, hips_height: float = 1.0, max_bundle: int = 1200
    ):
        self.client = SimpleUDPClient(host, port)
        self.hips_height = hips_height
        self.max_bundle = max_bundle

    def send(self, frame: Frame) -> None:
        msgs = build_messages(frame, self.hips_height)
        # Split into bundles that stay under a safe UDP payload size.
        bundle = OscBundleBuilder(IMMEDIATELY)
        size = 0
        for m in msgs:
            if size + m.size > self.max_bundle and size:
                self.client.send(bundle.build())
                bundle = OscBundleBuilder(IMMEDIATELY)
                size = 0
            bundle.add_content(m)
            size += m.size + 4
        if size:
            self.client.send(bundle.build())
