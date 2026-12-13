// 3.6.0.38 (P6): THE STEWARD'S MODEL's CLOUD block, closed at first draw. Opened, the shared picker lists the cloud
// models of the providers set up (each row with its price in / out); Make Steward writes ollama.steward.model only.
// The cost words are the server's (local_steward_chat_api.cloud_lines: the code's own numbers). Nothing is read until
// the block is opened, and a pick alone writes nothing: the button does, saying what it writes.
import { useState } from "react";
import { Button } from "../../lib/ui";
import { ModelSelect } from "../shared/ModelSelect";
import { makeSteward, useChat } from "./chatstore";

const LOCAL = ["ol:", "hf:local/", "hf:mlx/", "local:"];

export function StewardCloud() {
  const lines = useChat((s) => s.cloud);
  const [open, setOpen] = useState(false);
  const [picked, setPicked] = useState("");
  const local = LOCAL.some((p) => picked.startsWith(p));
  return (
    <section className="lc-sm-group" aria-label="CLOUD" data-testid="steward-group" data-group="cloud">
      <div className="rail-label mono">CLOUD</div>
      <p className="muted lc-sm-line">A cloud provider's model: every call it makes costs money.</p>
      <details data-testid="steward-cloud" onToggle={(e) => setOpen(e.currentTarget.open)}>
        <summary className="mono">Pick a cloud model...</summary>
        {open && (
          <div className="lc-sm-cloud">
            {lines.map((x) => <p key={x} className="muted lc-sm-says" data-testid="steward-cloud-line">{x}</p>)}
            <ModelSelect value={picked} onPick={setPicked} label="Cloud model" testid="steward-cloud-model" noTest
                         only={(m) => !m.local} onlyWhat="cloud model" />
            <Button size="sm" variant="ghost" disabled={!picked || local} onClick={() => void makeSteward(picked)}
                    data-testid="steward-cloud-make"
                    title={local ? "a local model: this block makes a cloud model the Steward" : picked ? `ollama.steward.model = ${picked}` : "pick a model first"}>
              Make Steward
            </Button>
          </div>
        )}
      </details>
    </section>
  );
}
