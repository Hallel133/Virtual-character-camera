"""Frame sources: a live camera (latest-frame, never queues) and a video file."""

from __future__ import annotations

import sys
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass

import cv2
import numpy as np


def default_backend() -> int:
    if sys.platform == "darwin":
        return cv2.CAP_AVFOUNDATION
    if sys.platform == "win32":
        return cv2.CAP_MSMF
    return cv2.CAP_V4L2


@dataclass
class CameraDevice:
    index: int
    name: str
    backend: int


def list_cameras() -> list[CameraDevice]:
    try:
        from cv2_enumerate_cameras import enumerate_cameras

        cams = enumerate_cameras(default_backend())
        if cams:
            return [CameraDevice(c.index, c.name, c.backend) for c in cams]
    except Exception:  # noqa: BLE001 - enumeration is best effort
        pass
    found = []
    for i in range(4):
        cap = cv2.VideoCapture(i, default_backend())
        if cap.isOpened():
            found.append(CameraDevice(i, f"Camera {i}", default_backend()))
        cap.release()
    return found


class CameraSource:
    """Grabs frames on a background thread and keeps only the newest one, so
    the tracker always works on the freshest image instead of a queue."""

    def __init__(self, index: int = 0, width: int = 1280, height: int = 720, fps: int = 30, backend: int | None = None):
        self.cap = cv2.VideoCapture(index, default_backend() if backend is None else backend)
        if not self.cap.isOpened():
            raise RuntimeError(f"cannot open camera {index} (check camera permission)")
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.cap.set(cv2.CAP_PROP_FPS, fps)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._frame: np.ndarray | None = None
        self._t = 0.0
        self._seq = 0
        self._cond = threading.Condition()
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="vtrack-cam", daemon=True)
        self._thread.start()

    @property
    def size(self) -> tuple[int, int]:
        return int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    def _loop(self) -> None:
        while self._running:
            ok, frame = self.cap.read()
            t = time.monotonic()
            if not ok:
                time.sleep(0.01)
                continue
            with self._cond:
                self._frame, self._t = frame, t
                self._seq += 1
                self._cond.notify_all()

    def read(self, last_seq: int = -1, timeout: float = 1.0) -> tuple[np.ndarray, float, int] | None:
        """Wait for a frame newer than ``last_seq``; returns (bgr, t, seq)."""
        with self._cond:
            if not self._cond.wait_for(lambda: self._seq != last_seq and self._frame is not None, timeout):
                return None
            return self._frame, self._t, self._seq

    def frames(self) -> Iterator[tuple[np.ndarray, float]]:
        seq = -1
        while self._running:
            r = self.read(seq)
            if r is None:
                continue
            frame, t, seq = r
            yield frame, t

    def close(self) -> None:
        self._running = False
        self._thread.join(1)
        self.cap.release()


class VideoSource:
    """Reads a video file with timestamps from the file's frame rate."""

    def __init__(self, path: str, realtime: bool = False):
        self.cap = cv2.VideoCapture(path)
        if not self.cap.isOpened():
            raise RuntimeError(f"cannot open video {path}")
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.count = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.realtime = realtime

    @property
    def size(self) -> tuple[int, int]:
        return int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    def frames(self) -> Iterator[tuple[np.ndarray, float]]:
        i = 0
        start = time.monotonic()
        while True:
            ok, frame = self.cap.read()
            if not ok:
                return
            t = i / self.fps
            if self.realtime:
                delay = start + t - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
            yield frame, t
            i += 1

    def close(self) -> None:
        self.cap.release()
