import { useState } from "react";
import { Preview } from "../avatar/Preview";
import type { AvatarMeta } from "../avatar/vrm-view";
import { cameraSettingsUrl, copyText, inApp, openSettings, openUrl, pickFile, quitApp, restartServer } from "../bridge";
import { cameraOptions, profileOptions } from "../labels";
import { Alert, Badge, Button, ErrorState, SelectField, Spinner, Switch, useToast } from "../obs";
import { client, send } from "../protocol";
import { useVtrack } from "../useVtrack";
import { StatusDot } from "../components/StatusDot";
import { FirstRun } from "./FirstRun";

export function Popover() {
  const snap = useVtrack();
  const toast = useToast();
  const [meta, setMeta] = useState<AvatarMeta | null>(null);
  const [avatarError, setAvatarError] = useState<string | null>(null);
  const st = snap.state;

  if (snap.status !== "open" && !st) {
    return (
      <div className="popover density-compact">
        <div className="popover-body" style={{ justifyContent: "center" }}>
          {snap.status === "connecting" ? (
            <Spinner size="lg" label="Starting tracking" />
          ) : (
            <ErrorState
              title="Tracking isn't running"
              message="The tracking service stopped. Restart it to continue."
              retryLabel="Restart tracking"
              onRetry={() => void restartServer().then(() => client.reconnect())}
            />
          )}
        </div>
      </div>
    );
  }
  if (!st) return null;
  if (!st.ui.firstRunDone) return <FirstRun state={st} />;

  const err = st.error;
  const cameraErr = err && (err.code === "camera_unavailable" || err.code === "camera_missing") ? err : null;
  const settingsUrl = cameraSettingsUrl();
  const slow = st.tracking && !cameraErr && snap.slow;

  const loadAvatar = async () => {
    try {
      const path = await pickFile("vrm");
      if (path) send({ cmd: "avatar", path });
    } catch (e) {
      toast({ title: (e as Error).message, tone: "info" });
    }
  };
  const copyObs = async () => {
    await copyText(st.overlayUrl);
    toast({ title: "OBS link copied", tone: "success" });
  };

  return (
    <div className="popover density-compact">
      <div className="popover-body">
        <div className="popover-head">
          <h1 className="heading grow">Virtual character camera</h1>
          <Switch
            label={<span className="visually-hidden">Tracking</span>}
            checked={st.tracking}
            onChange={(on) => send({ cmd: "tracking", value: on })}
          />
        </div>

        <div className="statusline tabular" aria-live="polite">
          {!st.tracking ? (
            <StatusDot tone="neutral">Paused</StatusDot>
          ) : cameraErr ? (
            <StatusDot tone="danger">No camera</StatusDot>
          ) : (
            <>
              <StatusDot tone={slow ? "warning" : "success"}>Tracking</StatusDot>
              <span>{snap.fps} fps</span>
              <span>{Math.round(client.latest?.timings.total ?? 0)} ms</span>
            </>
          )}
        </div>

        {cameraErr && (
          <Alert
            tone={cameraErr.code === "camera_missing" ? "warning" : "danger"}
            title={cameraErr.code === "camera_missing" ? "No camera found" : "Can't open the camera"}
            action={
              cameraErr.code === "camera_unavailable" && settingsUrl ? (
                <Button variant="secondary" onClick={() => openUrl(settingsUrl)}>
                  Open system settings
                </Button>
              ) : (
                <Button variant="secondary" onClick={() => send({ cmd: "reopen" })}>
                  Try again
                </Button>
              )
            }
          >
            {cameraErr.code === "camera_missing" && !st.cameras.length ? "Connect a camera, then try again." : cameraErr.message}
          </Alert>
        )}
        {slow && (
          <Alert tone="warning" title={`Tracking is slow (${snap.fps} fps)`}>
            Choose the Face profile, or set the device to GPU in Settings.
          </Alert>
        )}
        {(err?.code === "avatar_invalid" || avatarError) && (
          <Alert tone="danger" title="Can't load that avatar" onDismiss={() => (setAvatarError(null), send({ cmd: "dismiss" }))}>
            {avatarError ?? err?.message}
          </Alert>
        )}

        <div style={{ position: "relative" }}>
          <Preview
            avatar={st.avatar}
            onMeta={setMeta}
            onError={setAvatarError}
            label={meta ? `${meta.name}, live preview` : "Avatar preview"}
            empty={
              <>
                <p className="body-sm muted" style={{ margin: 0 }}>
                  No avatar yet. Load a VRM file to see it move.
                </p>
                <Button variant="secondary" onClick={loadAvatar}>
                  Load avatar
                </Button>
              </>
            }
          />
          {!st.tracking && st.avatar.kind && (
            <div className="preview-badge">
              <Badge>Paused</Badge>
            </div>
          )}
          {st.tracking && !cameraErr && st.avatar.kind && !snap.faceTracked && snap.fps > 0 && (
            <div className="preview-badge">
              <Badge>Face not found</Badge>
            </div>
          )}
        </div>

        <SelectField
          label="Camera"
          options={cameraOptions(st)}
          value={st.source.kind === "file" ? "file" : String(st.camera ?? "")}
          disabled={st.source.kind === "file" || !st.cameras.length}
          onChange={(e) => send({ cmd: "camera", value: Number(e.target.value) })}
        />
        <SelectField
          label="Profile"
          options={profileOptions(st, snap.activeProfile)}
          value={st.profile}
          onChange={(e) => send({ cmd: "profile", value: e.target.value })}
        />

        <div className="avatar-row">
          {meta?.thumbnail ? (
            <img className="avatar-thumb" src={meta.thumbnail} alt="" />
          ) : (
            <span className="avatar-thumb" aria-hidden="true">
              {st.avatar.kind === "png" ? "PNG" : "VRM"}
            </span>
          )}
          <div className="grow">
            <div className="truncate" style={{ fontWeight: 600 }}>
              {meta?.name ?? st.avatar.name ?? "No avatar"}
            </div>
            <div className="body-sm muted truncate">{meta ? `by ${meta.author}` : st.avatar.kind === "png" ? "PNG avatar" : "Load a .vrm file"}</div>
          </div>
          <Button variant="secondary" onClick={loadAvatar} disabled={!inApp} title={inApp ? undefined : "Needs the desktop app"}>
            {st.avatar.kind ? "Change" : "Load"}
          </Button>
        </div>

        <div className="actions">
          <Button variant="primary" onClick={() => {
              send({ cmd: "calibrate" });
              toast({ title: "Calibrated. This is your neutral pose now.", tone: "success" });
            }} disabled={!st.tracking}>
            Calibrate
          </Button>
          <Button variant="secondary" onClick={copyObs}>
            Copy OBS link
          </Button>
        </div>
      </div>
      <div className="popover-foot">
        <Button variant="ghost" onClick={() => openSettings()}>
          Settings
        </Button>
        {inApp && (
          <Button variant="ghost" onClick={() => quitApp()}>
            Quit
          </Button>
        )}
      </div>
    </div>
  );
}
