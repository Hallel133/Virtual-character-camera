import { useSyncExternalStore } from "react";
import { client, type Snapshot } from "./protocol";

export function useVtrack(): Snapshot {
  return useSyncExternalStore(client.subscribe, client.getSnapshot);
}
