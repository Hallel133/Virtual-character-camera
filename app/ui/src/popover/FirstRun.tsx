import { useState } from "react";
import { Preview } from "../avatar/Preview";
import { inApp, pickFile } from "../bridge";
import { cameraOptions } from "../labels";
import { Alert, Button, SelectField, useToast } from "../obs";
import { send, type State } from "../protocol";

const STEPS = 3;

/** Three skippable steps: camera, avatar, calibrate. */
export function FirstRun({ state }: { state: State }) {
  const [step, setStep] = useState(1);
  const toast = useToast();
  const finish = () => send({ cmd: "ui", value: { firstRunDone: true } });
  const next = () => (step < STEPS ? setStep(step + 1) : finish());

  const loadAvatar = async () => {
    try {
      const path = await pickFile("vrm");
      if (path) send({ cmd: "avatar", path });
    } catch (e) {
      toast({ title: (e as Error).message, tone: "info" });
    }
  };

  let body: React.ReactNode;
  let primary: React.ReactNode;
  if (step === 1) {
    body = (
      <>
        <h1 className="title">Choose your camera</h1>
        <p className="muted" style={{ margin: 0 }}>
          Virtual cameras, like the one from OBS, are listed but not picked for you.
        </p>
        {state.error?.code === "camera_unavailable" && (
          <Alert tone="danger" title="Can't open the camera">
            {state.error.message}
          </Alert>
        )}
        <SelectField
          label="Camera"
          options={cameraOptions(state)}
          value={state.source.kind === "file" ? "file" : String(state.camera ?? "")}
          disabled={state.source.kind === "file" || !state.cameras.length}
          onChange={(e) => send({ cmd: "camera", value: Number(e.target.value) })}
        />
      </>
    );
    primary = (
      <Button variant="primary" onClick={next}>
        Continue
      </Button>
    );
  } else if (step === 2) {
    body = (
      <>
        <h1 className="title">Load your avatar</h1>
        <p className="muted" style={{ margin: 0 }}>
          Use a VRM file, for example one made in VRoid Studio. You can change it later.
        </p>
        <Preview
          avatar={state.avatar}
          className="firstrun-preview"
          empty={<p className="body-sm muted" style={{ margin: 0 }}>No avatar loaded</p>}
        />
      </>
    );
    primary = state.avatar.kind ? (
      <Button variant="primary" onClick={next}>
        Continue
      </Button>
    ) : (
      <Button variant="primary" onClick={loadAvatar} disabled={!inApp}>
        Load avatar
      </Button>
    );
  } else {
    body = (
      <>
        <h1 className="title">Set your neutral pose</h1>
        <p className="muted" style={{ margin: 0 }}>
          Sit as you normally do, look at the camera with a relaxed face, then calibrate.
        </p>
        <Preview avatar={state.avatar} className="firstrun-preview" empty={null} />
      </>
    );
    primary = (
      <Button variant="primary" onClick={() => (send({ cmd: "calibrate" }), finish())}>
        Calibrate and finish
      </Button>
    );
  }

  return (
    <div className="popover density-compact">
      <div className="popover-body">
        <span className="steps">
          Step {step} of {STEPS}
        </span>
        {body}
      </div>
      <div className="popover-foot">
        <Button variant="ghost" onClick={step === 1 ? finish : () => setStep(step - 1)}>
          {step === 1 ? "Skip setup" : "Back"}
        </Button>
        <div className="obs-row">
          {step > 1 && (
            <Button variant="ghost" onClick={next}>
              Skip
            </Button>
          )}
          {primary}
        </div>
      </div>
    </div>
  );
}
