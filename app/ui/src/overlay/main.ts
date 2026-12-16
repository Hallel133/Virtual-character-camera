// OBS Browser Source: the avatar alone on a transparent page. Served by the
// tracking server at /overlay; follows whatever avatar the app has loaded.
import "../app.css";
import { PngView } from "../avatar/png-view";
import { VrmView } from "../avatar/vrm-view";
import { client, type Avatar } from "../protocol";

const canvas = document.getElementById("avatar") as HTMLCanvasElement;
const smooth = new URLSearchParams(location.search).get("smooth") !== "0";
let view: VrmView | PngView | null = null;
let key: string | null = null;

function show(avatar: Avatar | undefined) {
  const next = avatar?.kind === "vrm" ? avatar.url! : avatar?.kind === "png" ? JSON.stringify(avatar.slots) : null;
  if (next === key) return;
  key = next;
  view?.dispose();
  view = null;
  if (!avatar || !next) return;
  if (avatar.kind === "vrm") {
    const v = new VrmView(canvas, "auto");
    v.smooth = smooth;
    void v.load(client.url(avatar.url!)).catch((e) => console.error(e));
    view = v;
  } else {
    const v = new PngView(canvas);
    const slots = Object.fromEntries(Object.entries(avatar.slots ?? {}).map(([k, u]) => [k, client.url(u!)]));
    void v.load(slots, avatar.threshold ?? 0.3).catch((e) => console.error(e));
    view = v;
  }
}

client.subscribe(() => show(client.getSnapshot().state?.avatar));
client.onFrame((f) => view?.push(f));
(window as unknown as { __vtrack: object }).__vtrack = { client };
