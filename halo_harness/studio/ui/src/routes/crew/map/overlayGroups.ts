// Auto's own groups (3.6.0.5 B2 B3 B4 B11 B22; R14 R15 R17 as changed for Auto): which group every helper of a session on
// Auto is drawn in, from its agent rows alone. Every child of main is in exactly one group; a child of a child is a member
// of its parent's group; a lone child is a group of one that a later child with the same key joins in place (the group's
// n and key never change, so no box changes its container); every hand-off is main's pick, drawn into its group, never
// counted off the map. A group is named in ONE place, groupName (../live/groups.ts). Pure: no React, no DOM, no store,
// no clock (tests/test_map_groups.py runs it in node).
//
// Where a row goes and its group's n: placeGroups (../live/groups.ts; the Live tree and the Timeline number the same
// groups with it, b/batch07). A workflow run's group lists its steps (R14's rows) only when the step runner's
// frames gave the workflow a block (`blocks[W]`: only a crew workflow sends `map_step`); without one it is drawn by its
// members like any other group.
import type { AgentRow } from "../../fleet/types";
import { groupName, isMainRow, placeGroups } from "../live/groups";
import { endLife, endWords, holdWords, runMark } from "../live/nowWords";
import type { StepRow } from "./mapTypes";
import { stateOf, type BoxState, type OvRow } from "./overlay";
import { rowStep, runEnd, type BlockLit } from "./overlayBlocks";

export type GRow = OvRow & { spawn?: AgentRow["spawn"]; since?: number | null; model_reason?: string | null; ended?: number | null };
/** `raw`: the row's own state (agent/agent_registry.py STATES; 3.6.0.13 L1): `state` reads queued as working and stopped as
 *  done, NOW and the state word read `raw`. 3.6.0.40: for a run's ended node, `raw` is its mark (nowWords.ts runMark:
 *  done, ended, stopped or failed, as its run ended) and `state` its box's (overlayBlocks.ts runEnd), never its row's
 *  `failed`: its edge, its ring and its group's counts follow how the run ended. */
export type Member = { aid: string; parent: string; who: string; description: string; model: string; state: BoxState; raw: string;
  cost: number; reason: string; made: boolean; started: number; ended: number; by?: string; step?: number;
  forStep?: string;
  /** 3.6.0.33 S1: a workflow run's node that ended: its run's end words (../live/nowWords.ts endWords), lifecycle and
   *  success; absent for any other row. */
  end?: string; life?: string; success?: boolean;
  /** 3.6.0.37 P11: a workflow run held before a step: its words (holdWords) */
  hold?: string };
export type AutoGroup = { n: number; key: string; by: "workflow" | "task" | "reply"; name: string; workflow?: string; members: Member[];
  steps?: StepRow[]; first: number };

const str = (v: unknown): string => (v == null ? "" : String(v));
const num = (v: unknown): number => (typeof v === "number" && isFinite(v) ? v : 0);
const ANY = ["", "general-purpose"]; // the type the engine writes when the call named none (agent/subagent.py)

/** The workflow W of a key "workflow:{W}#{run}" (the LAST "#" splits), else "". */
export function workflowOf(key: string): string {
  if (!key.startsWith("workflow:")) return "";
  const cut = key.lastIndexOf("#");
  return key.slice("workflow:".length, cut >= "workflow:".length ? cut : key.length);
}

function whoOf(r: GRow): string {
  if (r.crew?.saved && r.crew.agent) return str(r.crew.agent);
  const name = str(r.name), role = str(r.role);
  if (!ANY.includes(name)) return name;
  if (!ANY.includes(role)) return role;
  return "agent";
}

/** Auto's groups of one session's rows, in n order; `blocks`: the overlay's (blocksOf) for a workflow run's steps. */
export function autoGroups(rows: GRow[], blocks: Record<string, BlockLit> = {}): AutoGroup[] {
  const main = rows.find(isMainRow)?.agent_id || "main";
  const out: AutoGroup[] = [];
  for (const g of placeGroups(rows)) { // the one placing and numbering (../live/groups.ts), shared with the Live tree
    const members: Member[] = g.rows.map((r) => {
      const m: Member = { aid: r.agent_id, parent: str(r.parent), who: whoOf(r), description: str(r.spawn?.description) || str(r.task),
        model: str(r.model), state: stateOf([r]), raw: str(r.state), cost: num(r.cost_usd), reason: str(r.model_reason),
        made: r.crew ? !!r.crew.made_up : ANY.includes(str(r.name)), started: num(r.since), ended: num(r.ended) };
      if (str(r.parent) !== main) m.by = str(r.parent);
      if (typeof r.crew?.step === "number") m.step = r.crew.step;
      if (str(r.spawn?.plan_step)) m.forStep = str(r.spawn?.plan_step); // 3.6.0.23 PV: its parent's step, frozen at its start
      if (endWords(r)) { // 3.6.0.33 S1; 3.6.0.40: its edge, ring and counts follow how its run ended
        Object.assign(m, { end: endWords(r), life: endLife(r), success: !!r.square?.success,
          state: runEnd([r], m.state).state, raw: runMark(r) });
      }
      if (holdWords(r)) Object.assign(m, { hold: holdWords(r) }); // P11
      return m;
    });
    const w = workflowOf(g.key);
    const ag: AutoGroup = { n: g.n, key: g.key, by: g.by, name: groupName(g.rows, g.n), members, first: num(g.rows[0]?.since) };
    if (w) ag.workflow = w;
    const list = w ? blocks[w]?.steps || [] : [];
    if (list.length) {
      ag.steps = [...list].sort((p, q) => p.n - q.n).map((s) => {
        const mine = g.rows.filter((r) => str(r.crew?.workflow) === w && Number(r.crew?.step) === s.n);
        const r = mine[mine.length - 1]; // the newest round of that step: the step's state
        if (!r) return { n: s.n, step: s.step, agent: s.agent, model: "", state: "next" as const };
        // 3.6.0.40: the step's own agent (its block's, else this run's first row of the step) on the model of that
        // agent's newest row in THIS run; never the agent that answered its check (asked after the step's own calls,
        // its row tagged the same step). The block is the workflow's, shared by its runs: its model can be another's.
        const who = (x: GRow) => str(x.crew?.agent) || str(x.name);
        const agent = s.agent || who(mine[0]);
        const own = [...mine].reverse().find((x) => agent.split(" + ").includes(who(x)));
        return { n: s.n, step: s.step, agent, model: str(own?.model), state: rowStep(str(r.state)) };
      });
    }
    out.push(ag);
  }
  return out.sort((a, b) => a.n - b.n);
}
