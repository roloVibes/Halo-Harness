// 3.6.0.41 (the gate on v3.6.0.40, conditions 1c and 9b): Session -> Cost of a Claude Code (or another MCP client's)
// session. Its "not known" sentence stays for the client's own agents (Cost.tsx passes it in); each hand-out worker
// Halo runs for it (agent kind `halo-worker`) gets its own line under it: its state, its turns and its tokens in and
// out EXACTLY as halo_job and halo_job_result give them (its row takes them from the same counts, guest/hand_out.py
// Job.counts; the words: fleet/agentNums.ts) and its cost (watchOnly.agentCost: "free (local)", the packet's words: a
// hand-out runs on his own local model). Read from the session's rows, an ended worker's too: its line stays after its
// end with its final numbers (the Timeline draws live agents only). With no worker: the sentence alone, as before.
import type { ReactNode } from "react";
import { numsOf } from "../fleet/agentNums";
import { keyOf } from "../fleet/store";
import type { AgentRow, SessionRow } from "../fleet/types";
import { agentCost, isWorker } from "../fleet/watchOnly";
import { hueOf } from "../shared/hues";

const SAYS = "the numbers halo_job and halo_job_result give for this job";

function WorkerLine({ ss, a, k }: { ss: SessionRow; a: AgentRow; k: string }) {
  const n = numsOf(ss, a);
  const name = a.name || a.agent_id;
  const parts: [string, string, string][] = n ? [[n.turns, "turns", "its turns: the model's calls that could use tools (what its turn cap counts)"],
    [n.tin, "in", "its tokens in: every call's prompt"], [n.tout, "out", "its tokens out: every call's answer"]] : [];
  const shown: ReactNode[] = [...parts.filter(([words]) => words).map(([words, part, what]) => (
    <span key={part} data-testid={`session-cost-worker-${part}`} title={what}>{words}</span>
  )), <b key="cost" data-testid="session-cost-worker-cost" title="its cost, as halo_job_result says it">{agentCost(ss, a.cost_usd, a)}</b>];
  return (
    <div className="sco-worker" data-state={a.state || "none"} data-testid="session-cost-worker" data-key={k} data-agent={a.agent_id}>
      <div className="sco-worker-head">
        <span className="sco-swatch" data-hc={hueOf(k)} aria-hidden="true" />
        <span className="sco-worker-name" title={a.task || undefined}>{name}</span>
        <span className="mono muted sco-row-state" data-testid="session-cost-worker-state">{a.state || "-"}</span>
      </div>
      {/* the parts in one line that wraps only between them (each part stays whole): grows, never cut */}
      <div className="sco-worker-nums mono" title={SAYS} data-testid="session-cost-worker-nums">
        {shown.flatMap((el, i) => (i ? [" · ", el] : [el]))}
      </div>
    </div>
  );
}

/** The guest's Cost: `none` (the "not known" sentence) and, when Halo runs hand-outs for it, one line per worker. */
export function GuestCost({ ss, hid, none }: { ss: SessionRow; hid: string; none: ReactNode }) {
  const workers = (ss.agents || []).filter(isWorker);
  if (!workers.length) return <>{none}</>;
  return (
    <div className="sco sco-guest" data-testid="session-cost-guest-detail" data-session={ss.session_id}>
      {none}
      <section className="sco-agents" data-testid="session-cost-workers">
        {/* its parts name themselves ("2 turns · 2,593 in · ..."): no column legend */}
        <div className="rail-label mono sco-agents-head" title="Halo runs these for this session: their turns, tokens and cost are Halo's own count">
          <span>HAND-OUTS HALO RUNS</span>
        </div>
        {workers.map((a) => <WorkerLine key={a.agent_id} ss={ss} a={a} k={keyOf(hid, ss.session_id, a.agent_id)} />)}
      </section>
    </div>
  );
}
