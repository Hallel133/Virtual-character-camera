"""MediaPipe model files: cached per user, downloaded on first use."""

from __future__ import annotations

import os
import sys
import urllib.request
from pathlib import Path

_BASE = "https://storage.googleapis.com/mediapipe-models"
MODELS = {
    "face": f"{_BASE}/face_landmarker/face_landmarker/float16/latest/face_landmarker.task",
    "pose_lite": f"{_BASE}/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
    "pose_full": f"{_BASE}/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task",
    "hand": f"{_BASE}/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task",
}


def bundled_model_dir() -> Path | None:
    """Models shipped inside a frozen build (PyInstaller), if any."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        d = base / "models"
        if d.is_dir():
            return d
    return None


def model_dir() -> Path:
    env = os.environ.get("VTRACK_MODEL_DIR")
    if env:
        return Path(env)
    bundled = bundled_model_dir()
    if bundled is not None:
        return bundled
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return base / "vtrack" / "models"


def model_path(name: str, download: bool = True) -> Path:
    url = MODELS[name]
    path = model_dir() / url.rsplit("/", 1)[1]
    if path.exists() and path.stat().st_size > 0:
        return path
    if not download:
        raise FileNotFoundError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    print(f"vtrack: downloading {path.name} ...", file=sys.stderr)
    with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 16):
            f.write(chunk)
    tmp.replace(path)
    return path
