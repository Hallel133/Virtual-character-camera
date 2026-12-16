import { useId } from "react";

interface Props {
  label: string;
  value: number;
  min?: number;
  max?: number;
  step?: number;
  /** Words under each end of the track, e.g. ["Smooth", "Responsive"]. */
  ends?: [string, string];
  format?: (v: number) => string;
  onChange: (v: number) => void;
  /** Called once when the user lets go (for saving). */
  onCommit?: (v: number) => void;
  meter?: number;
}

/** Range input styled from the design tokens (the system has no slider). */
export function Slider({ label, value, min = 0, max = 100, step = 1, ends, format, onChange, onCommit, meter }: Props) {
  const id = useId();
  const pct = ((value - min) / (max - min)) * 100;
  return (
    <div className="slider">
      <div className="slider-head">
        <label className="obs-label" htmlFor={id}>
          {label}
        </label>
        <output htmlFor={id} className="slider-value">
          {format ? format(value) : value}
        </output>
      </div>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        style={{ "--pct": `${pct}%` } as React.CSSProperties}
        onChange={(e) => onChange(Number(e.target.value))}
        onPointerUp={(e) => onCommit?.(Number((e.target as HTMLInputElement).value))}
        onKeyUp={(e) => onCommit?.(Number((e.target as HTMLInputElement).value))}
      />
      {meter !== undefined && <Meter value={meter} label={`${label} live level`} />}
      {ends && (
        <div className="slider-ends" aria-hidden="true">
          <span>{ends[0]}</span>
          <span>{ends[1]}</span>
        </div>
      )}
    </div>
  );
}

/** A 0..1 level bar. */
export function Meter({ value, label }: { value: number; label: string }) {
  const v = Math.max(0, Math.min(1, value));
  return (
    <div className="meter" role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={1} aria-valuenow={Number(v.toFixed(2))}>
      <div className="meter-fill" style={{ inlineSize: `${v * 100}%` }} />
    </div>
  );
}
