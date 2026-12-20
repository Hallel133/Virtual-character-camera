# Desktop app

A tray / menu-bar app built with [Tauri 2](https://tauri.app). It runs the tracker (`core/`) in the background and shows its UI in two web pages:
- **popover:** opens from the menu-bar or tray icon
- **settings:** a normal window

The UI is built from the project's design system, made in Claude Design and stored unchanged in `ui/public/design/`.

```
app/
  ui/                 web UI (Vite + TypeScript + React from the design system)
    popover.html      main window: preview, tracking, camera, profile, avatar
    settings.html     Camera · Tracking · Avatar · Output · About
    overlay.html      OBS Browser Source (copied into the Python package)
    public/design/    design system: tokens.css, bundle.css/js, React 18
    src/
  src-tauri/          native shell (Rust): tray, windows, tracker process
```

## Run it in development

You need [uv](https://docs.astral.sh/uv/), Node 20+ and [Rust](https://rustup.rs). On macOS you also need the Xcode command-line tools (`xcode-select --install`).

```bash
cd core && uv sync && cd ..
```

```bash
cd app && npm install
```

```bash
npm run tauri dev
```

The icon appears in the menu bar (macOS) or system tray, and the window opens once. The app starts the tracker with `uv run` from `../core`, so the first start downloads the tracking models. On macOS the camera permission prompt names your terminal app, because in development the tracker runs from it.

Options for testing:

| Variable | Effect |
|---|---|
| `VTRACK_EXTRA_ARGS="--source clip.mp4"` | Track a looping video instead of a camera |
| `VTRACK_CORE_DIR=/path/to/core` | Use another checkout of the tracker |
| `VTRACK_SETTINGS=/tmp/s.json` | Use a separate settings file (fresh first run) |

## UI in a browser

The pages also run in a normal browser against a running tracker. This is useful for working on the design. Choosing files needs the app.

```bash
cd core && uv run vtrack run --avatar avatar.vrm
```

```bash
cd app && npm run dev
```

Then open `http://localhost:5173/popover.html?port=39540`. Add `&theme=dark` to force a theme. Add `&mock=denied` (or `missing`, `noavatar`, `slow`, `paused`, `firstrun`, `offline`) to show a state the camera cannot produce on demand.

## OBS overlay

```bash
npm run build:overlay
```

This builds the UI and copies `overlay.html` and its files into `core/src/vtrack/viewer/`, so `vtrack run` serves the bundled overlay at `/overlay` without a CDN. Without that step, the older viewer page is served.

## Updating the design system

Export the design system from Claude Design and replace the files in `ui/public/design/`:
- `tokens.css`
- `bundle.css`
- `bundle.js`
- `lib/` (React)

Then copy `components/index.d.ts` to `ui/src/obs.d.ts`. App-specific layout lives only in `ui/src/app.css`, which uses the tokens and no colors of its own.

## Release build

```bash
npm run release
```

This runs `scripts/build-release.sh`, which:
1. builds the UI and the OBS overlay;
2. freezes the tracker with PyInstaller into `core/dist/vtrack-server/`, models included (`core/packaging/`);
3. runs `tauri build` with `src-tauri/tauri.release.conf.json`, which bundles that folder as `Contents/Resources/vtrack-server/`.

On macOS the result is `src-tauri/target/release/bundle/dmg/*.dmg`, ad-hoc signed. GitHub Actions (`.github/workflows/release-mac.yml`) does the same on a Mac runner for every push to `claude/mac-installer` and every `v*` tag. Tags also publish the `.dmg` on a GitHub Release.

To check a frozen tracker on its own:

```bash
cd core && uv run python packaging/smoke.py dist/vtrack-server/vtrack-server
```

## Not done yet

- **Notarization:** needs a paid Apple Developer ID. Without it, the first launch needs right-click → Open.
- **Intel Macs:** universal or x86_64 builds.
- **Windows and Linux installers:** the same script works with `--bundles` for those platforms, but it is not wired into CI yet.
- **Built-in virtual camera:** for now, OBS's virtual camera is used.
