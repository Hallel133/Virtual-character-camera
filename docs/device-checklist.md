# On-device checklist (phase 1 sign-off)

These checks need a real camera and could not be done in CI.

## Setup

```bash
cd core && uv sync
uv run vtrack cameras
uv run vtrack run --preview --avatar ~/path/to/avatar.vrm
```

Open <http://127.0.0.1:39540/>. macOS will ask for camera permission for your terminal app the first time.

## Round 3: the desktop app

Setup is in [app/README.md](../app/README.md): `uv sync` in `core`, `npm install` in `app`, then `npm run tauri dev`.

| Do this | Expect |
|---|---|
| Start the app | Avatar icon in the menu bar, no Dock icon; the window opens once below the icon |
| Click elsewhere | The window hides; clicking the icon shows it again |
| Right-click the icon | Menu: Open, Settings…, Quit |
| First run | Three steps: camera, avatar, calibrate. To see them again, quit and start with `VTRACK_SETTINGS=/tmp/fresh.json npm run tauri dev` |
| Camera list | Your real camera is chosen, OBS Virtual Camera is marked "(virtual)" |
| Deny camera access in System Settings, restart | Red "Can't open the camera" message with "Open system settings" |
| Load avatar | The file picker shows .vrm files; the avatar appears and moves |
| Settings → Avatar | Name, author and license terms from the file |
| Settings → Tracking | Meters move with your face; sliders change smoothing |
| Copy OBS link, then add a Browser source in OBS | Transparent avatar in OBS (run `npm run build:overlay` once first) |
| Tracking switch off | The camera light turns off |
| Quit | The app and its tracker both exit (Activity Monitor shows no `vtrack`) |

Please send screenshots of the popover in light and dark mode on your Mac, plus anything that looks wrong.

## Round 2 checks (tracking improvements)

| Do this | Expect |
|---|---|
| `uv run vtrack cameras` | Real names; OBS Virtual Camera marked `(virtual)`; your webcam marked `(default)` |
| `uv run vtrack run` with no `--camera` | Opens your real webcam, not OBS |
| Pick another camera in the viewer's camera menu | Switches without restarting; remembered next time |
| Lower one arm below the frame | That arm relaxes down by your side after half a second; the other keeps tracking |
| `--profile face` | Arms hang relaxed, never a T-pose |
| Sit still and look at the screen for ~5 s without pressing Calibrate | Head settles to looking straight ahead |
| Talk normally | `aa` reaches most of its range; with the mouth closed, `ou` stays near 0 |
| Viewer motion | Smooth; add `?smooth=0` to the URL to compare |

Speed with both hands in view:

```bash
uv run vtrack bench --delegate auto
uv run vtrack bench --delegate cpu
```

Send both outputs. The `delegates` line shows whether the GPU was used.

Please also record two **raw camera** clips of about 30 s each with QuickTime (File → New Movie Recording): one talking (say "a e i o u" and some sentences), one with hand gestures. Raw clips, not a screen recording, are what the mouth ranges can be tuned on.

## Direction checks (mirror on, the default)

| Do this | Expect on the avatar |
|---|---|
| Turn your head to your right | Head turns to the same screen side, like a mirror |
| Tilt your head towards your right shoulder | Same screen side |
| Close only your **right** eye | The eye on the same screen side closes. If the other one closes, set `"swap_eye_sides": true` in a config file and report it. |
| Look to your right without moving your head | Eyes look to the same screen side |
| Raise your right hand | The hand on the same screen side rises |
| Bend your elbow towards the camera | Forearm comes towards the viewer, not backwards |
| Make a fist, then spread your fingers | Fingers curl and open; the thumb follows |
| Say "a, i, u, e, o" | Mouth shapes follow |
| Load a VRM **0.x** avatar (for example an older VRoid export) | Same directions as a VRM 1.0 avatar |

## Numbers

Record three or four 30-second reference clips: face only, upper body with hand gestures, and full body if you have space. QuickTime or OBS works. Then run:

```bash
uv run vtrack bench face_only.mov
uv run vtrack bench upper_body.mov
uv run vtrack bench            # live camera, 30 s, sitting still
```

| Metric | Target |
|---|---|
| `fps`, upper profile | ≥ 30 |
| `timings_ms.total.p50` | ≤ 50 |
| `peak_rss_mb` | ≤ 400 |
| `head_jitter_deg_std` (still) | < 0.3 |

Soak test: leave `vtrack run` going for 30 minutes and check that memory stays flat.

## Receivers

- **OBS:** Browser Source with `http://127.0.0.1:39540/overlay` at 1280×720. The background should be transparent.
- **VMC:** `--vmc 127.0.0.1:39539` with any VMC receiver (for example VMC4B in Blender on macOS). Check that head yaw and arm directions match the viewer.
