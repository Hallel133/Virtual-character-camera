"""Build the frozen tracker: core/dist/vtrack-server/.

    uv run --with pyinstaller python packaging/build.py

Downloads the MediaPipe models into packaging/build/models (so the app works
offline from the first start) and runs PyInstaller with vtrack-server.spec.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parent
sys.path.insert(0, str(CORE / "src"))

from vtrack.detect.models import MODELS  # noqa: E402


def fetch_models(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for url in MODELS.values():
        path = dest / url.rsplit("/", 1)[1]
        if path.exists() and path.stat().st_size > 0:
            continue
        print(f"downloading {path.name}", flush=True)
        tmp = path.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        tmp.replace(path)


def main() -> int:
    if not (CORE / "src" / "vtrack" / "viewer" / "overlay.html").exists():
        print("note: no built overlay; run `npm run build:overlay` in app/ first for the bundled OBS page")
    fetch_models(HERE / "build" / "models")
    cmd = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--distpath", str(CORE / "dist"), "--workpath", str(HERE / "build" / "pyinstaller"),
        str(HERE / "vtrack-server.spec"),
    ]  # fmt: skip
    print(" ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, cwd=CORE)
    out = CORE / "dist" / "vtrack-server"
    size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) / 1e6
    print(f"built {out} ({size:.0f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
