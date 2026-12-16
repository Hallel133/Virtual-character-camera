// Copy the built OBS overlay into the Python package, so `vtrack run`
// serves it at /overlay without a CDN. Run after `vite build`.
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const app = dirname(dirname(fileURLToPath(import.meta.url)));
const dist = join(app, "dist");
const target = join(app, "..", "core", "src", "vtrack", "viewer");
if (!existsSync(join(dist, "overlay.html"))) throw new Error("dist/overlay.html missing: run vite build first");

// Only the overlay page and the files it references.
const html = readFileSync(join(dist, "overlay.html"), "utf8");
const assets = new Set();
const pending = [...html.matchAll(/(?:src|href)="\.\/(assets\/[^"]+)"/g)].map((m) => m[1]);
while (pending.length) {
  const a = pending.pop();
  if (assets.has(a)) continue;
  assets.add(a);
  if (a.endsWith(".js")) {
    const code = readFileSync(join(dist, a), "utf8");
    for (const m of code.matchAll(/["'`]\.\/([\w.-]+\.(?:js|css))["'`]/g)) pending.push(`assets/${m[1]}`);
  }
}
rmSync(join(target, "assets"), { recursive: true, force: true });
mkdirSync(join(target, "assets"), { recursive: true });
cpSync(join(dist, "overlay.html"), join(target, "overlay.html"));
for (const a of assets) cpSync(join(dist, a), join(target, a));
console.log(`overlay -> ${target} (${assets.size} assets)`);
