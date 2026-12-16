import { openUrl } from "../bridge";
import { GITHUB_URL } from "../labels";
import { Button, Card } from "../obs";
import type { State } from "../protocol";

export function AboutTab({ state }: { state: State }) {
  return (
    <div className="section">
      <Card title="Virtual character camera">
        <dl className="kv">
          <dt>Version</dt>
          <dd className="tabular">{state.version}</dd>
          <dt>License</dt>
          <dd>MIT, free and open source</dd>
          <dt>Tracking</dt>
          <dd>MediaPipe by Google (Apache 2.0)</dd>
          <dt>Avatars</dt>
          <dd>three-vrm by pixiv (MIT), three.js (MIT)</dd>
        </dl>
        <div>
          <Button variant="secondary" onClick={() => openUrl(GITHUB_URL)}>
            Open on GitHub
          </Button>
        </div>
      </Card>
    </div>
  );
}
