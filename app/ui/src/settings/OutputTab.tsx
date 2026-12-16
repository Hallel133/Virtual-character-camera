import { useEffect, useState } from "react";
import { copyText } from "../bridge";
import { StatusDot } from "../components/StatusDot";
import { Alert, Button, Card, Switch, TextField, useToast } from "../obs";
import { send, type State } from "../protocol";

export function OutputTab({ state }: { state: State }) {
  const toast = useToast();
  const [host, setHost] = useState(state.vmc.host);
  const [port, setPort] = useState(String(state.vmc.port));
  useEffect(() => (setHost(state.vmc.host), setPort(String(state.vmc.port))), [state.vmc.host, state.vmc.port]);
  const portNum = Number(port);
  const portError = !Number.isInteger(portNum) || portNum < 1 || portNum > 65535 ? "Enter a port from 1 to 65535." : undefined;
  const vmcError = state.error?.code === "vmc_error" ? state.error.message : null;
  const save = () => !portError && send({ cmd: "vmc", value: { host: host.trim() || "127.0.0.1", port: portNum } });

  return (
    <div className="section">
      <Card title="OBS">
        <div className="obs-row">
          <code className="url">{state.overlayUrl}</code>
          <Button
            variant="primary"
            onClick={async () => {
              await copyText(state.overlayUrl);
              toast({ title: "OBS link copied", tone: "success" });
            }}
          >
            Copy link
          </Button>
        </div>
        <ol className="steps-list">
          <li>In OBS, add a source and choose Browser.</li>
          <li>Paste the link as the URL and set the size to 1280 × 720.</li>
          <li>To use the avatar in Discord, Zoom or Meet, click Start Virtual Camera in OBS.</li>
        </ol>
      </Card>

      <Card title="VMC protocol">
        <p className="body-sm muted" style={{ margin: 0 }}>
          Sends the motion to other avatar apps, such as VSeeFace, Warudo or VNyan.
        </p>
        <Switch label="Send VMC" checked={state.vmc.enabled} onChange={(on) => send({ cmd: "vmc", value: { enabled: on } })} />
        <div className="two-col">
          <TextField label="Host" value={host} onChange={(e) => setHost(e.target.value)} onBlur={save} />
          <TextField label="Port" inputMode="numeric" value={port} error={portError} onChange={(e) => setPort(e.target.value)} onBlur={save} />
        </div>
        {vmcError ? (
          <Alert tone="danger" title="VMC isn't sending">
            {vmcError}
          </Alert>
        ) : (
          <StatusDot tone={state.vmc.enabled && state.tracking ? "success" : "neutral"}>
            {state.vmc.enabled ? (state.tracking ? `Sending to ${state.vmc.host}:${state.vmc.port}` : "On, waiting for tracking") : "Off"}
          </StatusDot>
        )}
      </Card>

      <Card title="Virtual camera">
        <p className="muted" style={{ margin: 0 }}>
          A built-in virtual camera is planned. Until then, use OBS's virtual camera as described above.
        </p>
      </Card>
    </div>
  );
}
