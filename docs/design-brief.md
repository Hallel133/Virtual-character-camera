# Design brief: Virtual character camera (desktop app)

Paste this into Claude Design. It describes what the app must show and do. It makes **no visual decisions**: colors, type, layout and style are yours to design.

## What the product is

A free, open-source desktop app that turns a normal webcam into motion capture for a 3D (VRM) or 2D (PNG) avatar. Face, upper body, hands and optionally full body are tracked. The animated avatar goes to:
- OBS, as a transparent browser source
- other apps (Discord, Zoom, Meet) through OBS's virtual camera, and later our own
- other VTuber apps over the VMC protocol

Users are streamers and people in video calls. They open the app, check that tracking works, and then mostly leave it running in the background. **Most of the time, the app lives in the menu bar (macOS) or system tray (Windows/Linux).**

Tone: calm, compact and utilitarian, like a system utility, not a game launcher.

## Platforms and constraints

- macOS, Windows and Linux with one design. No platform-specific window chrome inside our surfaces; native title bars are fine.
- Light and dark mode, following the OS.
- The avatar preview is a **live 3D canvas** (WebGL) with a transparent background. Design how it sits on a background; it is not a static image.
- Every control is reachable by keyboard and has a visible focus state.
- UI language: English first. Hebrew (right-to-left) later, so avoid layouts that only work left-to-right.
- Built with web tech inside a small native shell (Tauri), so anything CSS can do is fine. Avoid heavy blur or shadow effects; they cost GPU time next to a live 3D render.

## Surfaces

### 1. Menu-bar / tray popover (about 320 × 480)

Opens from the menu-bar or tray icon; this is the main surface. Content:

| Element | Data / states |
|---|---|
| Live avatar preview | WebGL canvas, roughly square. States: tracking; no avatar loaded (prompt to load one); camera unavailable (error); paused. |
| Tracking toggle | On / Off. When on, a subtle live indicator. |
| Status line | fps (typically 15–60), latency in ms (10–60), active profile name. |
| Camera picker | List of camera names, e.g. "FaceTime HD Camera", "Logitech BRIO", "OBS Virtual Camera (virtual)". Virtual cameras are listed but marked; a real camera is chosen by default. Can show an error such as "camera in use". |
| Profile | Auto / Face / Upper body / Full body. In Auto, show which one is active right now, e.g. "Auto · Upper body". |
| Avatar picker | Current avatar name + thumbnail; "Load…" for a .vrm file or a PNG set. |
| Calibrate | One button: "look at the camera with a neutral face". Short feedback after pressing. |
| Copy OBS link | Copies `http://127.0.0.1:39540/overlay`; confirms "Copied". |
| Settings… / Quit | Opens window 2; quits the app. |

### 2. Settings window (about 720 × 520), five tabs

**Camera**
- Camera list (same data as the popover), resolution (1280×720 default; 640×480, 1920×1080), frame rate (30 / 60).
- Mirror toggle (on by default).
- Small live camera image with tracking landmarks drawn on it, used for diagnosis.

**Tracking**
- Profile (Auto / Face / Upper / Full), and for Auto two read-only "switches at" thresholds.
- Smoothing sliders, each 0–100 with "Smooth ↔ Responsive" end labels: Head, Face expressions, Mouth, Body, Fingers.
- Per-expression intensity: aa, ih, ou, ee, oh (mouth shapes), blink, happy, angry, sad, surprised. Each has a gain slider (0.5–2.0) and a **live meter** (0–1, updated 30× per second).
- Live confidence indicators: Face, Body, Left hand, Right hand (each 0–1 or lost).
- Toggles: "Learn my resting face automatically", "Correct for camera position", "Hold pose briefly when tracking is lost".
- Performance: inference device (Auto / GPU / CPU) and current fps per model (face, body, hands, in ms).

**Avatar**
- Current avatar: name, author, VRM version (0.x / 1.0).
- License fields from the file: allowed users, commercial use, redistribution, license URL. These must be readable, not hidden.
- Load or replace the avatar.
- PNG-tuber mode: four image slots (idle + eyes open, idle + eyes closed, talking + eyes open, talking + eyes closed), each with drop-zone and empty/filled states; a "mouth opens at" threshold slider.

**Output**
- OBS: overlay URL with Copy, and a 3-step "How to add it to OBS" hint.
- VMC: on/off, host (default 127.0.0.1), port (default 39539), status (sending / off / error).
- Virtual camera (future): placeholder row saying it comes later.

**About**
- Version, license (MIT), GitHub link, credits (MediaPipe, three-vrm).

### 3. First run (inside the popover or a small window)

Three steps:
1. Choose camera, with a live preview. The camera permission prompt may appear here on macOS.
2. Load an avatar (.vrm) or skip; a default placeholder avatar is used until then.
3. "Look at the camera, then Calibrate".

Each step can be skipped.

## States to design explicitly

- Camera permission denied (macOS), with a button that opens System Settings.
- No camera found.
- Avatar file invalid or not a VRM.
- Tracking lost: face not seen. The avatar keeps its last pose, then relaxes; show a gentle notice, not an alarm.
- Low performance: fps below 20, with a hint to use the Face profile or the GPU.

## What to bring back

1. The screens above (light and dark) as HTML or images.
2. The design tokens: colors (with light and dark values), type scale, spacing scale, corner radius, icon set.
3. Any interaction notes: hover, focus, transitions.

The design will then be implemented in the app's web UI. The live preview and meters will be wired to the real tracking data.
