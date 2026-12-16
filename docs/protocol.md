# Local protocol

`vtrack run` serves everything on one port (default **39540**), bound to `127.0.0.1`.

| Path | Content |
|---|---|
| `GET /` | Viewer with controls |
| `GET /overlay` | Viewer without UI, transparent background (OBS Browser Source) |
| `GET /avatar.vrm` | The file passed with `--avatar` (404 if none) |
| `GET /ws` | WebSocket |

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

## VMC

With `--vmc HOST:PORT`, every frame is also sent as VMC protocol OSC bundles: `/VMC/Ext/Root/Pos`, `/VMC/Ext/Bone/Pos` (Unity `HumanBodyBones` names), `/VMC/Ext/Blend/Val` (VRM 0.x preset names `A I U E O Blink_L Blink_R Joy Angry Sorrow Fun Surprised`, plus capitalized ARKit names), and `/VMC/Ext/Blend/Apply`.
