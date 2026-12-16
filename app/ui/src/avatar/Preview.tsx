import { useEffect, useRef, useState } from "react";
import { Spinner } from "../obs";
import { client, type Avatar } from "../protocol";
import { PngView } from "./png-view";
import { VrmView, type AvatarMeta, type Framing } from "./vrm-view";

interface Props {
  avatar: Avatar | undefined;
  framing?: Framing;
  className?: string;
  /** Shown when there is no avatar. */
  empty?: React.ReactNode;
  onMeta?: (meta: AvatarMeta | null) => void;
  onError?: (message: string | null) => void;
  label?: string;
}

type Load = "idle" | "loading" | "ready" | "error";

/** Live avatar canvas fed by tracking frames. */
export function Preview({ avatar, framing = "bust", className, empty, onMeta, onError, label }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [load, setLoad] = useState<Load>("idle");
  const kind = avatar?.kind ?? null;
  const key = kind === "vrm" ? avatar?.url : kind === "png" ? JSON.stringify(avatar?.slots) : null;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !kind || !key) {
      setLoad("idle");
      onMeta?.(null);
      return;
    }
    setLoad("loading");
    let cancelled = false;
    let view: VrmView | PngView;
    if (kind === "vrm") {
      const v = new VrmView(canvas, framing);
      view = v;
      v.load(client.url(avatar!.url!))
        .then((meta) => {
          if (cancelled) return;
          setLoad("ready");
          onMeta?.(meta);
          onError?.(null);
        })
        .catch((e: Error) => {
          if (cancelled) return;
          setLoad("error");
          onMeta?.(null);
          onError?.(e.message || "The avatar could not be loaded.");
        });
    } else {
      const v = new PngView(canvas);
      view = v;
      const slots = Object.fromEntries(Object.entries(avatar!.slots ?? {}).map(([k, u]) => [k, client.url(u!)]));
      v.load(slots, avatar!.threshold ?? 0.3)
        .then(() => !cancelled && (setLoad("ready"), onMeta?.(null), onError?.(null)))
        .catch((e: Error) => !cancelled && (setLoad("error"), onError?.(e.message)));
    }
    if (client.latest) view.push(client.latest);
    const off = client.onFrame((f) => view.push(f));
    return () => {
      cancelled = true;
      off();
      view.dispose();
    };
  }, [kind, key, framing]);

  return (
    <div className={`preview ${className ?? ""}`} role="img" aria-label={label ?? "Avatar preview"}>
      <canvas ref={canvasRef} key={`${kind}-${key}`} />
      {!kind && <div className="preview-overlay">{empty}</div>}
      {load === "loading" && (
        <div className="preview-overlay">
          <Spinner label="Loading avatar" />
        </div>
      )}
    </div>
  );
}
