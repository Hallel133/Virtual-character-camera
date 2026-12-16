"""Command line: ``vtrack run | replay | bench | cameras | models``."""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np

from . import __version__
from .config import TrackerConfig
from .frame import Frame


def _config(args, saved: dict | None = None) -> TrackerConfig:
    """Defaults < settings saved by the app < --config file < command-line flags."""
    cfg = TrackerConfig.from_dict(saved) if saved else TrackerConfig()
    if args.config:
        cfg = TrackerConfig.from_dict({**asdict(cfg), **json.loads(Path(args.config).read_text())})
    if args.profile:
        cfg.profile = args.profile
    if args.no_mirror:
        cfg.mirror = False
    if getattr(args, "delegate", None):
        cfg.delegate = args.delegate
    return cfg


def _peak_rss_mb() -> float | None:
    """Peak resident memory of this process in MB (None if unavailable)."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class _PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (n, ctypes.c_size_t)
                for n in (
                    "PeakWorkingSetSize",
                    "WorkingSetSize",
                    "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage",
                    "QuotaNonPagedPoolUsage",
                    "PagefileUsage",
                    "PeakPagefileUsage",
                )
            ]

        pmc = _PMC()
        pmc.cb = ctypes.sizeof(pmc)
        proc = ctypes.windll.kernel32.GetCurrentProcess()
        if ctypes.windll.psapi.GetProcessMemoryInfo(proc, ctypes.byref(pmc), pmc.cb):
            return pmc.PeakWorkingSetSize / (1024 * 1024)
        return None
    import resource

    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r / (1024 * 1024) if sys.platform == "darwin" else r / 1024


def _head_world(frame: Frame) -> np.ndarray:
    from .pipeline import compose_world

    return compose_world(frame.bones, "head")


class _Stats:
    def __init__(self) -> None:
        self.timings: dict[str, list[float]] = {}
        self.head_deltas: list[float] = []
        self.profiles: dict[str, int] = {}
        self._prev_head: np.ndarray | None = None
        self.frames = 0
        self.face_frames = 0

    def add(self, frame: Frame) -> None:
        self.frames += 1
        for k, v in frame.timings.items():
            self.timings.setdefault(k, []).append(v)
        self.profiles[frame.profile] = self.profiles.get(frame.profile, 0) + 1
        if frame.confidence.get("face", 0) >= 1.0:
            self.face_frames += 1
        head = _head_world(frame)
        if self._prev_head is not None:
            d = abs(float(np.dot(head, self._prev_head)))
            self.head_deltas.append(math.degrees(2 * math.acos(min(1.0, d))))
        self._prev_head = head

    def report(self, wall: float) -> dict:
        def pct(v, p):
            return round(float(np.percentile(v, p)), 2)

        return {
            "frames": self.frames,
            "fps": round(self.frames / wall, 1) if wall > 0 else None,
            "timings_ms": {k: {"p50": pct(v, 50), "p95": pct(v, 95)} for k, v in self.timings.items()},
            "head_jitter_deg_std": round(float(np.std(self.head_deltas)), 3) if self.head_deltas else None,
            "face_tracked_ratio": round(self.face_frames / max(self.frames, 1), 3),
            "profiles": self.profiles,
            "peak_rss_mb": round(rss, 1) if (rss := _peak_rss_mb()) is not None else None,
        }


def _open_camera(spec, args, remember: bool = False):
    """Resolve ``spec`` (index, name or None) and open it. Returns (source, device, cameras)."""
    from . import settings
    from .capture.camera import CameraSource, list_cameras, resolve_camera

    cams = list_cameras()
    if spec is None:
        last = settings.load().get("camera")
        dev = resolve_camera(last, cams) if last else None
        if dev is None or dev.virtual:
            dev = resolve_camera(None, cams)
    else:
        dev = resolve_camera(spec, cams)
    if dev is None:
        if not cams:
            raise RuntimeError("no camera found (check that one is connected and camera permission is granted)")
        names = ", ".join(c.name for c in cams)
        raise RuntimeError(f"no camera matches {spec!r} (available: {names})")
    src = CameraSource(dev.index, args.width, args.height, args.fps, backend=dev.backend, name=dev.name)
    if remember:
        settings.save(camera=dev.name)
    return src, dev, cams


def cmd_run(args) -> int:
    import cv2

    from . import settings
    from .session import Session

    saved = settings.load()
    cfg = _config(args, saved=saved.get("config"))
    try:
        session = Session(
            cfg,
            camera=args.camera,
            source=args.source,
            width=args.width,
            height=args.height,
            fps=args.fps,
            host=args.host,
            port=args.port,
            avatar=args.avatar,
            vmc=args.vmc,
        ).start()
    except (OSError, RuntimeError) as e:
        print(f"vtrack: {e}", file=sys.stderr)
        return 1

    if args.app:
        # Machine-readable hand-shake for the desktop app.
        print(json.dumps({"ready": True, "port": session.server.port, "version": __version__}), flush=True)
        # The app keeps our stdin open; when it closes (the app quit or
        # crashed), stop instead of lingering in the background.
        import threading

        def watch_parent():
            try:
                while sys.stdin.read(1024):
                    pass
            except (OSError, ValueError):
                pass
            session.stop()

        threading.Thread(target=watch_parent, name="vtrack-parent", daemon=True).start()
    else:
        devices = ", ".join(f"{m}={d}" for m, d in session.tracker.detector.delegates.items())
        name = session.cam.name if session.cam else "none"
        print(f"vtrack: source {name!r}; models: {devices}", file=sys.stderr)
        print(f"vtrack: viewer {session.server.url}   OBS overlay {session.server.url}overlay", file=sys.stderr)
        if not session.cam and not args.app:
            print("vtrack: no camera open; pick one in the viewer or with --camera", file=sys.stderr)

    from .draw import draw_debug

    def preview(frame, bgr):
        img = cv2.flip(bgr, 1) if session.tracker.cfg.mirror else bgr
        cv2.imshow("vtrack", draw_debug(img, session.tracker.last_detections, frame, session.fps))
        key = cv2.waitKey(1) & 0xFF
        if key in (27, ord("q")):
            return False
        if key == ord("c"):
            session.tracker.request_calibration()
        return True

    try:
        session.run(on_frame=preview if args.preview else None)
    except KeyboardInterrupt:
        pass
    finally:
        session.close()
        if args.preview:
            cv2.destroyAllWindows()
    return 0


def cmd_replay(args, bench: bool = False) -> int:
    import cv2

    from .capture.camera import VideoSource
    from .draw import draw_debug
    from .pipeline import Tracker

    try:
        if getattr(args, "input", None):
            src = VideoSource(args.input)
        else:
            src, _, _ = _open_camera(args.camera, args)
    except RuntimeError as e:
        print(f"vtrack: {e}", file=sys.stderr)
        return 1
    tracker = Tracker(_config(args))
    writer = None
    jsonl = open(args.jsonl, "w") if getattr(args, "jsonl", None) else None
    stats = _Stats()
    limit = getattr(args, "seconds", None)
    if getattr(args, "calibrate", False):
        tracker.request_calibration()
    start = time.monotonic()
    first_t = None
    try:
        for bgr, t in src.frames():
            first_t = t if first_t is None else first_t
            if limit and t - first_t > limit:
                break
            frame = tracker.process(bgr, t)
            stats.add(frame)
            if jsonl:
                jsonl.write(json.dumps(frame.to_dict(), separators=(",", ":")) + "\n")
            if getattr(args, "out", None):
                img = cv2.flip(bgr, 1) if tracker.cfg.mirror else bgr
                img = draw_debug(
                    img, tracker.last_detections, frame, stats.frames / max(time.monotonic() - start, 1e-3)
                )
                if writer is None:
                    h, w = img.shape[:2]
                    writer = cv2.VideoWriter(args.out, cv2.VideoWriter_fourcc(*"mp4v"), 30, (w, h))
                writer.write(img)
    finally:
        src.close()
        tracker.close()
        if writer:
            writer.release()
        if jsonl:
            jsonl.close()
    report = stats.report(time.monotonic() - start)
    report["delegates"] = dict(tracker.detector.delegates)
    print(json.dumps(report, indent=2))
    return 0


def cmd_cameras(args) -> int:
    from . import settings
    from .capture.camera import list_cameras, resolve_camera

    cams = list_cameras()
    if not cams:
        print("no cameras found")
        return 0
    last = settings.load().get("camera")
    default = (resolve_camera(last, cams) if last else None) or resolve_camera(None, cams)
    for c in cams:
        tags = [t for t, on in (("virtual", c.virtual), ("default", c is default)) if on]
        print(f"{c.index}: {c.name}" + (f"  ({', '.join(tags)})" if tags else ""))
    return 0


def cmd_models(args) -> int:
    from .detect.models import MODELS, model_path

    for name in MODELS:
        print(name, model_path(name))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="vtrack", description="Webcam face/body tracking for VRM avatars")
    sub = ap.add_subparsers(dest="command", required=True)

    def common(p, camera=True):
        p.add_argument("--profile", choices=["auto", "face", "upper", "full"])
        p.add_argument("--no-mirror", action="store_true", help="do not mirror the camera image")
        p.add_argument("--config", help="JSON config file (TrackerConfig fields)")
        p.add_argument("--delegate", choices=["auto", "gpu", "cpu"], help="inference device (default auto)")
        if camera:
            p.add_argument("--camera", help="camera index or name (default: last used, else the first real camera)")
            p.add_argument("--width", type=int, default=1280)
            p.add_argument("--height", type=int, default=720)
            p.add_argument("--fps", type=int, default=30)

    p = sub.add_parser("run", help="track from a camera and serve the viewer / VMC")
    common(p)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=39540, help="0 picks a free port")
    p.add_argument("--vmc", metavar="HOST:PORT", help="also send VMC protocol, e.g. 127.0.0.1:39539")
    p.add_argument("--avatar", help=".vrm file served to the viewer and OBS overlay")
    p.add_argument("--source", help="play a video file in a loop instead of a camera (demos, tests)")
    p.add_argument("--app", action="store_true", help="desktop-app mode: print a JSON ready line on stdout")
    p.add_argument("--preview", action="store_true", help="show the camera debug window (q quits, c calibrates)")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("replay", help="process a video file; write annotated video / JSON frames")
    common(p, camera=False)
    p.add_argument("input")
    p.add_argument("--out", help="annotated .mp4")
    p.add_argument("--jsonl", help="one JSON frame per line")
    p.add_argument("--calibrate", action="store_true", help="calibrate on the first frame")
    p.set_defaults(func=cmd_replay)

    p = sub.add_parser("bench", help="measure speed, jitter and memory on a clip or the camera")
    common(p)
    p.add_argument("input", nargs="?", help="video file (default: live camera)")
    p.add_argument("--seconds", type=float, default=30.0)
    p.set_defaults(func=lambda a: cmd_replay(a, bench=True))

    sub.add_parser("cameras", help="list cameras").set_defaults(func=cmd_cameras)
    sub.add_parser("models", help="download the MediaPipe models").set_defaults(func=cmd_models)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
