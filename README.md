# Virtual character camera

Free, open-source webcam motion capture for VRM avatars. Face, upper body, hands and (optionally) full body from a normal webcam, on macOS, Windows and Linux.

> The Python package and command-line tool are named `vtrack`.
>
> Status: the tracking library (`core/`) works; the desktop app (`app/`, menu bar / tray) runs in development. Installers come next.

## What works today

| Area | State |
|---|---|
| Face: head rotation, 52 ARKit blendshapes, VRM expressions, eye gaze | working |
| Upper body: spine, chest, shoulders, arms, wrists | working |
| Hands: finger curl + spread, thumb | working |
| Full body: hips, legs, feet, root movement | working |
| Profiles: Auto / Face / Upper / Full, with hysteresis | working |
| Smoothing (One Euro), hold-then-fade on tracking loss, calibration | working |
| Output: WebSocket + browser viewer, OBS overlay, VMC protocol | working |
| Camera picker by name (virtual cameras skipped by default), live switching | working |
| Smooth 60 Hz display (interpolation between tracking frames) | working |
| Desktop app: menu-bar/tray popover, settings, first run, PNG-tuber mode | working in development, see [app/README.md](app/README.md) |
| macOS installer (.dmg, tracker bundled, built by GitHub Actions) | working |
| Windows / Linux installers, notarized macOS build, native virtual camera | planned |

## Install (macOS, Apple Silicon)

1. Download `Virtual character camera_*.dmg` from [Releases](https://github.com/Hallel133/virtual-character-camera/releases). The latest test build is under **Actions → release-mac → Artifacts**.
2. Open the `.dmg` and drag the app to Applications.
3. The app is free and not signed with a paid Apple certificate, so the first launch needs one extra step. Right-click the app and choose **Open**, then **Open** again. If macOS still refuses, go to **System Settings → Privacy & Security** and click **Open Anyway**.
4. The avatar icon appears in the menu bar. Allow camera access when asked.

The app includes the tracker and its models: no Python, no download on first start. It takes about 350 MB on disk, mostly MediaPipe and OpenCV.

## Quick start (from source)

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12.

```bash
cd core
uv sync
uv run vtrack run --preview --avatar /path/to/avatar.vrm
```

Then open <http://127.0.0.1:39540/>. You can also drop a `.vrm` file on the page.

- **OBS:** add a *Browser Source* with URL `http://127.0.0.1:39540/overlay` (the background is transparent). Use OBS's *Start Virtual Camera* to use the avatar in Discord, Zoom or Meet.
- **VMC receivers** (VSeeFace, Warudo, VNyan, VMC4B …): add `--vmc 127.0.0.1:39539`.
- **Calibrate:** look straight at the camera with a neutral face, then click *Calibrate* in the viewer or press `c` in the preview window.

The first run downloads the MediaPipe models (about 26 MB) into your user cache folder.

## Commands

| Command | Purpose |
|---|---|
| `vtrack run` | Track from a camera and serve the viewer, overlay and VMC |
| `vtrack replay clip.mp4 --out annotated.mp4 --jsonl frames.jsonl` | Process a recorded clip |
| `vtrack bench [clip.mp4]` | FPS, per-stage latency, head jitter, peak memory |
| `vtrack cameras` | List cameras |
| `vtrack models` | Download the models ahead of time |

Common options: `--camera` (index or name, e.g. `--camera facetime`; default: last used, else the first real camera), `--profile auto|face|upper|full`, `--delegate auto|gpu|cpu`, `--no-mirror`, `--config settings.json`.

## How it works

```
camera → MediaPipe Tasks (face / pose / hands, parallel) → solvers → filters → Frame
                                                                          ├─ WebSocket → viewer / OBS overlay / app
                                                                          └─ VMC (OSC/UDP)
```

MediaPipe (Apache-2.0) provides the landmarks. vtrack's own work is turning them into avatar motion: bone rotations in the VRM normalized rig, expression mapping, filtering, calibration and profile switching. See [docs/conventions.md](docs/conventions.md) and [docs/protocol.md](docs/protocol.md).

## Avatars

VRM is an open, glTF-based format from the VRM Consortium; VRM 0.x and 1.0 files both load. VRM files carry their own license terms (`meta`): respect them.

## License

MIT. See [LICENSE](LICENSE).
