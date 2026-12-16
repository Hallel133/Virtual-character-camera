"""Debug overlay: landmarks, skeleton and live values on the camera image."""

from __future__ import annotations

import cv2
import numpy as np

from .detect.runner import Detections
from .frame import Frame

_POSE_EDGES = [
    (11, 12),
    (11, 13),
    (13, 15),
    (12, 14),
    (14, 16),
    (11, 23),
    (12, 24),
    (23, 24),
    (23, 25),
    (25, 27),
    (24, 26),
    (26, 28),
    (27, 31),
    (28, 32),
]
_HAND_EDGES = [
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),
    (5, 9),
    (9, 10),
    (10, 11),
    (11, 12),
    (9, 13),
    (13, 14),
    (14, 15),
    (15, 16),
    (13, 17),
    (0, 17),
    (17, 18),
    (18, 19),
    (19, 20),
]
_BARS = ("aa", "ih", "ou", "ee", "oh", "blinkLeft", "blinkRight", "happy", "angry", "sad", "surprised")
_GREEN, _BLUE, _WHITE, _GREY = (80, 200, 80), (230, 150, 40), (240, 240, 240), (60, 60, 60)


def _px(pts: np.ndarray, w: int, h: int) -> np.ndarray:
    return np.column_stack([pts[:, 0] * w, pts[:, 1] * h]).astype(int)


def draw_debug(image: np.ndarray, det: Detections | None, frame: Frame, fps: float, hud: bool = True) -> np.ndarray:
    """``image`` must be the image the detector saw (already mirrored)."""
    out = image.copy()
    h, w = out.shape[:2]
    if det is not None:
        if det.face_landmarks is not None:
            for x, y in _px(det.face_landmarks[::4], w, h):
                cv2.circle(out, (int(x), int(y)), 1, _WHITE, -1, cv2.LINE_AA)
        if det.pose_image is not None:
            p = _px(det.pose_image, w, h)
            for a, b in _POSE_EDGES:
                if det.pose_visibility[a] > 0.5 and det.pose_visibility[b] > 0.5:
                    cv2.line(out, tuple(p[a]), tuple(p[b]), _GREEN, 2, cv2.LINE_AA)
        for hand in det.hands:
            p = _px(hand.image, w, h)
            for a, b in _HAND_EDGES:
                cv2.line(out, tuple(p[a]), tuple(p[b]), _BLUE, 2, cv2.LINE_AA)

    if not hud:
        return out
    # HUD
    cv2.rectangle(out, (0, 0), (230, 40 + 18 * len(_BARS)), (20, 20, 20), -1)
    total = frame.timings.get("total", 0.0)
    cv2.putText(
        out,
        f"{frame.profile}  {fps:4.1f} fps  {total:4.1f} ms",
        (8, 22),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        _WHITE,
        1,
        cv2.LINE_AA,
    )
    for i, name in enumerate(_BARS):
        y = 40 + 18 * i
        v = frame.expressions.get(name, 0.0)
        cv2.putText(out, name, (8, y + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.4, _WHITE, 1, cv2.LINE_AA)
        cv2.rectangle(out, (90, y), (220, y + 12), _GREY, -1)
        cv2.rectangle(out, (90, y), (90 + int(130 * v), y + 12), _GREEN, -1)
    return out
