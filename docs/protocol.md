# Local protocol

`vtrack run` serves everything on one port (default **39540**), bound to `127.0.0.1`.

| Path | Content |
|---|---|
| `GET /` | Viewer with controls |
| `GET /overlay` | Viewer without UI, transparent background (OBS Browser Source) |
| `GET /avatar.vrm` | The current VRM avatar (404 if none) |
| `GET /avatar/png/<slot>` | PNG-tuber layers: `idle_open`, `idle_closed`, `talk_open`, `talk_closed` |
| `GET /debug.jpg` | Camera image with tracking points (for the app's diagnostic view) |
| `GET /ws` | WebSocket |

Only our own pages may use the WebSocket or read files cross-origin: the server's own pages, the desktop app (`tauri://localhost`, `http(s)://tauri.localhost`) and the UI dev server (`http://localhost:5173`). Other origins get HTTP 403. Avatar files are served only if they really are VRM (glTF) or PNG files.

## State (server → client)

Sent on connect and after every change:

```json
{ "type": "state", "version": "0.1.0", "tracking": true,
  "source": { "kind": "camera", "name": "FaceTime HD Camera" },
  "cameras": [{ "index": 0, "name": "FaceTime HD Camera", "virtual": false }], "camera": 0,
  "capture": { "width": 1280, "height": 720, "fps": 30 },
  "profile": "auto", "config": { "...": "all TrackerConfig fields" },
  "delegates": { "face": "gpu", "pose_lite": "gpu", "hand": "cpu" },
  "avatar": { "kind": "vrm", "name": "Luffy", "url": "/avatar.vrm?v=3" },
  "vmc": { "enabled": false, "host": "127.0.0.1", "port": 39539 },
  "ui": { "firstRunDone": true },
  "error": null,
  "overlayUrl": "http://127.0.0.1:39540/overlay" }
```

`error` is `null` or `{ "code", "message" }`, where `code` is one of:

| Code | Meaning |
|---|---|
| `camera_missing` | No camera, or none matches the choice |
| `camera_unavailable` | The camera exists but can't be opened: permission denied, or another app is using it |
| `avatar_invalid` | The chosen file is not a VRM or PNG |
| `vmc_error` | VMC output failed |

## Frames (server → client)

One JSON text message per processed camera frame:

```json
{
  "type": "frame",
  "t": 12.345,
  "profile": "upper",
  "bones": { "head": [0.01, 0.12, 0.0, 0.99], "leftUpperArm": [0, 0, -0.5, 0.86] },
  "root": [0, 0, 0],
  "expressions": { "aa": 0.42, "blinkLeft": 0.0, "jawOpen": 0.4 },
  "lookAt": [3.2, -1.0],
  "confidence": { "face": 1.0, "pose": 1.0, "hand_left": 0.0, "hand_right": 1.0 },
  "timings": { "face": 9.1, "pose": 13.0, "hands": 16.4, "total": 21.7 }
}
```

- `bones`: local rotations `[x, y, z, w]` of VRM 1.0 normalized bones. A bone left out means rest.
- `root`: hips offset in metres, used only in the `full` profile.
- `confidence`: 1 = tracked or held; between 0 and 1 while fading; 0 = lost.

## Camera list (server → client)

Sent when a client connects, and again after every camera change or refresh:

```json
{ "type": "cameras", "list": [{ "index": 0, "name": "OBS Virtual Camera", "virtual": true },
                               { "index": 1, "name": "FaceTime HD Camera", "virtual": false }],
  "current": 1, "error": null }
```

## Commands (client → server)

| Message | Effect |
|---|---|
| `{"cmd": "calibrate"}` | Next frame with a face becomes the neutral pose |
| `{"cmd": "profile", "value": "auto" \| "face" \| "upper" \| "full"}` | Change profile |
| `{"cmd": "config", "value": { ...TrackerConfig fields }}` | Update settings |
| `{"cmd": "camera", "value": 1 \| "FaceTime"}` | Switch camera (index or name), remembered for next start |
| `{"cmd": "cameras"}` | Re-scan cameras and resend the list |
| `{"cmd": "tracking", "value": false}` | Pause: releases the camera; `true` resumes |
| `{"cmd": "reopen"}` | Try the camera again (after an error) |
| `{"cmd": "capture", "value": {"width": 1280, "height": 720, "fps": 30}}` | Camera resolution and frame rate |
| `{"cmd": "avatar", "path": "/abs/avatar.vrm"}` | Load a VRM |
| `{"cmd": "avatar", "png": {"slots": {"idle_open": "/abs/a.png"}, "threshold": 0.3}}` | PNG-tuber; slots merge with the current set |
| `{"cmd": "avatar", "clear": true}` | Remove the avatar |
| `{"cmd": "vmc", "value": {"enabled": true, "host": "127.0.0.1", "port": 39539}}` | VMC output |
| `{"cmd": "ui", "value": {...}}` | Store UI settings (e.g. `firstRunDone`) |
| `{"cmd": "dismiss"}` | Clear the current error |

Settings changed through commands (camera, avatar, config, capture, VMC, UI) are saved and restored at the next start.

## Desktop-app hand-shake

`vtrack run --app --port 0` picks a free port and prints one JSON line on stdout when ready: `{"ready": true, "port": 51234, "version": "0.1.0"}`. It exits when its stdin closes, so it never outlives the app.

## VMC

With `--vmc HOST:PORT`, every frame is also sent as VMC protocol OSC bundles: `/VMC/Ext/Root/Pos`, `/VMC/Ext/Bone/Pos` (Unity `HumanBodyBones` names), `/VMC/Ext/Blend/Val` (VRM 0.x preset names `A I U E O Blink_L Blink_R Joy Angry Sorrow Fun Surprised`, plus capitalized ARKit names), and `/VMC/Ext/Blend/Apply`.
