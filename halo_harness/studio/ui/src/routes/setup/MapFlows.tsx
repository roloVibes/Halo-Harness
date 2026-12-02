// Setup's Map step, under the maps (3.6.0.36 D point 1, the owner's "init doesnt show all of the available workflows"):
// every workflow, read-only, "Workflows (N)" over the rows `halo workflows list` prints (studio/setup_state.team_block's
// `workflows`; the words are flowWords.ts). Every row whole: the box grows, a text is never cut. Nothing is picked or
// written here (crew.map stays the map's).
import { FLOWS_LINE, flowLines, flowsHead } from "./flowWords";
import { NONE, useSetup } from "./store";

export function MapFlows() {
  const rows = useSetup((s) => s.data?.team.workflows || NONE);
  return (
    <div className="su-flows" data-testid="setup-flows">
      <div className="su-group-head mono" data-testid="setup-flows-head">{flowsHead(rows)}</div>
      <p className="su-lead muted" data-testid="setup-flows-line">{FLOWS_LINE}</p>
      {flowLines(rows).map((r, i) => (
        <div key={`${i}:${r.name}`} className="su-flow" data-testid="setup-flow" data-name={r.name}>
          <span className="su-flow-name">{r.name}</span>
          <span className="og-chip mono">{r.chip}</span>
          <span className="su-flow-for muted">{r.text}</span>
        </div>
      ))}
    </div>
  );
}
