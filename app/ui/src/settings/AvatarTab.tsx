import { useEffect, useState } from "react";
import { Preview } from "../avatar/Preview";
import type { AvatarMeta } from "../avatar/vrm-view";
import { inApp, openUrl, pickFile } from "../bridge";
import { Slider } from "../components/Slider";
import { Alert, Button, Card, useToast } from "../obs";
import { client, send, type PngSlot, type State } from "../protocol";

const SLOTS: [PngSlot, string][] = [
  ["idle_open", "Quiet, eyes open"],
  ["idle_closed", "Quiet, eyes closed"],
  ["talk_open", "Talking, eyes open"],
  ["talk_closed", "Talking, eyes closed"],
];

export function AvatarTab({ state }: { state: State }) {
  const toast = useToast();
  const [meta, setMeta] = useState<AvatarMeta | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const a = state.avatar;
  const [threshold, setThreshold] = useState(a.threshold ?? 0.3);
  useEffect(() => setThreshold(a.threshold ?? 0.3), [a.threshold]);

  const guard = async (fn: () => Promise<void>) => {
    try {
      await fn();
    } catch (e) {
      toast({ title: (e as Error).message, tone: "info" });
    }
  };
  const loadVrm = () =>
    guard(async () => {
      const path = await pickFile("vrm");
      if (path) send({ cmd: "avatar", path });
    });
  const pickSlot = (slot: PngSlot) =>
    guard(async () => {
      const path = await pickFile("png");
      if (!path) return;
      // The server merges slots, so only the changed one is sent.
      send({ cmd: "avatar", png: { slots: { [slot]: path }, threshold } });
    });

  return (
    <div className="section">
      {!inApp && (
        <Alert tone="info" title="Open the desktop app to choose files">
          This page is running in a browser, which can't pass file locations to the tracker.
        </Alert>
      )}
      {(loadError || state.error?.code === "avatar_invalid") && (
        <Alert tone="danger" title="Can't load that avatar" onDismiss={() => (setLoadError(null), send({ cmd: "dismiss" }))}>
          {loadError ?? state.error?.message}
        </Alert>
      )}

      <Card
        title="3D avatar (VRM)"
        actions={
          <Button variant={a.kind === "vrm" ? "secondary" : "primary"} onClick={loadVrm} disabled={!inApp}>
            {a.kind === "vrm" ? "Replace avatar" : "Load avatar"}
          </Button>
        }
      >
        {a.kind === "vrm" ? (
          <div className="two-col">
            <Preview avatar={a} onMeta={setMeta} onError={setLoadError} className="firstrun-preview" label="Avatar preview" />
            {meta ? (
              <dl className="kv" aria-label="Avatar details">
                <dt>Name</dt>
                <dd>{meta.name}</dd>
                <dt>Author</dt>
                <dd>{meta.author}</dd>
                <dt>Format</dt>
                <dd>VRM {meta.vrmVersion}{meta.version ? `, version ${meta.version}` : ""}</dd>
                <dt>Who may use it</dt>
                <dd>{meta.allowedUsers}</dd>
                <dt>Commercial use</dt>
                <dd>{meta.commercial}</dd>
                <dt>Sharing the file</dt>
                <dd>{meta.redistribution}</dd>
                <dt>Changes</dt>
                <dd>{meta.modification}</dd>
                <dt>License</dt>
                <dd>
                  {meta.licenseUrl ? (
                    <a href={meta.licenseUrl} onClick={(e) => (e.preventDefault(), void openUrl(meta.licenseUrl!))}>
                      Read the license
                    </a>
                  ) : (
                    "Not stated"
                  )}
                </dd>
              </dl>
            ) : (
              <p className="muted">Reading the avatar's details…</p>
            )}
          </div>
        ) : (
          <p className="muted" style={{ margin: 0 }}>
            No 3D avatar loaded. VRM files come from tools like VRoid Studio. The license terms stored in the file are shown here once
            it loads.
          </p>
        )}
      </Card>

      <Card title="2D avatar (PNG)">
        <p className="body-sm muted" style={{ margin: 0 }}>
          Four pictures that swap as you talk and blink. Only the first one is required.
        </p>
        <div className="slots">
          {SLOTS.map(([slot, label]) => {
            const url = a.kind === "png" ? a.slots?.[slot] : undefined;
            return (
              <button key={slot} type="button" className={`slot ${url ? "filled" : ""}`} onClick={() => pickSlot(slot)} disabled={!inApp}>
                {url ? <img src={client.url(url)} alt="" /> : null}
                <span>{label}</span>
                {!url && <span className="caption">{slot === "idle_open" ? "Required" : "Optional"}</span>}
              </button>
            );
          })}
        </div>
        <Slider
          label="Mouth opens at"
          value={threshold}
          min={0.05}
          max={0.8}
          step={0.05}
          format={(v) => `${Math.round(v * 100)}%`}
          onChange={setThreshold}
          onCommit={(v) => a.kind === "png" && send({ cmd: "avatar", png: { threshold: v } })}
        />
      </Card>

      {a.kind && (
        <div>
          <Button variant="danger" onClick={() => send({ cmd: "avatar", clear: true })}>
            Remove avatar
          </Button>
        </div>
      )}
    </div>
  );
}
