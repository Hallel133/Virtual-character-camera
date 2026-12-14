# On-device checklist (phase 1 sign-off)

These checks need a real camera and could not be done in CI.

## Setup

```bash
cd core && uv sync
uv run vtrack cameras
uv run vtrack run --preview --avatar ~/path/to/avatar.vrm
```

Open <http://127.0.0.1:39540/>. macOS will ask for camera permission for your terminal app the first time.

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
