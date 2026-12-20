"""Smoke test of a frozen tracker build (CI and local).

    uv run python packaging/smoke.py dist/vtrack-server/vtrack-server

Starts it in app mode on a generated video clip, checks the ready line, the
state message and that frames flow, then closes stdin and expects it to exit.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
from websockets.sync.client import connect


def make_clip(path: Path) -> None:
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 30, (320, 240))
    for i in range(60):
        w.write(np.full((240, 320, 3), (i * 4) % 255, np.uint8))
    w.release()


def main(exe: str) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        clip = Path(tmp) / "clip.avi"
        make_clip(clip)
        env_args = [exe, "run", "--app", "--port", "0", "--source", str(clip)]
        p = subprocess.Popen(env_args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        t0 = time.time()
        line = p.stdout.readline()
        ready = json.loads(line)
        print(f"ready after {time.time() - t0:.1f}s: {ready}")
        with connect(f"ws://127.0.0.1:{ready['port']}/ws", open_timeout=10) as ws:
            state = json.loads(ws.recv(timeout=20))
            assert state["type"] == "state", state
            print("models:", state["delegates"], "error:", state["error"])
            frames, t1 = 0, time.time()
            while time.time() - t1 < 3:
                frames += json.loads(ws.recv(timeout=20))["type"] == "frame"
            print("frames in 3 s:", frames)
            assert frames > 10, "too few frames"
        p.stdin.close()
        p.wait(timeout=15)
        print("exit code after stdin closed:", p.returncode)
        assert p.returncode == 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
