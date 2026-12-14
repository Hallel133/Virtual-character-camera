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

| VRM expression | From ARKit blendshapes |
|---|---|
| `blinkLeft` / `blinkRight` | `eyeBlinkLeft` / `eyeBlinkRight`, remapped 0.15 → 0, 0.6 → 1 |
| `aa` | `jawOpen` |
| `oh` | `jawOpen × mouthFunnel × 2` |
| `ou` | `max(mouthPucker, mouthFunnel) × (1 − jawOpen)` |
| `ee` | mean `mouthStretch` |
| `ih` | mean `mouthSmile × (1 − jawOpen) × 0.6` |
| `happy` | mean `mouthSmile` |
| `angry` | mean `browDown` |
| `sad` | `mean mouthFrown × browInnerUp × 2` |
| `surprised` | `browInnerUp × mean eyeWide × 2` |

With `perfect_sync` (the default) the raw 52 ARKit values are also sent under their ARKit names. The viewer applies only the expressions the avatar defines.

Gaze: `yaw > 0` looks to the avatar's own left and `pitch > 0` looks up, in degrees.

## Filtering defaults

| Signal | min_cutoff | beta |
|---|---|---|
| head | 1.0 | 0.3 |
| expressions | 1.5 | 0.5 |
| blink | 4.0 | 1.0 |
| gaze | 2.0 | 0.5 |
| body | 0.8 | 0.2 |
| fingers | 1.2 | 0.3 |

When a source is lost, its last pose is held for 0.5 s and then fades to rest over 0.5 s.

## Profiles

| Profile | Models | Auto: switch up when |
|---|---|---|
| face | face | default |
| upper | face + pose-lite + hands | shoulders visible > 0.7 |
| full | face + pose-full + hands | hips and knees visible > 0.6 |

Switching up takes 30 consecutive frames and switching down takes 15. Hands only run while a wrist is visible.
