#!/usr/bin/env bash
# Build a release of the desktop app with the tracker bundled inside.
#   macOS: app/src-tauri/target/release/bundle/dmg/*.dmg
# Needs uv, Node 20+, Rust. Extra arguments go to `tauri build`
# (for example: --bundles deb on Linux).
set -euo pipefail
cd "$(dirname "$0")/.."            # app/

echo "== 1/3 UI and OBS overlay"
npm ci
npm run build:overlay

echo "== 2/3 Tracker (PyInstaller)"
(cd ../core && uv sync && uv run --with pyinstaller python packaging/build.py)

echo "== 3/3 App bundle"
npx tauri build --config src-tauri/tauri.release.conf.json "$@"

echo "== Done"
find src-tauri/target/release/bundle -maxdepth 2 \( -name "*.dmg" -o -name "*.deb" -o -name "*.app" -o -name "*.AppImage" \) -print
