// A running saved workflow, drawn as itself (3.6.0.2 R14): one block per workflow W the session runs, every step a row
// "{i} {step} · {agent} · {model} · done | working | next | failed | stopped". Built from the step runner's `map_step` frames (keyed
// `box || "workflow:" + W`, crew/map_events.py step_emit; the `start` frame names every step) and from the rows the
// runtime tagged `crew.workflow = W, step = i` (R13): a step's agent is the step list's, else its agent frame's, else
// its first row's, and its model is that agent's row's (3.6.0.40: never the agent that answered the step's check, whose
// row carries the same step); a row's `crew.step_name` names a step that no start frame named (3.6.0.40: a page opened
// after the run started). A step's state is the further of its row's and its frames' (next < working < done | failed),
// so frames light the rows in order and a row never steps back. Pure: no React, no DOM, no store; its one runtime
// import is the pure nowWords.ts (node runs it through overlay.ts).
import { endWords, lifeMark } from "../live/nowWords";
import type { StepRow } from "./mapTypes";
import type { BoxState, OvEvent, OvMap, OvRow } from "./overlay";

export type BlockLit = {
  box: string | null; // the map box whose workflow is W, else none: the block is drawn under its caller
  caller: string; // the box that called it (the hop to `workflow:{W}`, else its rows' parent's box, else main)
  state: string; // running | done | ended | stopped | failed (3.6.0.40: as its run ended, lifeMark)
  words?: string; // 3.6.0.33 O2: its end frame's words (crew/run_truth.py end_words) once it ended
  steps: StepRow[];
  off: boolean | null; // the verdict of the hop that started it (null: no hop seen)
};
type St = StepRow["state"];

export const str = (v: unknown): string => (v == null ? "" : String(v)); // overlay.ts's too
const RANK: Record<St, number> = { next: 0, working: 1, done: 2, failed: 2, stopped: 2 };
// 3.6.0.33 S7: a step that was stopped says so; one of whose rows failed says failed, also beside a stopped row
const further = (a: St, b: St): St => (RANK[b] > RANK[a] || (a === "stopped" && b === "failed") ? b : a);

/** A row's state as a step's word. 3.6.0.33 S7: a row that was stopped is `stopped`, never `failed` (the receipt, the
 *  Feed and the group's own counts say stopped). */
export function rowStep(state: string): St {
  if (["running", "paused", "waiting"].includes(state)) return "working";
  if (state === "done") return "done";
  if (state === "stopped" || state === "cancelled") return "stopped";
  if (state === "failed" || state === "error") return "failed";
  return "next";
}
/** A frame's step state as a step's word. 3.6.0.33 S7: a step stopped by a person or at a cap is `stopped`. */
function frameStep(state: string): St {
  if (state === "running") return "working";
  if (state === "done" || state === "skipped") return "done";
  if (state === "capped" || state === "stopped") return "stopped";
  if (state === "failed") return "failed";
  return "next";
}

/** The blocks of the workflows the session runs: `boxOf(aid)` = the box an agent row is placed in. */
export function blocksOf(m: OvMap, rows: OvRow[], events: OvEvent[], boxOf: (aid: string) => string): Record<string, BlockLit> {
  const byFlow = new Map(m.boxes.filter((b) => b.workflow).map((b) => [b.workflow!, b.id]));
  const flowOfBox = new Map(m.boxes.filter((b) => b.workflow).map((b) => [b.id, b.workflow!]));
  const out: Record<string, BlockLit> = {};
  const get = (w: string): BlockLit => (out[w] = out[w] || { box: byFlow.get(w) || null, caller: "", state: "running", steps: [], off: null });
  const at = (b: BlockLit, i: number): StepRow => {
    let s = b.steps.find((x) => x.n === i);
    if (!s) b.steps.push((s = { n: i, step: `step ${i}`, agent: "", model: "", state: "next" }));
    return s;
  };
  for (const { event, data: d } of events) {
    const box = str(d.box), to = str(d.to);
    if (event === "map_hop" && to.startsWith("workflow:") && d.state === "start") {
      const b = get(to.slice(9));
      b.caller = str(d.from) || b.caller;
      b.off = !!d.off;
      continue;
    }
    if (event !== "map_step") continue;
    const w = str(d.workflow) || (box.startsWith("workflow:") ? box.slice(9) : flowOfBox.get(box) || "");
    if (!w) continue;
    const b = get(w);
    if (d.kind === "start") {
      b.state = "running";
      b.steps = (Array.isArray(d.steps) ? d.steps : []).map((s: unknown, i: number) => {
        const o = (s && typeof s === "object" ? s : { name: s }) as { name?: unknown; agent?: unknown; agents?: unknown };
        const agent = str(o.agent) || (Array.isArray(o.agents) ? o.agents.map(str).join(" + ") : "");
        return { n: i + 1, step: str(o.name), agent, model: "", state: "next" as St };
      });
    } else if (d.kind === "step") {
      const s = at(b, Number(d.n) || 0);
      if (d.name) s.step = str(d.name);
      s.state = further(s.state, frameStep(str(d.state)));
    } else if (d.kind === "agent") {
      const s = at(b, Number(d.n) || 0);
      if (d.name && !s.agent) s.agent = str(d.name);
      s.state = further(s.state, "working");
    } else if (d.kind === "end") { // R: done only for a success; O2: in the end frame's words; 3.6.0.40: as it ended
      b.state = d.success === false ? lifeMark(str(d.state) || "done", false) : str(d.state) || "done";
      if (d.words) b.words = str(d.words);
    }
  }
  for (const r of rows) {
    const w = str(r.crew?.workflow);
    if (!w) continue;
    const b = get(w);
    const s = at(b, Number(r.crew?.step) || 0), who = str(r.crew?.agent) || str(r.name);
    if (s.step === `step ${s.n}` && str(r.crew?.step_name)) s.step = str(r.crew?.step_name); // 3.6.0.40: no start frame
    // 3.6.0.40: the step's own agent (the step list's, else its agent frame's, else its first row's) on its own model;
    // the agent that answers the step's check (`repeat.by`) is asked after the step's own calls, its row tagged so too
    s.agent = s.agent || who;
    if (s.agent.split(" + ").includes(who)) s.model = str(r.model) || s.model;
    s.state = further(s.state, rowStep(str(r.state)));
    if (!b.caller && r.parent) b.caller = boxOf(str(r.parent));
  }
  for (const b of Object.values(out)) {
    b.steps.sort((p, q) => p.n - q.n);
    b.caller = b.caller || "main";
    if (b.state === "running" && b.steps.length && b.steps.every((s) => s.state === "done")) b.state = "done";
  }
  return out;
}

/** 3.6.0.33 O2: a box whose workflow run ended (its node's `square.end`, crew/run_truth.py end_words): drawn done only
 *  for a success, said in those words alone; a box still at work keeps its state and has no end words. 3.6.0.40: marked
 *  as its run ended (nowWords.ts lifeMark): `ended` for a run that ran to its end without a success, `stopped` for one
 *  stopped by you or at a cap, `failed` only for a run that failed. */
export function runEnd(rs: OvRow[], state: BoxState): { state: BoxState; end: string } {
  if (state === "working" || state === "waiting") return { state, end: "" };
  const run = [...rs].reverse().find((r) => endWords(r)); // 3.6.0.33 S5: the one function decides a run's ended node
  return run ? { state: lifeMark(str(run.square?.life), !!run.square?.success), end: endWords(run) }
    : { state, end: "" };
}

/** 3.6.0.37 P11: a workflow run held before a step (crew/runner_hold.py on_row): its row's words, else "". */
export const heldWords = (rs: OvRow[]): string => str(rs.find((r) => str(r.state) === "paused" && str(r.square?.hold))?.square?.hold);

/** The step a running block is on (its first working step), for its head "workflow {W} · step {i} of {n}". */
export const runningStep = (b: { state: string; steps: StepRow[] }): number | undefined =>
  b.state === "running" ? b.steps.find((s) => s.state === "working")?.n : undefined;
