// The Steward page's model picker (3.3.7.0 R5; ollama_steward/candidates.py): the models that could run the steward
// here, each with why -- fits beside the main model, its size, tool calls verified. 3.6.0.38 (P6): in three groups,
// DEDICATED HOST, LOCAL, CO-RESIDING (the server's `group`, in the server's order inside each) and CLOUD (closed at
// first draw, StewardCloud.tsx); a host whose models could not be read is named; Make Steward (it was Use) writes
// ollama.steward.model and, by the server's rule, models.think for that ref -- each row says what before the press
// (StewardModelRows.tsx). A known-good small model to download shows only when nothing installed fits; its button is
// Local -> Library's Download and verify. `halo ollama steward candidates` prints the same list with each row's group.
import { useEffect } from "react";
import { loadCandidates, useChat } from "./chatstore";
import { StewardCloud } from "./StewardCloud";
import { GROUPS, StewardGroup } from "./StewardModelRows";

export function StewardModel() {
  const cands = useChat((s) => s.cands);
  const chosen = useChat((s) => s.chosen);
  const notRead = useChat((s) => s.notRead);
  const made = useChat((s) => s.made);
  useEffect(() => {
    void loadCandidates();
  }, []);
  return (
    <div className="lc-sm">
      <details className="lc-block" data-testid="steward-model" open={!chosen}>
        <summary className="rail-label mono">THE STEWARD'S MODEL · {chosen || "none chosen"}</summary>
        {GROUPS.map((g) => (
          <StewardGroup key={g.id} g={g} cands={cands} chosen={chosen}
                        notRead={notRead.filter((x) => x.group === g.id).map((x) => x.host)} />
        ))}
        <StewardCloud />
        {cands && !cands.length && <p className="muted">No local model here could run the steward yet.</p>}
      </details>
      {/* the answer of a Make Steward press; its line is held from the first draw, so nothing under it moves */}
      <div className="mono lc-said lc-sm-made" data-ok={made?.ok || undefined} data-testid="steward-made">{made?.text || " "}</div>
    </div>
  );
}
