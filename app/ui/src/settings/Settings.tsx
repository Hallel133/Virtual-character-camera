import { useEffect, useState } from "react";
import { restartServer } from "../bridge";
import { ErrorState, Spinner, Tabs } from "../obs";
import { client } from "../protocol";
import { useVtrack } from "../useVtrack";
import { AboutTab } from "./AboutTab";
import { AvatarTab } from "./AvatarTab";
import { CameraTab } from "./CameraTab";
import { OutputTab } from "./OutputTab";
import { TrackingTab } from "./TrackingTab";

const TABS = ["camera", "tracking", "avatar", "output", "about"] as const;
type Tab = (typeof TABS)[number];

function tabFromHash(): Tab {
  const h = location.hash.slice(1) as Tab;
  return TABS.includes(h) ? h : "camera";
}

export function Settings() {
  const snap = useVtrack();
  const [tab, setTab] = useState<Tab>(tabFromHash());
  useEffect(() => {
    const on = () => setTab(tabFromHash());
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);

  if (!snap.state) {
    return (
      <div className="settings" style={{ justifyContent: "center", alignItems: "center" }}>
        {snap.status === "closed" ? (
          <ErrorState
            title="Tracking isn't running"
            message="Settings need the tracking service. Restart it to continue."
            retryLabel="Restart tracking"
            onRetry={() => void restartServer().then(() => client.reconnect())}
          />
        ) : (
          <Spinner size="lg" label="Connecting" />
        )}
      </div>
    );
  }
  const st = snap.state;
  const items = [
    { id: "camera", label: "Camera", content: <CameraTab state={st} /> },
    { id: "tracking", label: "Tracking", content: <TrackingTab state={st} active={snap.activeProfile} /> },
    { id: "avatar", label: "Avatar", content: <AvatarTab state={st} /> },
    { id: "output", label: "Output", content: <OutputTab state={st} /> },
    { id: "about", label: "About", content: <AboutTab state={st} /> },
  ];
  return (
    <div className="settings">
      <div className="settings-head">
        <h1 className="title">Settings</h1>
      </div>
      <div className="settings-tabs">
        <Tabs
          label="Settings sections"
          items={items}
          value={tab}
          onChange={(id) => {
            setTab(id as Tab);
            history.replaceState(null, "", `${location.search}#${id}`);
          }}
        />
      </div>
    </div>
  );
}
