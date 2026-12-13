// 3.6.0.38 (P6): one group of THE STEWARD'S MODEL (StewardModel.tsx) and its rows. The group is the server's
// (ollama_steward/candidates.py group_of: from config and addresses alone); each row keeps its why, and Make Steward
// says under it what the press writes -- the same server function writes it (local_steward_chat_api.make_plan). A row
// whose model does not fit at the steward's window shows the command that makes a full-GPU twin: shown, never run here.
import { Button } from "../../lib/ui";
import { type Candidate, type Group, makeSteward } from "./chatstore";

export const GROUPS: { id: Group; head: string; line: string }[] = [
  { id: "dedicated", head: "DEDICATED HOST",
    line: "No session or role model is set to run on these hosts, so asking the Steward swaps none of them out." },
  { id: "co-residing", head: "LOCAL, CO-RESIDING",
    line: "On a machine your session or role models run on: the Steward's model takes memory beside them, and a load can push one out." },
];

function Row({ c, chosen }: { c: Candidate; chosen: string | null }) {
  return (
    <li className="lc-adv-row" data-testid="steward-candidate" data-ref={c.ref} data-group={c.group} data-installed={c.installed || undefined}>
      <div className="lc-adv-head">
        <span className="mono">{c.model}</span>
        {c.ref === chosen && <span className="og-chip mono">in use</span>}
        <span className="muted lc-adv-says">{c.why}</span>
      </div>
      {c.installed && c.ref !== chosen && (
        <div className="lc-sm-make">
          <Button size="sm" variant="ghost" onClick={() => void makeSteward(c.ref)} data-testid="steward-make" title={c.make || undefined}>
            Make Steward
          </Button>
          <span className="mono muted lc-sm-says" data-testid="steward-make-says">{c.make}</span>
        </div>
      )}
      {c.twin && (
        <div className="lc-sm-twin" data-testid="steward-twin">
          <code className="mono lc-cli-line">{c.twin.cli}</code> <span className="muted">{c.twin.says}</span>
        </div>
      )}
      {!c.installed && (
        <code className="mono lc-cli-line">{`halo models pull ${c.model.slice(3).split("@")[0]} --host ${c.host}`}</code>
      )}
    </li>
  );
}

export function StewardGroup({ g, cands, chosen, notRead }: {
  g: (typeof GROUPS)[number]; cands: Candidate[] | null; chosen: string | null; notRead: string[];
}) {
  const rows = (cands || []).filter((c) => c.group === g.id);
  return (
    <section className="lc-sm-group" aria-label={g.head} data-testid="steward-group" data-group={g.id}>
      <div className="rail-label mono">{g.head}</div>
      <p className="muted lc-sm-line">{g.line}</p>
      {notRead.map((h) => <p key={h} className="mono muted lc-sm-says" data-testid="steward-not-read">{`'${h}': no models read`}</p>)}
      {cands === null ? <p className="muted">reading the hosts...</p>
        : rows.length ? <ul className="lc-model-list">{rows.map((c) => <Row key={c.model} c={c} chosen={chosen} />)}</ul>
          : <p className="muted" data-testid="steward-group-none">none</p>}
    </section>
  );
}
