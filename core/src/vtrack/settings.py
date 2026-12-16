"""Small per-user settings file (last camera, ...), separate from TrackerConfig."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def settings_path() -> Path:
    env = os.environ.get("VTRACK_SETTINGS")
    if env:
        return Path(env)
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "vtrack" / "settings.json"


def load() -> dict:
    try:
        return json.loads(settings_path().read_text())
    except (OSError, ValueError):
        return {}


def save(**values) -> None:
    data = {**load(), **values}
    path = settings_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2))
        tmp.replace(path)
    except OSError:
        pass  # settings are a convenience; never fail tracking over them
