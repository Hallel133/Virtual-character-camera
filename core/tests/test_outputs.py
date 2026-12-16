import json
import socket
import urllib.request

import numpy as np
from pythonosc.osc_bundle import OscBundle
from websockets.sync.client import connect

from vtrack.frame import Frame
from vtrack.mathx import q_from_axis_angle
from vtrack.output.vmc import VMCSender, build_messages, to_unity_quat
from vtrack.output.ws import FrameServer
from vtrack.solve.rig import unity_bone_name


def _frame():
    return Frame(
        t=1.0,
        profile="upper",
        bones={"head": q_from_axis_angle(np.array([0, 1.0, 0]), 0.3), "leftThumbMetacarpal": np.array([0, 0, 0, 1.0])},
        expressions={"aa": 0.5, "blinkLeft": 1.0, "jawOpen": 0.4},
        look_at=(5.0, -2.0),
    )


def test_unity_names():
    assert unity_bone_name("leftUpperArm") == "LeftUpperArm"
    assert unity_bone_name("rightThumbMetacarpal") == "RightThumbProximal"
    assert unity_bone_name("leftThumbProximal") == "LeftThumbIntermediate"
    assert unity_bone_name("head") == "Head"


def test_unity_quat_mirrors_x():
    # A yaw to the avatar's left in glTF must stay a yaw to the left in Unity:
    # mirroring X flips the sign of the y and z components.
    q = q_from_axis_angle(np.array([0, 1.0, 0]), 0.3)
    u = to_unity_quat(q)
    assert u[1] == -q[1] and u[0] == q[0] and u[3] == q[3]


def test_vmc_messages():
    msgs = build_messages(_frame())
    by = {}
    for m in msgs:
        by.setdefault(m.address, []).append(m.params)
    assert ["Head"] == [p[0] for p in by["/VMC/Ext/Bone/Pos"] if p[0] == "Head"]
    blend = {p[0]: p[1] for p in by["/VMC/Ext/Blend/Val"]}
    assert blend["A"] == 0.5 and blend["Blink_L"] == 1.0 and abs(blend["JawOpen"] - 0.4) < 1e-6
    assert "/VMC/Ext/Blend/Apply" in by


def test_vmc_udp_roundtrip():
    rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    rx.bind(("127.0.0.1", 0))
    rx.settimeout(2)
    VMCSender("127.0.0.1", rx.getsockname()[1]).send(_frame())
    data, _ = rx.recvfrom(65535)
    assert OscBundle.dgram_is_bundle(data)
    assert OscBundle(data).num_contents > 3
    rx.close()


def test_ws_server_serves_viewer_and_frames():
    received = []
    srv = FrameServer("127.0.0.1", 0, on_command=received.append, hello=lambda: {"type": "cameras", "list": []})
    # port 0 is not reported back by the API; pick a free port instead
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    srv.port = s.getsockname()[1]
    s.close()
    srv.start()
    try:
        html = urllib.request.urlopen(srv.url, timeout=3).read().decode()
        # The built overlay (app/ui) if it was copied in, else the bundled viewer page.
        assert "<canvas" in html or "three-vrm" in html
        with connect(f"ws://127.0.0.1:{srv.port}/ws", open_timeout=3) as ws:
            assert json.loads(ws.recv(timeout=3))["type"] == "cameras"  # hello on connect
            ws.send(json.dumps({"cmd": "calibrate"}))
            for _ in range(50):
                if srv.client_count:
                    break
                import time

                time.sleep(0.02)
            srv.publish(_frame())
            msg = json.loads(ws.recv(timeout=3))
        assert msg["type"] == "frame" and msg["profile"] == "upper"
        assert msg["expressions"]["aa"] == 0.5
        assert received == [{"cmd": "calibrate"}]
    finally:
        srv.stop()
