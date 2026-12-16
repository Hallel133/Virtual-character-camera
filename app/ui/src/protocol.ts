// Client for the local tracking server (see docs/protocol.md).
import { serverPort } from "./bridge";

export type Quat = [number, number, number, number];

export interface Frame {
  type: "frame";
  t: number;
  profile: "face" | "upper" | "full";
  bones: Record<string, Quat>;
  root: [number, number, number];
  expressions: Record<string, number>;
  lookAt: [number, number];
  confidence: Record<string, number>;
  timings: Record<string, number>;
}

export interface Camera {
  index: number;
  name: string;
  virtual: boolean;
}

export type ErrorCode = "camera_missing" | "camera_unavailable" | "avatar_invalid" | "vmc_error";

export interface Avatar {
  kind: "vrm" | "png" | null;
  name?: string;
  url?: string;
  slots?: Partial<Record<PngSlot, string>>;
  threshold?: number;
}
export type PngSlot = "idle_open" | "idle_closed" | "talk_open" | "talk_closed";

export interface Config {
  profile: "auto" | "face" | "upper" | "full";
  mirror: boolean;
  delegate: "auto" | "gpu" | "cpu";
  auto_baseline: boolean;
  perspective_correction: boolean;
  auto_neutral: boolean;
  hold_seconds: number;
  upper_visibility: number;
  full_visibility: number;
  expression_gain: Record<string, number>;
  filters: Record<string, { min_cutoff: number; beta: number; d_cutoff: number }>;
  [key: string]: unknown;
}

export interface State {
  type: "state";
  version: string;
  tracking: boolean;
  source: { kind: "camera" | "file"; name: string | null };
  cameras: Camera[];
  camera: number | null;
  capture: { width: number; height: number; fps: number };
  profile: Config["profile"];
  config: Config;
  delegates: Record<string, string>;
  avatar: Avatar;
  vmc: { enabled: boolean; host: string; port: number };
  ui: { firstRunDone?: boolean; [key: string]: unknown };
  error: { code: ErrorCode; message: string } | null;
  overlayUrl: string;
}

export type Status = "connecting" | "open" | "closed";

export interface Snapshot {
  status: Status;
  port: number | null;
  state: State | null;
  /** Tracking frames per second, measured over the last second. */
  fps: number;
  /** Live profile reported by the latest frame (resolves "auto"). */
  activeProfile: Frame["profile"] | null;
  faceTracked: boolean;
  /** Below 20 fps for 3 seconds in a row (ignores start-up). */
  slow: boolean;
}

type Listener = () => void;

/** Screenshot/demo overrides: ?mock=denied|missing|noavatar|slow|firstrun|paused|offline */
const MOCK = new URLSearchParams(location.search).get("mock");

function mockState(s: State): State {
  if (!MOCK) return s;
  switch (MOCK) {
    case "denied":
      return {
        ...s,
        error: {
          code: "camera_unavailable",
          message: "Can't open FaceTime HD Camera. Allow camera access in system settings, or close other apps that are using it.",
        },
      };
    case "missing":
      return { ...s, cameras: [], camera: null, error: { code: "camera_missing", message: "No camera found. Connect a camera and try again." } };
    case "noavatar":
      return { ...s, avatar: { kind: null } };
    case "firstrun":
      return { ...s, ui: { ...s.ui, firstRunDone: false } };
    case "paused":
      return { ...s, tracking: false };
    default:
      return { ...s, ui: { firstRunDone: true, ...s.ui } };
  }
}

class Client {
  private ws: WebSocket | null = null;
  private listeners = new Set<Listener>();
  private frameListeners = new Set<(f: Frame) => void>();
  private snap: Snapshot = { status: "connecting", port: null, state: null, fps: 0, activeProfile: null, faceTracked: false, slow: false };
  private ticks = 0;
  private slowTicks = 0;
  private frames = 0;
  private lastFace = false;
  latest: Frame | null = null;
  private retry = 500;

  constructor() {
    setInterval(() => this.tick(), 1000);
    void this.connect();
  }

  private set(patch: Partial<Snapshot>) {
    this.snap = { ...this.snap, ...patch };
    this.listeners.forEach((l) => l());
  }

  private tick() {
    const fps = MOCK === "slow" ? 14 : this.frames;
    this.frames = 0;
    // The first second after (re)connecting is partial; don't judge speed on it.
    this.ticks = fps > 0 ? this.ticks + 1 : 0;
    this.slowTicks = this.ticks > 1 && fps > 0 && fps < 20 ? this.slowTicks + 1 : 0;
    const slow = MOCK === "slow" || this.slowTicks >= 3;
    const live = this.latest?.profile ?? null;
    if (fps !== this.snap.fps || live !== this.snap.activeProfile || this.lastFace !== this.snap.faceTracked || slow !== this.snap.slow) {
      this.set({ fps, activeProfile: live, faceTracked: this.lastFace, slow });
    }
  }

  async connect(): Promise<void> {
    if (MOCK === "offline") {
      this.set({ status: "closed" });
      return;
    }
    const port = await serverPort();
    this.set({ status: "connecting", port });
    const ws = new WebSocket(`ws://127.0.0.1:${port}/ws`);
    this.ws = ws;
    ws.onopen = () => {
      this.retry = 500;
      this.set({ status: "open" });
    };
    ws.onclose = () => {
      if (this.ws !== ws) return;
      this.set({ status: "closed" });
      setTimeout(() => void this.connect(), this.retry);
      this.retry = Math.min(this.retry * 2, 5000);
    };
    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.type === "frame") {
        this.frames++;
        this.latest = msg;
        this.lastFace = (msg.confidence?.face ?? 0) >= 1;
        this.frameListeners.forEach((l) => l(msg));
      } else if (msg.type === "state") {
        this.set({ state: mockState(msg) });
      }
    };
  }

  reconnect() {
    this.ws?.close();
  }

  send(cmd: Record<string, unknown>) {
    if (MOCK) {
      // Mocked screens are read-only.
      if (cmd.cmd === "ui") this.set({ state: this.snap.state && { ...this.snap.state, ui: { ...this.snap.state.ui, ...(cmd.value as object) } } });
      return;
    }
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(cmd));
  }

  subscribe = (l: Listener) => {
    this.listeners.add(l);
    return () => this.listeners.delete(l);
  };

  onFrame(l: (f: Frame) => void) {
    this.frameListeners.add(l);
    return () => this.frameListeners.delete(l);
  }

  getSnapshot = () => this.snap;

  url(path: string): string {
    return `http://127.0.0.1:${this.snap.port}${path}`;
  }
}

export const client = new Client();

export const send = (cmd: Record<string, unknown>) => client.send(cmd);
