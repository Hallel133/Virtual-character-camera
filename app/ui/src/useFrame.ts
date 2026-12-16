import { useEffect, useState } from "react";
import { client, type Frame } from "./protocol";

/** The latest tracking frame, sampled at most ``hz`` times a second. */
export function useFrameSample(hz = 12): Frame | null {
  const [frame, setFrame] = useState<Frame | null>(client.latest);
  useEffect(() => {
    const id = setInterval(() => setFrame(client.latest), 1000 / hz);
    return () => clearInterval(id);
  }, [hz]);
  return frame;
}
