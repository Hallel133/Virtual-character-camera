import { useEffect, useState } from "react";
import { Slider } from "../components/Slider";
import { StatusDot } from "../components/StatusDot";
import { PROFILE_LABEL, profileOptions } from "../labels";
import { Card, SelectField, Switch } from "../obs";
import { send, type Config, type Frame, type State } from "../protocol";
import { useFrameSample } from "../useFrame";

// Smoothing slider 0..100 <-> One Euro min_cutoff on a log scale (0.3 .. 5 Hz).
const MC_MIN = 0.3;
const MC_MAX = 5.0;
const toSlider = (mc: number) => Math.round((100 * Math.log(mc / MC_MIN)) / Math.log(MC_MAX / MC_MIN));
const toCutoff = (s: number) => Number((MC_MIN * Math.pow(MC_MAX / MC_MIN, s / 100)).toFixed(3));

const SMOOTHING: [key: string, label: string][] = [
  ["head", "Head"],
  ["expressions", "Face expressions"],
  ["mouth", "Mouth"],
  ["body", "Body"],
  ["fingers", "Fingers"],
];

const EXPRESSIONS: [key: string, label: string][] = [
  ["aa", "aa"],
  ["ih", "ih"],
  ["ou", "ou"],
  ["ee", "ee"],
  ["oh", "oh"],
  ["blink", "Blink"],
  ["happy", "Happy"],
  ["angry", "Angry"],
  ["sad", "Sad"],
  ["surprised", "Surprised"],
];

const CONFIDENCE: [key: string, label: string][] = [
  ["face", "Face"],
  ["pose", "Body"],
  ["hand_left", "Left hand"],
  ["hand_right", "Right hand"],
];

/** A slider that keeps its own value while dragging and saves on release. */
function useDraft(value: number): [number, (v: number) => void] {
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);
  return [draft, setDraft];
}

function SmoothingSlider({ cfg, k, label }: { cfg: Config; k: string; label: string }) {
  const f = cfg.filters[k];
  const [v, setV] = useDraft(f ? toSlider(f.min_cutoff) : 50);
  return (
    <Slider
      label={label}
      value={v}
      format={() => ""}
      onChange={setV}
      onCommit={(s) => send({ cmd: "config", value: { filters: { ...cfg.filters, [k]: { ...f, min_cutoff: toCutoff(s) } } } })}
    />
  );
}

function GainSlider({ cfg, k, label, level }: { cfg: Config; k: string; label: string; level: number }) {
  const keys = k === "blink" ? ["blinkLeft", "blinkRight"] : [k];
  const [v, setV] = useDraft(cfg.expression_gain[keys[0]] ?? 1);
  return (
    <Slider
      label={label}
      value={v}
      min={0.5}
      max={2}
      step={0.05}
      format={(x) => `${x.toFixed(2)}×`}
      meter={level}
      onChange={setV}
      onCommit={(g) => {
        const gains = { ...cfg.expression_gain };
        keys.forEach((kk) => (gains[kk] = g));
        send({ cmd: "config", value: { expression_gain: gains } });
      }}
    />
  );
}

function confidenceWord(v: number | undefined): [tone: "success" | "warning" | "neutral", word: string] {
  if (v === undefined || v <= 0) return ["neutral", "Lost"];
  if (v >= 1) return ["success", "Tracked"];
  return ["warning", "Holding"];
}

export function TrackingTab({ state, active }: { state: State; active: Frame["profile"] | null }) {
  const cfg = state.config;
  const frame = useFrameSample(12);
  const e = frame?.expressions ?? {};
  const level = (k: string) => (k === "blink" ? ((e.blinkLeft ?? 0) + (e.blinkRight ?? 0)) / 2 : (e[k] ?? 0));
  const t = frame?.timings ?? {};
  const devices = Object.values(state.delegates);
  const onGpu = devices.includes("gpu");

  return (
    <div className="section">
      <Card title="Profile">
        <SelectField
          label="What to track"
          hint={
            state.profile === "auto"
              ? `Auto switches to Upper body when your shoulders are visible (${Math.round(cfg.upper_visibility * 100)}%) and to Full body when your hips and knees are (${Math.round(cfg.full_visibility * 100)}%).`
              : undefined
          }
          options={profileOptions(state, active)}
          value={state.profile}
          onChange={(ev) => send({ cmd: "profile", value: ev.target.value })}
        />
        {active && state.profile === "auto" && <p className="body-sm muted" style={{ margin: 0 }}>Now tracking: {PROFILE_LABEL[active]}</p>}
      </Card>

      <Card title="Tracking now">
        <div className="conf-grid">
          {CONFIDENCE.map(([k, label]) => {
            const [tone, word] = confidenceWord(frame?.confidence[k]);
            return (
              <div className="conf" key={k}>
                <span className="obs-label">{label}</span>
                <StatusDot tone={tone}>{word}</StatusDot>
              </div>
            );
          })}
        </div>
      </Card>

      <Card title="Smoothing">
        <p className="body-sm muted" style={{ margin: 0 }}>
          Smooth hides small jitter but reacts later. Responsive follows fast moves but shows more jitter.
        </p>
        <div className="scale-ends" aria-hidden="true">
          <span>Smoother</span>
          <span>More responsive</span>
        </div>
        <div className="slider-list">
          {SMOOTHING.map(([k, label]) => (
            <SmoothingSlider key={k} cfg={cfg} k={k} label={label} />
          ))}
        </div>
      </Card>

      <Card title="Expression strength">
        <p className="body-sm muted" style={{ margin: 0 }}>
          The bar under each slider shows the live level. Raise the strength if an expression never reaches the end.
        </p>
        <div className="expr-grid">
          {EXPRESSIONS.map(([k, label]) => (
            <GainSlider key={k} cfg={cfg} k={k} label={label} level={level(k)} />
          ))}
        </div>
      </Card>

      <Card title="Corrections">
        <Switch
          label="Learn my resting face automatically"
          hint="Removes a mouth or brow shape you hold at rest, without pressing Calibrate."
          checked={cfg.auto_baseline}
          onChange={(on) => send({ cmd: "config", value: { auto_baseline: on } })}
        />
        <Switch
          label="Correct for camera position"
          hint="Looking at the camera reads as looking straight ahead, even if the camera is above or below your eyes."
          checked={cfg.perspective_correction && cfg.auto_neutral}
          onChange={(on) => send({ cmd: "config", value: { perspective_correction: on, auto_neutral: on } })}
        />
        <Switch
          label="Hold pose briefly when tracking is lost"
          hint="Keeps the last pose for half a second, then relaxes. Off: relaxes at once."
          checked={cfg.hold_seconds > 0}
          onChange={(on) => send({ cmd: "config", value: { hold_seconds: on ? 0.5 : 0 } })}
        />
      </Card>

      <Card title="Performance">
        <SelectField
          label="Device"
          hint={onGpu ? "Running on the GPU." : "Running on the CPU."}
          options={[
            { value: "auto", label: "Auto (GPU where available)" },
            { value: "gpu", label: "GPU" },
            { value: "cpu", label: "CPU" },
          ]}
          value={cfg.delegate}
          onChange={(ev) => send({ cmd: "config", value: { delegate: ev.target.value } })}
        />
        <dl className="kv tabular">
          <dt>Face</dt>
          <dd>{t.face !== undefined ? `${t.face.toFixed(1)} ms` : "Not running"}</dd>
          <dt>Body</dt>
          <dd>{t.pose !== undefined ? `${t.pose.toFixed(1)} ms` : "Not running"}</dd>
          <dt>Hands</dt>
          <dd>{t.hands !== undefined ? `${t.hands.toFixed(1)} ms` : "Not running"}</dd>
          <dt>Whole frame</dt>
          <dd>{t.total !== undefined ? `${t.total.toFixed(1)} ms` : "Not running"}</dd>
        </dl>
      </Card>
    </div>
  );
}

