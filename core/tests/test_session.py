"""Session: the app protocol without a camera (file source, fake detector)."""

import json
import struct
import time
import urllib.request

import cv2
import numpy as np
import pytest
from test_idle import FakeDetector
from websockets.exceptions import InvalidStatus
from websockets.sync.client import connect

from vtrack.config import TrackerConfig
from vtrack.detect.runner import Detections
from vtrack.pipeline import Tracker
from vtrack.session import AVATAR_INVALID, Session


@pytest.fixture()
def clip(tmp_path):
    path = tmp_path / "clip.avi"
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 30, (64, 48))
    for i in range(30):
        w.write(np.full((48, 64, 3), i * 8, np.uint8))
    w.release()
    return str(path)


@pytest.fixture()
def vrm(tmp_path):
    path = tmp_path / "a.vrm"
    path.write_bytes(b"glTF" + struct.pack("<II", 2, 12))
    return str(path)


def _session(clip, **kw):
    fake = FakeDetector()
    fake.next = Detections(face_blendshapes={}, face_matrix=np.eye(4))
    tracker = Tracker(TrackerConfig(profile="face"), detector=fake)
    fake.delegates = {}
    fake.warmup = lambda: None
    return Session(TrackerConfig(), source=clip, port=0, persist=False, tracker=tracker, **kw)


def test_pause_releases_source_and_resume_reopens(clip):
    s = _session(clip).start()
    try:
        assert s.cam is not None and s.tracking
        s.apply_now({"cmd": "tracking", "value": False})
        assert s.cam is None and s.state()["tracking"] is False
        s.apply_now({"cmd": "tracking", "value": True})
        assert s.cam is not None and s.state()["tracking"] is True
    finally:
        s.close()


def test_avatar_only_accepts_vrm(clip, vrm, tmp_path):
    s = _session(clip).start()
    try:
        s.apply_now({"cmd": "avatar", "path": vrm})
        assert s.state()["avatar"]["kind"] == "vrm"
        body = urllib.request.urlopen(f"{s.server.url}avatar.vrm", timeout=3).read()
        assert body.startswith(b"glTF")
        bad = tmp_path / "secret.vrm"
        bad.write_text("not a model")
        s.apply_now({"cmd": "avatar", "path": str(bad)})
        st = s.state()
        assert st["error"]["code"] == AVATAR_INVALID
        assert st["avatar"]["kind"] == "vrm"  # previous avatar kept
    finally:
        s.close()


def test_state_on_connect_and_frames_flow(clip):
    s = _session(clip).start()
    try:
        import threading

        th = threading.Thread(target=s.run, daemon=True)
        th.start()
        with connect(f"ws://127.0.0.1:{s.server.port}/ws", open_timeout=3) as ws:
            first = json.loads(ws.recv(timeout=3))
            assert first["type"] == "state" and first["source"]["kind"] == "file"
            ws.send(json.dumps({"cmd": "tracking", "value": False}))
            deadline = time.time() + 3
            while time.time() < deadline:
                m = json.loads(ws.recv(timeout=3))
                if m["type"] == "state":
                    assert m["tracking"] is False
                    break
            else:
                pytest.fail("no state after command")
    finally:
        s.stop()
        s.close()


def test_foreign_origin_rejected(clip):
    s = _session(clip).start()
    try:
        with pytest.raises(InvalidStatus):
            connect(f"ws://127.0.0.1:{s.server.port}/ws", origin="https://evil.example", open_timeout=3)
        with connect(f"ws://127.0.0.1:{s.server.port}/ws", origin="tauri://localhost", open_timeout=3) as ws:
            assert json.loads(ws.recv(timeout=3))["type"] == "state"
    finally:
        s.close()


def _png(path):
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 16)
    return str(path)


def test_png_slots_merge_and_threshold(clip, tmp_path):
    s = _session(clip).start()
    try:
        s.apply_now({"cmd": "avatar", "png": {"slots": {"idle_open": _png(tmp_path / "a.png")}}})
        s.apply_now({"cmd": "avatar", "png": {"slots": {"talk_open": _png(tmp_path / "b.png")}}})
        s.apply_now({"cmd": "avatar", "png": {"threshold": 0.5}})
        a = s.state()["avatar"]
        assert a["kind"] == "png" and set(a["slots"]) == {"idle_open", "talk_open"} and a["threshold"] == 0.5
        img = urllib.request.urlopen(s.server.url + "avatar/png/talk_open", timeout=3).read()
        assert img.startswith(b"\x89PNG")
    finally:
        s.close()


def test_dismiss_clears_error(clip, tmp_path):
    s = _session(clip).start()
    try:
        bad = tmp_path / "x.vrm"
        bad.write_text("nope")
        s.apply_now({"cmd": "avatar", "path": str(bad)})
        assert s.state()["error"]["code"] == AVATAR_INVALID
        s.apply_now({"cmd": "dismiss"})
        assert s.state()["error"] is None
    finally:
        s.close()
