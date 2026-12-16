"""A running tracker: camera, tracking, local server and the app's state.

``vtrack run`` and the desktop app both drive a Session. Commands arrive on
the WebSocket thread and are queued; the capture loop applies them between
frames, so camera and tracker state are only touched from one thread.
"""

from __future__ import annotations

import queue
import sys
import threading
import time
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from . import __version__, settings
from .capture.camera import CameraDevice, CameraSource, FileSource, list_cameras, resolve_camera
from .config import TrackerConfig
from .frame import Frame
from .output.ws import FrameServer
from .pipeline import Tracker

PNG_SLOTS = ("idle_open", "idle_closed", "talk_open", "talk_closed")

# Error codes shown by the app (see docs/protocol.md)
CAMERA_MISSING = "camera_missing"  # no camera at all, or none matches
CAMERA_UNAVAILABLE = "camera_unavailable"  # exists but cannot be opened: permission or in use
AVATAR_INVALID = "avatar_invalid"
VMC_ERROR = "vmc_error"


def is_vrm(path: Path) -> bool:
    """A VRM is a binary glTF: the file starts with b"glTF"."""
    try:
        with open(path, "rb") as f:
            return path.suffix.lower() == ".vrm" and f.read(4) == b"glTF"
    except OSError:
        return False


def is_png(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            return f.read(8) == b"\x89PNG\r\n\x1a\n"
    except OSError:
        return False


class Session:
    def __init__(
        self,
        cfg: TrackerConfig,
        *,
        camera: int | str | None = None,
        source: str | None = None,
        width: int = 1280,
        height: int = 720,
        fps: int = 30,
        host: str = "127.0.0.1",
        port: int = 39540,
        avatar: str | None = None,
        vmc: str | None = None,
        persist: bool = True,
        tracker: Tracker | None = None,
    ):
        self.persist = persist
        self.saved = settings.load() if persist else {}
        self.tracker = tracker or Tracker(cfg)
        self.capture = {"width": width, "height": height, "fps": fps}
        self.capture.update(self.saved.get("capture", {}))
        self.camera_spec = camera
        self.source_path = source
        self.cam: CameraSource | FileSource | None = None
        self.dev: CameraDevice | None = None
        self.cams: list[CameraDevice] = []
        self.tracking = True
        self.error: dict | None = None
        self.avatar: dict[str, Any] = {"kind": None}
        self.png_paths: dict[str, str] = {}
        self.avatar_version = 0
        self.vmc_cfg = {"enabled": False, "host": "127.0.0.1", "port": 39539, **self.saved.get("vmc", {})}
        if vmc:
            host_, _, port_ = vmc.partition(":")
            self.vmc_cfg.update(enabled=True, host=host_ or "127.0.0.1", port=int(port_ or 39539))
        self.vmc = None
        self.ui = dict(self.saved.get("ui", {}))
        self.last_frame: Frame | None = None
        self.last_image: np.ndarray | None = None
        self.fps = 0.0
        self._commands: queue.Queue[dict] = queue.Queue()
        self._stop = threading.Event()
        self.server = FrameServer(host, port, on_command=self._commands.put, hello=self._hello)
        self.server.set_dynamic("/debug.jpg", self._debug_jpeg)
        # Restore the avatar: explicit --avatar wins over the saved one.
        if avatar:
            self._set_vrm(avatar)
        elif self.saved.get("avatar"):
            a = self.saved["avatar"]
            if a.get("kind") == "vrm" and a.get("path"):
                self._set_vrm(a["path"], quiet=True)
            elif a.get("kind") == "png":
                self._set_png(a.get("slots", {}), a.get("threshold", 0.3), quiet=True)
        self._apply_vmc()

    # -- lifecycle ------------------------------------------------------------
    def start(self) -> Session:
        self.server.start()
        self.tracker.detector.warmup()
        self._open_source(self.camera_spec, remember=self.camera_spec is not None)
        return self

    def stop(self) -> None:
        self._stop.set()

    def close(self) -> None:
        if self.cam:
            self.cam.close()
            self.cam = None
        self.server.stop()
        self.tracker.close()

    def run(self, on_frame=None) -> None:
        """Capture loop. ``on_frame(frame, bgr)`` may return False to stop."""
        seq, last = -1, time.monotonic()
        while not self._stop.is_set():
            changed = self._drain_commands()
            if changed:
                seq = -1
            if not self.tracking or self.cam is None:
                time.sleep(0.05)
                continue
            r = self.cam.read(seq, timeout=0.5)
            if r is None:
                continue
            bgr, t, seq = r
            frame = self.tracker.process(bgr, t)
            self.last_frame, self.last_image = frame, bgr
            now = time.monotonic()
            self.fps = 0.9 * self.fps + 0.1 / max(now - last, 1e-3)
            last = now
            self.server.publish(frame)
            if self.vmc:
                try:
                    self.vmc.send(frame)
                except OSError as e:
                    self._set_error(VMC_ERROR, f"VMC: {e}")
            if on_frame and on_frame(frame, bgr) is False:
                break

    # -- state -------------------------------------------------------------------
    def state(self) -> dict:
        cfg = self.tracker.cfg
        return {
            "type": "state",
            "version": __version__,
            "tracking": self.tracking,
            "source": {
                "kind": "file" if self.source_path else "camera",
                "name": self.cam.name if self.cam else (self.dev.name if self.dev else None),
            },
            "cameras": [c.to_dict() for c in self.cams],
            "camera": self.dev.index if self.dev else None,
            "capture": dict(self.capture),
            "profile": cfg.profile,
            "config": asdict(cfg),
            "delegates": dict(self.tracker.detector.delegates),
            "avatar": dict(self.avatar),
            "vmc": dict(self.vmc_cfg),
            "ui": dict(self.ui),
            "error": self.error,
            "overlayUrl": f"{self.server.url}overlay",
        }

    def _cameras_msg(self) -> dict:
        # Kept for the bundled viewer page.
        return {
            "type": "cameras",
            "list": [c.to_dict() for c in self.cams],
            "current": self.dev.index if self.dev else None,
            "error": self.error["message"] if self.error else None,
        }

    def _hello(self) -> list[dict]:
        return [self.state(), self._cameras_msg()]

    def _publish_state(self) -> None:
        self.server.broadcast(self.state())
        self.server.broadcast(self._cameras_msg())

    def _set_error(self, code: str | None, message: str = "") -> None:
        self.error = {"code": code, "message": message} if code else None
        if code:
            print(f"vtrack: {message}", file=sys.stderr)

    def _save(self, **values) -> None:
        if self.persist:
            settings.save(**values)

    # -- commands ----------------------------------------------------------------
    def command(self, cmd: dict) -> None:
        """Queue a command (thread-safe); applied by the capture loop."""
        self._commands.put(cmd)

    def _drain_commands(self) -> bool:
        changed = False
        while True:
            try:
                cmd = self._commands.get_nowait()
            except queue.Empty:
                break
            try:
                changed |= bool(self._apply(cmd))
            except Exception as e:  # noqa: BLE001 - a bad command must not stop tracking
                print(f"vtrack: command {cmd.get('cmd')!r} failed: {e}", file=sys.stderr)
            self._publish_state()
        return changed

    def apply_now(self, cmd: dict) -> None:
        """Apply a command immediately (tests; single-threaded use)."""
        self._commands.put(cmd)
        self._drain_commands()

    def _apply(self, cmd: dict) -> bool:
        c = cmd.get("cmd")
        v = cmd.get("value")
        t = self.tracker
        if c == "calibrate":
            t.request_calibration()
        elif c == "profile" and isinstance(v, str):
            t.set_config(replace(t.cfg, profile=v))
            self._save(config={**self.saved.get("config", {}), "profile": v})
        elif c == "config" and isinstance(v, dict):
            old = (t.cfg.delegate, dict(t.cfg.threads))
            t.set_config(TrackerConfig.from_dict({**asdict(t.cfg), **v}))
            if (t.cfg.delegate, dict(t.cfg.threads)) != old:
                self._restart_detector()
            self.saved["config"] = {**self.saved.get("config", {}), **v}
            self._save(config=self.saved["config"])
        elif c == "tracking":
            on = bool(v)
            if on and not self.tracking:
                self.tracking = True
                self._open_source(self.camera_spec)
                return True
            if not on and self.tracking:
                self.tracking = False
                if self.cam:
                    self.cam.close()  # releases the device: the camera light goes off
                    self.cam = None
        elif c == "camera" and v is not None:
            self.camera_spec = v
            self.source_path = None
            if self.tracking:
                self._open_source(v, remember=True)
            return True
        elif c == "cameras":
            self.cams = list_cameras()
        elif c == "reopen":
            if self.tracking:
                self._open_source(self.camera_spec)
            return True
        elif c == "dismiss":
            self._set_error(None)
        elif c == "capture" and isinstance(v, dict):
            for k in ("width", "height", "fps"):
                if k in v:
                    self.capture[k] = int(v[k])
            self._save(capture=self.capture)
            if self.tracking:
                self._open_source(self.camera_spec)
            return True
        elif c == "avatar":
            if cmd.get("path"):
                self._set_vrm(cmd["path"])
            elif isinstance(cmd.get("png"), dict):
                # Slots merge into the current PNG set, so the app can send one at a time.
                p = cmd["png"]
                current = self.png_paths if self.avatar.get("kind") == "png" else {}
                slots = {**current, **{k: v for k, v in (p.get("slots") or {}).items() if v}}
                threshold = float(p.get("threshold", self.avatar.get("threshold", 0.3)))
                self._set_png(slots, threshold)
            elif cmd.get("clear"):
                self._clear_avatar()
        elif c == "vmc" and isinstance(v, dict):
            self.vmc_cfg.update({k: v[k] for k in ("enabled", "host", "port") if k in v})
            self._save(vmc=self.vmc_cfg)
            self._apply_vmc()
        elif c == "ui" and isinstance(v, dict):
            self.ui.update(v)
            self._save(ui=self.ui)
        return False

    # -- camera ------------------------------------------------------------------
    def _open_source(self, spec, remember: bool = False) -> None:
        if self.cam:
            self.cam.close()
            self.cam = None
        if self.source_path:
            try:
                self.cam = FileSource(self.source_path)
                self._set_error(None)
            except RuntimeError as e:
                self._set_error(CAMERA_MISSING, str(e))
            return
        self.cams = list_cameras()
        if spec is None:
            last = self.saved.get("camera")
            dev = resolve_camera(last, self.cams) if last else None
            if dev is None or dev.virtual:
                dev = resolve_camera(None, self.cams)
        else:
            dev = resolve_camera(spec, self.cams)
        if dev is None:
            if not self.cams:
                self._set_error(CAMERA_MISSING, "No camera found. Connect a camera and try again.")
            else:
                names = ", ".join(c.name for c in self.cams)
                self._set_error(CAMERA_MISSING, f"No camera matches {spec!r}. Available: {names}.")
            return
        self.dev = dev
        try:
            self.cam = CameraSource(
                dev.index, self.capture["width"], self.capture["height"], self.capture["fps"],
                backend=dev.backend, name=dev.name,
            )  # fmt: skip
        except RuntimeError:
            self._set_error(
                CAMERA_UNAVAILABLE,
                f"Can't open {dev.name}. Allow camera access in system settings, "
                "or close other apps that are using it.",
            )
            return
        self._set_error(None)
        if remember:
            self.saved["camera"] = dev.name
            self._save(camera=dev.name)

    # -- avatar ------------------------------------------------------------------
    def _set_vrm(self, path: str, quiet: bool = False) -> None:
        p = Path(path).expanduser()
        if not is_vrm(p):
            if not quiet:
                self._set_error(AVATAR_INVALID, f"{p.name} is not a VRM file. Choose a .vrm avatar.")
            return
        self._clear_avatar(save=False)
        self.server.set_file("/avatar.vrm", p)
        self.avatar_version += 1
        self.avatar = {"kind": "vrm", "name": p.stem, "url": f"/avatar.vrm?v={self.avatar_version}"}
        if self.error and self.error["code"] == AVATAR_INVALID:
            self._set_error(None)
        self._save(avatar={"kind": "vrm", "path": str(p)})

    def _set_png(self, slots: dict, threshold: float, quiet: bool = False) -> None:
        files = {}
        for slot in PNG_SLOTS:
            if slots.get(slot):
                p = Path(slots[slot]).expanduser()
                if not is_png(p):
                    if not quiet:
                        self._set_error(AVATAR_INVALID, f"{p.name} is not a PNG image.")
                    return
                files[slot] = p
        self._clear_avatar(save=False)
        self.png_paths = {k: str(v) for k, v in files.items()}
        self.avatar_version += 1
        urls = {}
        for slot, p in files.items():
            self.server.set_file(f"/avatar/png/{slot}", p)
            urls[slot] = f"/avatar/png/{slot}?v={self.avatar_version}"
        self.avatar = {"kind": "png", "name": "PNG avatar", "slots": urls, "threshold": threshold}
        if self.error and self.error["code"] == AVATAR_INVALID:
            self._set_error(None)
        self._save(avatar={"kind": "png", "slots": {k: str(v) for k, v in files.items()}, "threshold": threshold})

    def _clear_avatar(self, save: bool = True) -> None:
        self.server.set_file("/avatar.vrm", None)
        for slot in PNG_SLOTS:
            self.server.set_file(f"/avatar/png/{slot}", None)
        self.avatar = {"kind": None}
        if save:
            self._save(avatar=None)

    def _restart_detector(self) -> None:
        from .detect.runner import Detector

        self.tracker.detector.close()
        self.tracker.detector = Detector(self.tracker.cfg.delegate, self.tracker.cfg.threads)
        self.tracker.detector.warmup()

    # -- outputs -----------------------------------------------------------------
    def _apply_vmc(self) -> None:
        self.vmc = None
        if self.vmc_cfg.get("enabled"):
            from .output.vmc import VMCSender

            try:
                self.vmc = VMCSender(str(self.vmc_cfg["host"]), int(self.vmc_cfg["port"]))
            except (OSError, ValueError) as e:
                self._set_error(VMC_ERROR, f"VMC: {e}")

    def _debug_jpeg(self) -> tuple[bytes, str] | None:
        """Camera image with landmarks, for the app's diagnostic view."""
        img, det, frame = self.last_image, self.tracker.last_detections, self.last_frame
        if img is None or frame is None:
            return None
        from .draw import draw_debug

        if self.tracker.cfg.mirror:
            img = cv2.flip(img, 1)
        out = draw_debug(img, det, frame, self.fps, hud=False)
        h, w = out.shape[:2]
        if w > 640:
            out = cv2.resize(out, (640, round(h * 640 / w)), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 80])
        return (buf.tobytes(), "image/jpeg") if ok else None
