"""Runs the MediaPipe Tasks landmarkers on one frame.

The landmarkers use VIDEO mode (synchronous, with tracking between frames).
Face, pose and hands run in parallel threads; MediaPipe releases the GIL
during inference. Replay of a recorded clip is therefore deterministic.
"""

from __future__ import annotations

import os

# Quiet MediaPipe / LiteRT start-up logging unless the user asked for it.
os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import time  # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402
from dataclasses import dataclass, field  # noqa: E402

import mediapipe as mp  # noqa: E402
import numpy as np  # noqa: E402
from mediapipe.tasks.python import BaseOptions, vision  # noqa: E402

from .models import model_path  # noqa: E402


@dataclass
class HandDetection:
    image: np.ndarray  # (21, 3) normalized image coords
    world: np.ndarray  # (21, 3) metres, hand-centred
    score: float


@dataclass
class Detections:
    face_blendshapes: dict[str, float] | None = None
    face_matrix: np.ndarray | None = None
    face_landmarks: np.ndarray | None = None  # (478, 3) normalized
    pose_image: np.ndarray | None = None  # (33, 3) normalized
    pose_world: np.ndarray | None = None  # (33, 3) metres, hip-centred
    pose_visibility: np.ndarray | None = None  # (33,)
    hands: list[HandDetection] = field(default_factory=list)
    timings: dict[str, float] = field(default_factory=dict)


def _arr(landmarks, with_vis: bool = False):
    pts = np.array([[lm.x, lm.y, lm.z] for lm in landmarks], dtype=float)
    if not with_vis:
        return pts
    vis = np.array([lm.visibility if lm.visibility is not None else 0.0 for lm in landmarks])
    return pts, vis


class Detector:
    def __init__(self, num_threads: int | None = None):
        self._threads = num_threads
        self._face = None
        self._pose: dict[str, object] = {}
        self._hand = None
        self._pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="vtrack-det")
        self._last_ts = -1

    def _base(self, name: str) -> BaseOptions:
        return BaseOptions(model_asset_path=str(model_path(name)), cpu_num_threads=self._threads)

    def _face_lm(self):
        if self._face is None:
            self._face = vision.FaceLandmarker.create_from_options(
                vision.FaceLandmarkerOptions(
                    base_options=self._base("face"),
                    running_mode=vision.RunningMode.VIDEO,
                    num_faces=1,
                    output_face_blendshapes=True,
                    output_facial_transformation_matrixes=True,
                    min_face_detection_confidence=0.5,
                    min_tracking_confidence=0.5,
                )
            )
        return self._face

    def _pose_lm(self, full: bool):
        key = "pose_full" if full else "pose_lite"
        if key not in self._pose:
            # Keep only one pose model in memory; profile switches are rare (hysteresis).
            for other in list(self._pose):
                self._pose.pop(other).close()
            self._pose[key] = vision.PoseLandmarker.create_from_options(
                vision.PoseLandmarkerOptions(
                    base_options=self._base(key),
                    running_mode=vision.RunningMode.VIDEO,
                    num_poses=1,
                    min_pose_detection_confidence=0.5,
                    min_tracking_confidence=0.5,
                )
            )
        return self._pose[key]

    def _hand_lm(self):
        if self._hand is None:
            self._hand = vision.HandLandmarker.create_from_options(
                vision.HandLandmarkerOptions(
                    base_options=self._base("hand"),
                    running_mode=vision.RunningMode.VIDEO,
                    num_hands=2,
                    min_hand_detection_confidence=0.5,
                    min_tracking_confidence=0.5,
                )
            )
        return self._hand

    def warmup(self, pose: bool = True, hands: bool = True) -> None:
        self._face_lm()
        if pose:
            self._pose_lm(False)
        if hands:
            self._hand_lm()

    # -- per-model runners --------------------------------------------------
    @staticmethod
    def _timed(fn, *args):
        t0 = time.perf_counter()
        out = fn(*args)
        return out, (time.perf_counter() - t0) * 1000.0

    def _run_face(self, image, ts):
        r = self._face_lm().detect_for_video(image, ts)
        if not r.face_landmarks:
            return None
        bs = {c.category_name: float(c.score) for c in r.face_blendshapes[0]} if r.face_blendshapes else {}
        mat = np.array(r.facial_transformation_matrixes[0], dtype=float) if r.facial_transformation_matrixes else None
        return bs, mat, _arr(r.face_landmarks[0])

    def _run_pose(self, image, ts, full):
        r = self._pose_lm(full).detect_for_video(image, ts)
        if not r.pose_landmarks:
            return None
        img, vis = _arr(r.pose_landmarks[0], with_vis=True)
        return img, _arr(r.pose_world_landmarks[0]), vis

    def _run_hands(self, image, ts):
        r = self._hand_lm().detect_for_video(image, ts)
        out = []
        for i, lms in enumerate(r.hand_landmarks):
            score = float(r.handedness[i][0].score) if r.handedness else 1.0
            out.append(HandDetection(_arr(lms), _arr(r.hand_world_landmarks[i]), score))
        return out

    def detect(
        self, rgb: np.ndarray, t_ms: int, *, pose: bool, pose_full: bool = False, hands: bool = False
    ) -> Detections:
        # VIDEO mode requires strictly increasing timestamps.
        ts = max(int(t_ms), self._last_ts + 1)
        self._last_ts = ts
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
        jobs = {"face": self._pool.submit(self._timed, self._run_face, image, ts)}
        if pose:
            jobs["pose"] = self._pool.submit(self._timed, self._run_pose, image, ts, pose_full)
        if hands:
            jobs["hands"] = self._pool.submit(self._timed, self._run_hands, image, ts)

        d = Detections()
        face, d.timings["face"] = jobs["face"].result()
        if face:
            d.face_blendshapes, d.face_matrix, d.face_landmarks = face
        if "pose" in jobs:
            res, d.timings["pose"] = jobs["pose"].result()
            if res:
                d.pose_image, d.pose_world, d.pose_visibility = res
        if "hands" in jobs:
            d.hands, d.timings["hands"] = jobs["hands"].result()
        return d

    def close(self) -> None:
        self._pool.shutdown(wait=True)
        for lm in [self._face, self._hand, *self._pose.values()]:
            if lm is not None:
                lm.close()
        self._face = self._hand = None
        self._pose.clear()

    def __enter__(self) -> Detector:
        return self

    def __exit__(self, *exc) -> None:
        self.close()
