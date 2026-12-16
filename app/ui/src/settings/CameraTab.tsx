import { useEffect, useState } from "react";
import { cameraOptions } from "../labels";
import { Button, Card, SelectField, Switch } from "../obs";
import { client, send, type State } from "../protocol";

const RESOLUTIONS = [
  { value: "640x480", label: "640 × 480" },
  { value: "1280x720", label: "1280 × 720 (recommended)" },
  { value: "1920x1080", label: "1920 × 1080" },
];

/** Camera image with tracking landmarks, refreshed a few times a second. */
function Diagnostic({ active }: { active: boolean }) {
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    if (!active) return;
    let url: string | null = null;
    let stop = false;
    const tick = async () => {
      try {
        const r = await fetch(client.url(`/debug.jpg?t=${Date.now()}`));
        if (r.ok && !stop) {
          const next = URL.createObjectURL(await r.blob());
          if (url) URL.revokeObjectURL(url);
          url = next;
          setSrc(next);
        }
      } catch {
        /* server restarting */
      }
      if (!stop) setTimeout(tick, 250);
    };
    void tick();
    return () => {
      stop = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [active]);
  return src ? (
    <img className="diag" src={src} alt="Camera image with tracking points" />
  ) : (
    <div className="diag" role="img" aria-label="No camera image" />
  );
}

export function CameraTab({ state }: { state: State }) {
  const res = `${state.capture.width}x${state.capture.height}`;
  return (
    <div className="section">
      <Card title="Input">
        <SelectField
          label="Camera"
          hint="Virtual cameras, like OBS Virtual Camera, are marked and never picked by default."
          options={cameraOptions(state)}
          value={state.source.kind === "file" ? "file" : String(state.camera ?? "")}
          disabled={state.source.kind === "file" || !state.cameras.length}
          onChange={(e) => send({ cmd: "camera", value: Number(e.target.value) })}
        />
        <div className="two-col">
          <SelectField
            label="Resolution"
            options={RESOLUTIONS.some((r) => r.value === res) ? RESOLUTIONS : [...RESOLUTIONS, { value: res, label: res.replace("x", " × ") }]}
            value={res}
            onChange={(e) => {
              const [width, height] = e.target.value.split("x").map(Number);
              send({ cmd: "capture", value: { width, height } });
            }}
          />
          <SelectField
            label="Frame rate"
            options={[
              { value: "30", label: "30 fps" },
              { value: "60", label: "60 fps" },
            ]}
            value={String(state.capture.fps)}
            onChange={(e) => send({ cmd: "capture", value: { fps: Number(e.target.value) } })}
          />
        </div>
        <Switch
          label="Mirror"
          hint="Move like a reflection: raise your right hand and the hand on the same side of the screen rises."
          checked={state.config.mirror}
          onChange={(on) => send({ cmd: "config", value: { mirror: on } })}
        />
        <div>
          <Button variant="secondary" onClick={() => send({ cmd: "cameras" })}>
            Refresh camera list
          </Button>
        </div>
      </Card>
      <Card title="What the tracker sees">
        <Diagnostic active={state.tracking} />
        <p className="body-sm muted" style={{ margin: 0 }}>
          {state.tracking ? "Dots mark the face, lines the body and hands." : "Tracking is paused."}
        </p>
      </Card>
    </div>
  );
}
