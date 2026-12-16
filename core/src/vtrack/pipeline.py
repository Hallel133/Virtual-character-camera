"""Tracker: one camera image in, one Frame out."""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass, field

import cv2
import numpy as np

from .config import TrackerConfig
from .detect.runner import Detections, Detector, HandDetection
from .filter.confidence import HoldFade
from .filter.one_euro import FilterBank, OneEuro
from .frame import Frame
from .mathx import q_identity, q_mul
from .profiles import AutoProfile, Profile
from .solve.body import BodySolver, apply_limits, head_and_neck, local_from_world
from .solve.face import (
    VISEMES,
    BaselineTracker,
    FaceCalibration,
    NeutralPitch,
    head_rotation,
    perspective_fix,
    solve_face,
)
from .solve.hands import solve_hand
from .solve.rig import GROUPS, IDLE_POSE, P

_BLINKS = ("blinkLeft", "blinkRight")


@dataclass
class _Calibration:
    face: FaceCalibration = field(default_factory=FaceCalibration)
    root_center: np.ndarray | None = None


def assign_hands(
    hands: list[HandDetection], pose_image: np.ndarray | None, pose_vis: np.ndarray | None, vis_min: float
) -> dict[str, HandDetection]:
    """Match detected hands to the pose's wrists by image distance.

    MediaPipe's handedness label assumes a mirrored selfie image and is easy to
    get wrong, so the pose skeleton decides which hand is which.
    """
    if not hands or pose_image is None or pose_vis is None:
        return {}
    wrists = {"left": P.L_WRIST, "right": P.R_WRIST}
    pairs = []
    for side, idx in wrists.items():
        if pose_vis[idx] < vis_min:
            continue
        for i, h in enumerate(hands):
            d = float(np.linalg.norm(h.image[0, :2] - pose_image[idx, :2]))
            pairs.append((d, side, i))
    out: dict[str, HandDetection] = {}
    used: set[int] = set()
    for d, side, i in sorted(pairs):
        if side in out or i in used or d > 0.15:
            continue
        out[side] = hands[i]
        used.add(i)
    return out


class Tracker:
    def __init__(self, config: TrackerConfig | None = None, detector: Detector | None = None):
        self.cfg = config or TrackerConfig()
        self.detector = detector or Detector(self.cfg.delegate, self.cfg.threads)
        self.auto = AutoProfile(
            self.cfg.frames_to_upgrade,
            self.cfg.frames_to_downgrade,
            self.cfg.upper_visibility,
            self.cfg.full_visibility,
        )
        self.body = BodySolver()
        self.calib = _Calibration()
        self._calib_request = False
        self._lock = threading.Lock()
        self._reset_filters()
        self._face_hold = HoldFade(self.cfg.hold_seconds, self.cfg.fade_seconds)
        # One hold per bone group: a limb that stops being tracked keeps its last
        # pose for a moment, then eases into the idle pose.
        self._holds = {g: HoldFade(self.cfg.hold_seconds, self.cfg.fade_seconds) for g in GROUPS}
        self._last_pose_vis: np.ndarray | None = None
        self.last_detections: Detections | None = None

    def _reset_filters(self) -> None:
        f = self.cfg.filters
        self._f_head = FilterBank(f["head"], quat=True)
        self._f_body = FilterBank(f["body"], quat=True)
        self._f_fingers = FilterBank(f["fingers"], quat=True)
        self._f_expr = FilterBank(f["expressions"])
        self._f_mouth = FilterBank(f["mouth"])
        # Keep the learned resting face across settings changes unless the
        # baseline settings themselves changed.
        b = getattr(self, "_baseline", None)
        params = (self.cfg.baseline_window, self.cfg.baseline_percentile, self.cfg.baseline_cap)
        if b is None or (b.window, b.percentile, b.cap) != params:
            self._baseline = BaselineTracker(*params)
        n = getattr(self, "_neutral", None)
        nparams = (self.cfg.auto_neutral_window, self.cfg.auto_neutral_max_deg)
        if n is None or (n.window, round(math.degrees(n.max), 6)) != nparams:
            self._neutral = NeutralPitch(*nparams)
        self._f_blink = FilterBank(f["blink"])
        self._f_gaze = OneEuro(f["gaze"])
        self._f_root = OneEuro(f["root"])

    # -- public API ---------------------------------------------------------
    def close(self) -> None:
        self.detector.close()

    def __enter__(self) -> Tracker:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def set_config(self, cfg: TrackerConfig) -> None:
        with self._lock:
            self.cfg = cfg
            self._reset_filters()

    def request_calibration(self) -> None:
        """Use the next frame with a face as the neutral pose."""
        self._calib_request = True

    def effective_profile(self) -> Profile:
        fixed = Profile.parse(self.cfg.profile)
        return fixed if fixed is not None else self.auto.current

    def process(self, bgr: np.ndarray, t: float | None = None) -> Frame:
        """Process one BGR camera image captured at time ``t`` (seconds)."""
        t = time.monotonic() if t is None else t
        t0 = time.perf_counter()
        with self._lock:
            cfg = self.cfg
            h, w = bgr.shape[:2]
            if cfg.process_width and w > cfg.process_width:
                # The models resize internally anyway; a smaller input saves copies.
                scale = cfg.process_width / w
                bgr = cv2.resize(bgr, (cfg.process_width, round(h * scale)), interpolation=cv2.INTER_AREA)
            img = cv2.flip(bgr, 1) if cfg.mirror else bgr
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

            fixed = Profile.parse(cfg.profile)
            current = fixed if fixed is not None else self.auto.current
            run_pose = fixed is None or current >= Profile.UPPER
            run_hands = current >= Profile.UPPER and self._wrists_visible(cfg)
            det = self.detector.detect(
                rgb, int(t * 1000), pose=run_pose, pose_full=current == Profile.FULL, hands=run_hands
            )
            self.last_detections = det
            if fixed is None:
                current = self.auto.update(det.pose_visibility)
            self._last_pose_vis = det.pose_visibility
            frame = self._solve(det, t, current, cfg)
        frame.timings.update(det.timings)
        frame.timings["total"] = (time.perf_counter() - t0) * 1000.0
        return frame

    # -- internals ----------------------------------------------------------
    def _wrists_visible(self, cfg: TrackerConfig) -> bool:
        v = self._last_pose_vis
        if v is None:
            return False
        return max(v[P.L_WRIST], v[P.R_WRIST]) > cfg.hand_wrist_visibility

    def _solve(self, det: Detections, t: float, profile: Profile, cfg: TrackerConfig) -> Frame:
        frame = Frame(t=t, profile=profile.label)
        conf = frame.confidence

        # Face --------------------------------------------------------------
        if det.face_blendshapes is not None and det.face_matrix is not None:
            if self._calib_request:
                head0 = head_rotation(det.face_matrix)
                if cfg.perspective_correction:
                    head0 = q_mul(perspective_fix(det.face_matrix), head0)
                self.calib.face = FaceCalibration(head=head0, baseline=dict(det.face_blendshapes), manual=True)
                if det.pose_image is not None:
                    self.calib.root_center = 0.5 * (det.pose_image[P.L_HIP] + det.pose_image[P.R_HIP])
                self._calib_request = False
            sol = solve_face(
                det.face_blendshapes, det.face_matrix, cfg, self.calib.face, self._baseline, t, self._neutral
            )
            head = self._f_head("head", sol.head_world, t)
            expr = {}
            for k, v in sol.expressions.items():
                if k in _BLINKS or k.startswith("eyeBlink"):
                    bank = self._f_blink
                elif k in VISEMES:
                    bank = self._f_mouth
                else:
                    bank = self._f_expr
                expr[k] = float(np.clip(bank(k, v, t), 0.0, 1.0))
            yaw, pitch = self._f_gaze(np.array(sol.look_at), t)
            self._face_hold.update(t, {"head": head}, {**expr, "_yaw": yaw, "_pitch": pitch})
        face_bones, face_vals, conf["face"] = self._face_hold.current(t)
        head_world = face_bones.get("head", q_identity())
        frame.look_at = (face_vals.pop("_yaw", 0.0), face_vals.pop("_pitch", 0.0))
        frame.expressions = face_vals

        # Body --------------------------------------------------------------
        world: dict[str, np.ndarray] = {}
        if profile >= Profile.UPPER and det.pose_world is not None:
            raw = self.body.solve(
                det.pose_world,
                det.pose_visibility,
                full=profile == Profile.FULL,
                depth_weight=cfg.depth_weight,
                image_lm=det.pose_image,
            )
            world = {k: self._f_body(k, q, t) for k, q in raw.items()}
            if profile == Profile.FULL and det.pose_image is not None:
                center = 0.5 * (det.pose_image[P.L_HIP] + det.pose_image[P.R_HIP])
                ref = self.calib.root_center if self.calib.root_center is not None else np.array([0.5, 0.5, 0])
                off = np.array([center[0] - ref[0], -(center[1] - ref[1]), 0.0]) * cfg.root_scale
                frame.root = self._f_root(off, t)

        # Hands -------------------------------------------------------------
        fingers: dict[str, dict[str, np.ndarray]] = {}
        if profile >= Profile.UPPER:
            assigned = assign_hands(det.hands, det.pose_image, det.pose_visibility, cfg.hand_wrist_visibility)
            for side, h in assigned.items():
                hand_w, local = solve_hand(h.world, side, cfg.depth_weight)
                fingers[side] = {k: self._f_fingers(k, q, t) for k, q in local.items()}
                # The wrist rotation only makes sense on a tracked forearm.
                if f"{side}LowerArm" in world:
                    world[f"{side}Hand"] = self._f_fingers(f"{side}Hand", hand_w, t)

        # Update per-group holds with what was tracked this frame ------------
        tracked = local_from_world(world) if world else {}
        for bones in fingers.values():
            tracked.update(bones)
        for group, bones in GROUPS.items():
            got = {b: tracked[b] for b in bones if b in tracked}
            # A group counts as tracked when its first bone is (chest for the torso).
            key = "chest" if group == "torso" else bones[0]
            if group.endswith("Hand"):
                key = bones[1]  # first finger bone: the hand was detected
            if key in got:
                self._holds[group].update(t, got)

        # Assemble: idle pose, overwritten by held / fading tracked groups ---
        local = {k: q.copy() for k, q in IDLE_POSE.items()}
        for group, hold in self._holds.items():
            bones, _, w = hold.current(t, rest=IDLE_POSE)
            local.update(bones)
            if group == "torso":
                conf["pose"] = w
            elif group.endswith("Hand"):
                conf[f"hand_{group[:-4]}"] = w
        local = apply_limits(local)
        chest_w = compose_world(local, "chest")
        local["neck"], local["head"] = head_and_neck(head_world, chest_w, cfg.neck_share)
        local = apply_limits(local)
        frame.bones = local
        return frame


def compose_world(local: dict[str, np.ndarray], bone: str) -> np.ndarray:
    """World rotation of ``bone`` from a dict of local rotations (for tests/debug)."""
    from .solve.rig import PARENT

    chain = []
    b: str | None = bone
    while b is not None:
        chain.append(b)
        b = PARENT.get(b)
    q = q_identity()
    for name in reversed(chain):
        q = q_mul(q, local.get(name, q_identity()))
    return q
