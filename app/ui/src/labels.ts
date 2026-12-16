import type { Config, Frame, State } from "./protocol";

export const PROFILE_LABEL: Record<Config["profile"] | Frame["profile"], string> = {
  auto: "Auto",
  face: "Face",
  upper: "Upper body",
  full: "Full body",
};

export function profileOptions(state: State | null, active: Frame["profile"] | null) {
  const autoLabel = active && state?.profile === "auto" ? `Auto · ${PROFILE_LABEL[active]}` : "Auto";
  return [
    { value: "auto", label: autoLabel },
    { value: "face", label: "Face" },
    { value: "upper", label: "Upper body" },
    { value: "full", label: "Full body" },
  ];
}

export function cameraOptions(state: State | null) {
  const cams = state?.cameras ?? [];
  if (state?.source.kind === "file") return [{ value: "file", label: state.source.name ?? "Video file" }];
  if (!cams.length) return [{ value: "", label: "No camera found" }];
  return cams.map((c) => ({ value: String(c.index), label: c.virtual ? `${c.name} (virtual)` : c.name }));
}

export const GITHUB_URL = "https://github.com/Hallel133/virtual-character-camera";
