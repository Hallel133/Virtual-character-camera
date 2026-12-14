# vtrack (core)

The tracking library and CLI. See the [project README](../README.md) for usage.

## Use as a library

```python
from vtrack import Tracker, TrackerConfig

with Tracker(TrackerConfig(profile="upper")) as tracker:
    frame = tracker.process(bgr_image, t_seconds)
    frame.bones["head"]  # [x, y, z, w], VRM 1.0 normalized, local to parent
    frame.expressions["aa"]  # 0..1
    frame.look_at  # (yaw, pitch) degrees
```

## Layout

| Path | Role |
|---|---|
| `capture/camera.py` | Camera (latest-frame grabber) and video-file sources |
| `detect/runner.py` | MediaPipe face / pose / hand landmarkers, run in parallel |
| `solve/face.py` | Head rotation, blendshapes → VRM expressions, gaze |
| `solve/body.py` | Pose → torso, arms, legs; joint limits; head/neck split |
| `solve/hands.py` | Hand → wrist, finger curl and spread, thumb |
| `solve/rig.py` | VRM bone hierarchy, rest directions, Unity bone names |
| `filter/` | One Euro filters, hold-then-fade |
| `profiles.py` | Face / Upper / Full and the auto selector |
| `pipeline.py` | `Tracker`: image in, `Frame` out |
| `output/ws.py`, `viewer/` | Local server: WebSocket, viewer, OBS overlay |
| `output/vmc.py` | VMC protocol sender |

## Development

```bash
uv sync
uv run pytest            # unit tests (synthetic landmarks) run anywhere
uv run ruff check . && uv run ruff format --check .
```

Integration tests on real images run when the models are cached and `VTRACK_SAMPLES` points to a folder with `portrait.jpg`.
