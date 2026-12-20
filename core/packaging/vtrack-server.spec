# PyInstaller spec for the tracker bundled in the desktop app.
# Build with: uv run --with pyinstaller python packaging/build.py
# onedir on purpose: onefile would unpack ~300 MB to a temp folder at every start.
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files

HERE = Path(SPECPATH)  # noqa: F821 - provided by PyInstaller
MODELS = HERE / "build" / "models"

datas, binaries, hiddenimports = [], [], []
for pkg in ("mediapipe",):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h
datas += collect_data_files("vtrack", includes=["viewer/*.html", "viewer/assets/*", "py.typed"])
datas += [(str(p), "models") for p in MODELS.glob("*.task")]
hiddenimports += ["vtrack.session", "vtrack.output.vmc", "cv2_enumerate_cameras"]

a = Analysis(  # noqa: F821
    [str(HERE / "vtrack_server.py")],
    pathex=[str(HERE.parent / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "IPython", "pytest", "jax", "torch", "tensorflow"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="vtrack-server",
    console=True,
    strip=False,
    upx=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(  # noqa: F821
    exe, a.binaries, a.datas, strip=False, upx=False, name="vtrack-server"
)
