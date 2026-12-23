// The lit Map's overlay (3.6.0.0 R4, the v3 design's "While a session runs, the same map lights up"): ONE pure function
// from what one session says -- its agent rows (GET fleet / the feed's agent_state) and its map frames
// (crew/map_events.py: map_hop, map_step) -- to what the map draws over the boxes and lines he built: each box's state, what it does now and its cost;
// the hand-off moving along the line the runtime's receipt named; an opened workflow box's steps; the helpers the
// session made up, under the box that started them; and every row that matches nothing, shown in the strip (never
// dropped). Agents -> 4 · Live and Session's drawing call it. No runtime imports but its pure siblings overlayBlocks.ts and truthToolWords.ts (tests/test_map_overlay.py runs them in node).
//
// 3.6.0.2 R14: a row tagged with a workflow (`crew.workflow`) is a step row of that workflow's block (overlayBlocks.ts),
// whatever its name, before anything else; R15: every other child is a named row inside its box (`kids`); R17: on a map of
// his a child with no `crew.line` is off the map (`offCount`; on the default map every hand-off is main's pick, never
// counted); R48: a hand-off on no line of the map is kept (`off`), never taken for a removed box.
//
// Matching a row to a box: its `crew.box` (the runtime tagged the spawn: crew/map_run.py), else a workflow box whose
// workflow its `square` names (a step's agent, the workflow's node), else an agent box that has its name; a row none of
// those claim is a helper made up for the task, under the box its parent row belongs to; a row whose parent belongs to
// no box (or a tag naming a box the map no longer has) is a stranger: the strip shows it, tagged.

import { blocksOf, heldWords, runEnd, str, type BlockLit } from "./overlayBlocks";
import { toolWords } from "./truthToolWords";

export type OvRow = {
  agent_id: string; parent?: string | null; name?: string | null; role?: string | null; state?: string | null; cost_usd?: number | null;
  current?: string | null; task?: string | null; model?: string | null; kind?: string | null;
  crew?: { map?: string; box?: string; line?: string; made_up?: boolean; workflow?: string; step?: number; step_name?: string; agent?: string; saved?: boolean } | null;
  square?: { name?: string; end?: string; life?: string; success?: boolean; hold?: string } | null;
};
export type OvEvent = { event: string; data: Record<string, unknown> };
export type OvMap = { boxes: { id: string; agent?: string | string[]; workflow?: string }[]; lines: { from: string; to: string }[] };
export type BoxState = "working" | "waiting" | "done" | "failed" | "idle" | "ended" | "stopped"; // 3.6.0.40: ended, stopped: a run's marks (runEnd)
export type OvBox = { state: BoxState; doing: string; cost: number; agents: string[]; models: string[]; end?: string }; // end: O2 runEnd
export type Pulse = { from: string; to: string; task: string; t: number; background: boolean };
export type LineLit = { t: number; task: string; why: string; background: boolean; running: boolean; skipped: string };
/** `parent`: the agent that started it (R4b: a helper started by a helper is counted "+N under it", not drawn). */
export type Helper = { aid: string; box: string; name: string; task: string; state: BoxState; cost: number; model: string; parent: string; end?: string };
export type Stranger = { aid: string; name: string; why: string; state: BoxState; end?: string }; // end: S5, a run's ended node's words
export type StepLit = { n: number; name: string; state: string; agents: string[]; rounds: number; checks: number; said: string };
export type Steps = { state: string; steps: StepLit[] };
/** R15: a child drawn as a row inside its box: saved (`made` false) or made up; `unlined` = no line brought it; `off` = and
 *  on a map of his (R17). */
export type Kid = { aid: string; made: boolean; agent: string; model: string; task: string; state: BoxState; unlined: boolean; off: boolean;
  /** the agent that started it (P4 batch 13: whose `under:` page "+{n} under it" opens) */
  parent: string };
/** R48: hand-offs on no line of the map, by `from>to`: how many, the last one's words and time, still in flight. */
export type OffHop = { from: string; to: string; n: number; sender: string; task: string; t: number; running: boolean; off: boolean };
export type Overlay = {
  boxes: Record<string, OvBox>; lines: Record<string, LineLit>; pulses: Pulse[]; helpers: Helper[]; strangers: Stranger[];
  steps: Record<string, Steps>; waiting: string[]; gone: string[];
  blocks: Record<string, BlockLit>; kids: Record<string, Kid[]>; off: OffHop[]; offCount: number;
  facts: { working: number; waiting: number; cost: number; models: string[]; hops: number };
};

export const PULSE_S = 4; // the line's label shows the task this long after a hand-off, then its When again
const LIVE = ["queued", "running", "paused"];
const ANY = ["", "general-purpose"]; // the spec of a child made up for its task (R13)
type Place = { box: string; helper: boolean; why: string; workflow?: string };
const num = (v: unknown): number => (typeof v === "number" && isFinite(v) ? v : 0);
export { blocksOf, type BlockLit };
export const lineKey = (from: string, to: string) => `${from}>${to}`;

/** 3.6.0.11: what `rs` spent, a finished helper counted once: a row's figure already holds its finished children's,
 *  so each row gives its own share (session/shares.ts sharesOf's rule; here because this file imports nothing). */
export function spent(rs: OvRow[], all: OvRow[]): number {
  const own = (r: OvRow) => Math.max(0, num(r.cost_usd) - all.filter((k) => k.parent === r.agent_id && ["done", "failed", "stopped"].includes(str(k.state)))
    .reduce((a, k) => a + num(k.cost_usd), 0));
  return Math.round(rs.reduce((a, r) => a + own(r), 0) * 1e6) / 1e6;
}

export function stateOf(rows: OvRow[]): BoxState {
  const s = rows.map((r) => str(r.state));
  if (s.includes("waiting")) return "waiting";
  if (s.some((x) => LIVE.includes(x))) return "working";
  if (!s.length) return "idle";
  if (s.includes("failed") && !s.includes("done")) return "failed";
  return "done";
}

/** What a box does now, in a few words: its first live row's tool or "thinking", "waiting on you", "done". */
export function doingOf(rows: OvRow[], state: BoxState): string {
  if (state === "idle") return "not used yet";
  if (state === "waiting") return "waiting on you";
  if (state === "done" || state === "failed" || heldWords(rows)) return heldWords(rows) || state; // P11: a run held before a step
  const r = rows.find((x) => LIVE.includes(str(x.state)) && str(x.current)) || rows.find((x) => LIVE.includes(str(x.state)));
  const cur = toolWords(str(r?.current).trim()); // the ONE rule: raw JSON arguments first, then a built-in's short form
  const words = cur && cur !== "thinking" ? cur : "thinking";
  return words; // 3.6.0.2 R10: whole; the box grows to hold it
}

function boxOf(m: OvMap): { byName: Map<string, string>; byFlow: Map<string, string>; ids: Set<string> } {
  const byName = new Map<string, string>(), byFlow = new Map<string, string>(), ids = new Set(["main", ...m.boxes.map((b) => b.id)]);
  for (const b of m.boxes) {
    if (b.workflow) byFlow.set(b.workflow, b.id);
    for (const a of Array.isArray(b.agent) ? b.agent : b.agent ? [b.agent] : []) if (!byName.has(a)) byName.set(a, b.id);
  }
  return { byName, byFlow, ids };
}

/** Each row's place: a box id (`box`), a helper under a box (`helper`), or nothing (`stranger`, with why). */
export function place(m: OvMap, rows: OvRow[]): Map<string, Place> {
  const { byName, byFlow, ids } = boxOf(m);
  const byId = new Map(rows.map((r) => [r.agent_id, r]));
  const out = new Map<string, Place>();
  const resolve = (r: OvRow, depth = 0): Place => {
    const got = out.get(r.agent_id);
    if (got) return got;
    let p: Place;
    const tag = r.crew || null;
    if (r.agent_id === "main" || (!r.parent && str(r.kind) === "main")) p = { box: "main", helper: false, why: "" };
    else if (tag?.workflow) p = { box: byFlow.get(tag.workflow) || "", helper: false, why: "", workflow: tag.workflow }; // R14: first
    else if (tag?.box) p = ids.has(tag.box) ? { box: tag.box, helper: !!tag.made_up, why: "" } : { box: "", helper: false, why: `its box ${tag.box} is not on this map (removed since)` };
    else if (r.square?.name && byFlow.has(str(r.square.name))) p = { box: byFlow.get(str(r.square.name))!, helper: false, why: "" };
    else if (byName.has(str(r.name))) p = { box: byName.get(str(r.name))!, helper: false, why: "" };
    else {
      const parent = r.parent ? byId.get(r.parent) : undefined;
      const up = parent && depth < 24 ? resolve(parent, depth + 1) : null;
      p = up && up.box ? { box: up.box, helper: true, why: "" } : { box: "", helper: false, why: parent ? "its parent is on no box" : "no box and no parent on this map" };
    }
    out.set(r.agent_id, p);
    return p;
  };
  for (const r of rows) resolve(r);
  return out;
}

function stepsOf(evs: OvEvent[]): Record<string, Steps> {
  const out: Record<string, Steps> = {};
  for (const { event, data: d } of evs) {
    if (event !== "map_step") continue;
    const box = str(d.box);
    const w = (out[box] = out[box] || { state: "running", steps: [] });
    const n = num(d.n);
    const at = (i: number): StepLit => {
      let s = w.steps.find((x) => x.n === i);
      if (!s) w.steps.push((s = { n: i, name: `step ${i}`, state: "waiting", agents: [], rounds: 0, checks: 0, said: "" }));
      return s;
    };
    if (d.kind === "start") {
      w.state = "running";
      w.steps = (Array.isArray(d.steps) ? d.steps : []).map((s: unknown, i: number) => ({
        n: i + 1, name: str((s as { name?: unknown })?.name ?? s), state: "waiting", agents: [], rounds: 0, checks: 0, said: "" }));
    } else if (d.kind === "step") Object.assign(at(n), { name: str(d.name) || at(n).name, state: str(d.state) || at(n).state, rounds: num(d.rounds) || at(n).rounds });
    else if (d.kind === "agent") {
      const s = at(n);
      if (d.name && !s.agents.includes(str(d.name))) s.agents.push(str(d.name));
      if (s.state === "waiting") s.state = "running";
      s.rounds = Math.max(s.rounds, num(d.round));
      if (d.said) s.said = str(d.said);
    } else if (d.kind === "check") at(n).checks += 1;
    else if (d.kind === "end") w.state = str(d.state) || "done";
  }
  return out;
}

/** The overlay of one session on the map `m`, at `now` (epoch seconds); `plain`: the default map (R17: nothing counted). */
export function overlay(m: OvMap, rows: OvRow[], events: OvEvent[], now: number, opts: { plain?: boolean } = {}): Overlay {
  const where = place(m, rows);
  const groups = new Map<string, OvRow[]>();
  const helpers: Helper[] = [], strangers: Stranger[] = [];
  const kids: Record<string, Kid[]> = {}, flows = new Set(m.boxes.filter((b) => b.workflow).map((b) => b.id));
  const byId = new Map(rows.map((r) => [r.agent_id, r])), drawn = new Map<string, Place>();
  // R17: a tagged child no line brought is drawn from its parent's box (where the parent is drawn, at any depth),
  // never in the box it names: that box started nothing and stays calm, and the row's sender is the box holding it
  const at = (r: OvRow, depth = 0): Place => {
    const p = where.get(r.agent_id)!, up = r.parent ? byId.get(r.parent) : undefined;
    if (drawn.has(r.agent_id) || opts.plain || !r.crew || r.crew.line || !p.box || p.workflow || !up || depth > 24) return drawn.get(r.agent_id) || p;
    const ub = at(up, depth + 1).box;
    drawn.set(r.agent_id, ub ? { ...p, box: ub } : p);
    return drawn.get(r.agent_id)!;
  };
  for (const r of rows) {
    const p = at(r);
    const st = stateOf([r]);
    const isMain = r.agent_id === "main" || (!r.parent && str(r.kind) === "main");
    if (p.box && !isMain && !p.workflow && !flows.has(p.box) && !r.square) { // R15: a named row inside its box
      const unlined = !r.crew?.line;
      // made up: as tagged (R13); untagged (no map, an old run): only a general-purpose or nameless one
      (kids[p.box] = kids[p.box] || []).push({ aid: r.agent_id, made: r.crew ? !!r.crew.made_up : ANY.includes(str(r.name)), agent: str(r.crew?.agent || r.name || r.agent_id),
        model: str(r.model), task: str(r.task), state: st, unlined, off: unlined && !opts.plain, parent: str(r.parent) });
    }
    if (p.workflow && !p.box) continue; // R14: a step of a workflow on no box: its block's row only
    if (!p.box) strangers.push({ aid: r.agent_id, name: str(r.name || r.role || r.agent_id), why: p.why, state: st, ...(r.square ? runEnd([r], st) : {}) });
    else if (p.helper) helpers.push({ aid: r.agent_id, box: p.box, name: str(r.name || r.agent_id), task: str(r.task), state: st, cost: num(r.cost_usd), model: str(r.model),
                                    parent: str(r.parent), ...(r.square ? runEnd([r], st) : {}) }); // S5: a run's ended node's words; 3.6.0.40: and its mark
    else groups.set(p.box, [...(groups.get(p.box) || []), r]);
  }
  const boxes: Record<string, OvBox> = {};
  for (const id of ["main", ...m.boxes.map((b) => b.id)]) {
    const rs = groups.get(id) || [];
    const own = id === "main" ? rs.filter((r) => r.agent_id === "main") : rs;
    const { state, end } = id === "main" ? { state: stateOf(own) === "idle" ? "working" as BoxState : stateOf(own), end: "" } : runEnd(rs, stateOf(rs)); // O2
    boxes[id] = { state, doing: end || doingOf(own, state), cost: spent(rs, rows), agents: rs.map((r) => r.agent_id),
                  models: [...new Set(rs.map((r) => str(r.model)).filter(Boolean))], ...(end ? { end } : {}) };
  }
  const lines: Record<string, LineLit> = {};
  const pulses: Pulse[] = [], gone = new Set<string>(), off = new Map<string, OffHop>();
  const on = new Set(m.lines.map((l) => lineKey(l.from, l.to)));
  let hops = 0;
  for (const { event, data: d } of events) {
    if (event !== "map_hop") continue;
    const from = str(d.from), to = str(d.to), k = lineKey(from, to), t = num(d.t);
    if (!on.has(k) && (d.off || to.startsWith("workflow:") || to.startsWith("made-up:"))) { // R48: kept, never "removed"
      const was = off.get(k) || { from, to, n: 0, sender: from, task: "", t: 0, running: false, off: false };
      if (d.state === "start") off.set(k, { ...was, n: was.n + 1, task: str(d.task), t, running: true, off: !!d.off });
      else if (d.state === "end") off.set(k, { ...was, running: false });
      continue;
    }
    if (!on.has(k)) {
      gone.add(to);
      continue;
    }
    const was = lines[k] || { t: 0, task: "", why: "", background: false, running: false, skipped: "" };
    if (d.state === "skipped") lines[k] = { ...was, skipped: str(d.why) };
    else if (d.state === "start") {
      hops += 1;
      lines[k] = { t, task: str(d.task), why: str(d.why), background: !!d.background, running: true, skipped: "" };
      // a live frame is timed from when this page heard it (`seen`, litStore.ts): the session's clock and this
      // page's are two machines' clocks, and a slow feed would otherwise never show a hand-off; a frame with no
      // `seen` (the tests' folded lists) is timed by its own `t`
      const at = num(d.seen) ? Math.min(num(d.seen), now) : t; // heard between two ticks of `now`: it is now
      if (now - at <= PULSE_S && now >= at) pulses.push({ from, to, task: str(d.task), t, background: !!d.background });
    } else if (d.state === "end") lines[k] = { ...was, running: false };
  }
  const all = Object.values(boxes);
  const blocks = blocksOf(m, rows, events, (aid) => where.get(aid)?.box || "");
  // R17: counted by ROWS: each unlined child once, a workflow's steps once for the block (the verdict of the hop that
  // started it; with no hop seen, a workflow on no box of the map is off it)
  const offCount = opts.plain ? 0 : Object.values(kids).flat().filter((k) => k.off).length +
    Object.values(blocks).filter((b) => (b.off == null ? !b.box : b.off)).length;
  return {
    blocks, kids, off: [...off.values()], offCount,
    boxes, lines, pulses, helpers, strangers, steps: stepsOf(events),
    waiting: Object.entries(boxes).filter(([, b]) => b.state === "waiting").map(([id]) => id).concat(helpers.filter((h) => h.state === "waiting").map((h) => h.box)),
    gone: [...gone].filter((id) => !m.boxes.some((b) => b.id === id)),
    facts: { working: all.filter((b) => b.state === "working").length + helpers.filter((h) => h.state === "working").length,
             waiting: all.filter((b) => b.state === "waiting").length + helpers.filter((h) => h.state === "waiting").length,
             cost: spent(rows, rows), models: [...new Set(rows.map((r) => str(r.model)).filter(Boolean))], hops },
  };
}

/** R4b: the helpers a helper started, at any depth below it (who started whom), in the session's order. */
export function under(helpers: Helper[], aid: string): Helper[] {
  const out: Helper[] = [];
  const walk = (p: string, depth: number) => {
    for (const h of helpers) if (h.parent === p && depth < 24 && !out.includes(h)) (out.push(h), walk(h.aid, depth + 1));
  };
  walk(aid, 0);
  return out;
}

/** R4b: the helpers drawn on the map: those an agent of a box started (one level; a helper's own helpers are "+N"). */
export const firstLevel = (helpers: Helper[]): Helper[] => helpers.filter((h) => !helpers.some((x) => x.aid === h.parent));
