# Conventions

## Coordinate frames

| Frame | Axes | Used for |
|---|---|---|
| **Avatar** (vtrack, three-vrm, VRM 1.0 normalized) | right-handed, +Y up, avatar faces **+Z** (towards the viewer), avatar's own left = **+X** | every rotation vtrack outputs |
| MediaPipe world landmarks | x right in the image, y down, z away from the camera | input; converted with `(x, -y, -z)` |
| MediaPipe face transform | canonical face → camera, +Y up, +Z towards the camera | used as the head's world rotation directly |
| Unity (VMC) | left-handed, +Y up, +Z forward | output; X mirrored: pos `(-x, y, z)`, quat `(x, -y, -z, w)` |

Quaternions are `[x, y, z, w]` everywhere.

## Bones

All rotations are **local** rotations of VRM 1.0 *normalized* human bones. In the normalized rig every rest rotation is identity and the rest pose is a T-pose, with palms down and thumbs 45° forward. three-vrm maps these onto each model's real skeleton, which is why VRM 0.x and 1.0 models behave the same. The viewer handles the one difference: VRM 0.x rigs face −Z, so their rotations are conjugated by 180° about Y, `(-x, y, -z, w)`.

| Bone group | Rest direction | Twist reference |
|---|---|---|
| Arms | left +X, right −X | elbow bend plane (forearm bends towards +Z) |
| Legs | −Y | knee bend plane (shin bends towards −Z) |
| Hands | along the arm | back of the hand = +Y |
| Fingers | along the arm | curl rotates towards the palm (−Y) |
| Thumbs | 45° between arm axis and +Z | direction-based chain |
| Torso | chest from shoulder line + spine up; hips from hip line (FULL only) | |

Head rotation relative to the chest is split between neck and head (`neck_share`, default 40 %).

## Mirroring

With `mirror=True` (the default) the image is flipped **before** detection. The avatar then moves like a reflection: raising your right hand raises the hand on the same side of the screen, which is the avatar's left. Detected hands are assigned to the pose's wrists by position; MediaPipe's handedness label is not used.

## Expressions

Raw ARKit blendshapes first pass through the **resting-face baseline**: per blendshape, the 5th percentile of the last 20 s (sampled at 10 Hz, capped at 0.6) is subtracted, and the rest is rescaled to 0..1. Blinks and gaze are left untouched. Pressing Calibrate replaces this with the values captured at that moment.

Each expression formula is then mapped from its input range to 0..1:

| VRM expression | Formula | Input range |
|---|---|---|
| `aa` | `jawOpen` | 0.04 – 0.40 |
| `oh` | `jawOpen × mouthFunnel` | 0.02 – 0.20 |
| `ou` | `max(mouthPucker, mouthFunnel) × (1 − jawOpen)` | 0.15 – 0.60 |
| `ee` | mean `mouthStretch` | 0.05 – 0.40 |
| `ih` | mean `mouthSmile × (1 − jawOpen)` | 0.10 – 0.50 |
| `happy` | mean `mouthSmile` | 0.15 – 0.70 |
| `angry` | mean `browDown` | 0.15 – 0.60 |
| `sad` | `mean mouthFrown × browInnerUp` | 0.05 – 0.40 |
| `surprised` | `browInnerUp × mean eyeWide` | 0.05 – 0.40 |
| `blinkLeft` / `blinkRight` | `eyeBlinkLeft` / `eyeBlinkRight` | 0.15 – 0.60 |

Then **mouth-shape competition**: aa/ih/ou/ee/oh are reweighted by `v^k / Σ v^k` (k = `viseme_sharpness`, 4) and scaled to the strongest value, so one shape leads. Ranges, gains and sharpness are all in `TrackerConfig`.

With `perfect_sync` (the default) the baseline-corrected 52 ARKit values are also sent under their ARKit names. The viewer applies only the expressions the avatar defines.

Gaze: `yaw > 0` looks to the avatar's own left and `pitch > 0` looks up, in degrees.

## Head corrections

- **Perspective:** the face matrix translation gives the direction to the camera. That direction is rotated onto straight ahead, so looking at the camera reads as neutral wherever the face sits in the frame (max 30°).
- **Auto neutral pitch:** the median head pitch over 30 s (max ±20°) is removed, for cameras above or below eye level.
- **Calibrate** overrides both.

## Idle pose and tracking loss

Any bone that is not tracked uses a relaxed idle pose: arms about 70° down, elbows bent 20°, fingers slightly curled. It never uses identity, which in the normalized rig is the T-pose. An arm counts as tracked only while its shoulder and elbow are visible **and** inside the image (2 % margin).

Bones are grouped (torso, each arm, each hand, each leg). A group that stops being tracked holds its last pose for 0.5 s, then blends to the idle pose over 0.5 s.

## Filtering defaults

| Signal | min_cutoff | beta |
|---|---|---|
| head | 1.0 | 0.3 |
| expressions (emotions) | 1.5 | 0.5 |
| mouth (aa ih ou ee oh) | 3.0 | 1.0 |
| blink | 4.0 | 1.0 |
| gaze | 2.0 | 0.5 |
| body | 0.8 | 0.2 |
| fingers | 1.2 | 0.3 |


## Profiles

| Profile | Models | Auto: switch up when |
|---|---|---|
| face | face | default |
| upper | face + pose-lite + hands | shoulders visible > 0.7 |
| full | face + pose-full + hands | hips and knees visible > 0.6 |

Switching up takes 30 consecutive frames and switching down takes 15. Hands only run while a wrist is visible.
