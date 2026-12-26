// What the agent tree adds to the Live column (3.1.5.0 R3; the feed's own
// lines are liveFeed.ts): read off the Fleet store on every change, so a GET
// and a frame count alike. A new agent under a parent is a spawn line; an
// agent that finishes hands its last text back as an output block; failed,
// waiting and paused are state lines; a steer sent from Studio (the
// stream's `you` entry) is echoed; a running tool row takes its target from
// the row's `current` ("Bash: git status"). While the Live panel shows
// (`seedBacklog`), each live agent of this harness has its backlog read once
// (`agent_tail`, streams.ts) and its last entries put in by time, before
// anything it did live. The first look at the tree is silent: what was
// already there is not news. 3.1.5.0 R3 follow-up: it reads the tree only
// while the Session section shows (a change that happened away lands when you
// come back), so nothing of it runs for the Fleet page. 3.1.7.0 R1: a steer
// is echoed by its own entry (each `you` entry once), so the first steer to an
// agent nobody had opened (its stream starts with it: the session's main agent
// from the Live column's Steer box) lands as a YOU line at once too. 3.3.0.0 R6: it lands under its target row,
// named for its target ("↳ steer to coder: ...", liveFeed.ts addSteer).
// 3.6.0.44: a line the tree says carries the row's OWN time when the row has one (a spawn its `since`, an end its
// `ended`) and is placed by it (liveFeed.ts addLine `byTime`). A real run on 3.6.0.43's tag ended while another
// section showed: back on Session, each helper that had started away landed as a SPAWN line stamped with that moment,
// after the run's end line, so the Feed's last rows were eleven spawns and the run's end words were out of view. Now
// each lands where it happened and the run's end line stays last. A run's node that ended also says, under its end
// line, the receipt's line that names a check's answer an assessment (`square.assessment`), when one is due.
import { studio } from "../../lib/store";
import { allAgents, findAgent, fleet, isLive, localId } from "../fleet/store";
import { loadTail } from "../fleet/streams";
import type { AgentKey, Entry } from "../fleet/types";
import { onEvent } from "../../lib/events";
import { addLine, addSteer, fromEntry, live, startLive, talkedBack } from "./liveFeed";
import { endAssessment, endWords as squareEnd, holdWords, markState } from "../crew/live/nowWords";
import { onTalk } from "./liveTalk";
import { onThink } from "./liveThink";

const BACKLOG = 40;
const states = new Map<AgentKey, string>();
const echoed = new WeakSet<Entry>();
let since = Infinity; // unix seconds: the column's start (a steer sent before it is not news)
const seeded = new Set<AgentKey>();
let primed = false;
let seeding = false;

const nameOf = (a: { name?: string | null; role?: string | null; agent_id: string }) => a.name || a.role || a.agent_id;

let seenTree: unknown = null;
let seenStreams: unknown = null;

/** 3.6.0.44: a row's own time (unix seconds: its `since`, its `ended`) when it has one, else null. */
const ownTime = (t: unknown): number | null => {
  const n = Number(t);
  return Number.isFinite(n) && n > 0 ? n : null;
};
type TreeLine = Parameters<typeof addLine>[0];
/** One line the tree says: at the row's own time and placed by it (marked `own`), else stamped now and put last. */
function say(l: Omit<TreeLine, "ts">, own: number | null, now: number): void {
  if (own === null) addLine({ ...l, ts: now });
  else addLine({ ...l, ts: own, own: true }, false, true);
}

function onTree(): void {
  const s = fleet.get();
  if (!s.loaded || studio.get().section !== "session") return;
  if (s.harnesses === seenTree && s.streams === seenStreams) return; // a hover or a pin: nothing here changed
  seenTree = s.harnesses;
  seenStreams = s.streams;
  const now = Date.now() / 1000;
  const here = localId(s);
  for (const r of allAgents(s)) {
    const st = String(r.a.state || "");
    const was = states.get(r.key);
    states.set(r.key, st);
    if (!primed || was === st) continue;
    const ended = ownTime((r.a as { ended?: unknown }).ended);
    if (was === undefined && r.a.parent) {
      const parent = (r.s.agents || []).find((x) => x.agent_id === r.a.parent);
      const who = parent ? nameOf(parent) + " spawned" : "spawned";
      // 3.1.9.0 R2: an `auto` member's line says what it runs on and why ("main spawned coder on <model>: <reason>")
      const why = r.a.model_reason ? ` ${r.a.role || nameOf(r.a)} on ${r.a.model || "main's model"}: ${r.a.model_reason}` : parent ? " it" : "";
      say({ key: r.key, kind: "spawn", text: `${who}${why}${r.a.task ? (r.a.model_reason ? " · " : ": ") + r.a.task : ""}` }, ownTime(r.a.since), now);
    } else if (was && squareEnd(r.a)) { // 3.6.0.33 O2: a workflow run's lane ends with the run's end words
      // 3.6.0.40: its STATE line is marked as the run ended (markState), never its row's `failed`; the `failed` the
      // branches below say stays the row's own (any other agent that failed)
      // 3.6.0.44: both are the run's end lines (`runEnd`): they stay last among the lines of their time (liveFeed.ts placeByTime)
      say({ key: r.key, kind: r.a.square?.life === "failed" ? "error" : "state", text: squareEnd(r.a).slice(0, 300), state: markState(r.a), runEnd: true }, ended, now);
      // 3.6.0.44: under it, the receipt's line that names a check's answer an assessment, when one is due
      if (endAssessment(r.a)) say({ key: r.key, kind: "state", text: endAssessment(r.a), state: markState(r.a), runEnd: true }, ended, now);
    } else if (st === "done" && was) {
      const said = live.get().lines.slice(-60).some((l) => l.key === r.key && l.kind === "output");
      if (!said && !talkedBack(r.key)) say({ key: r.key, kind: "output", text: String(r.a.last_text || "done"), state: "done" }, ended, now);
    } else if ((st === "failed" || st === "waiting" || st === "paused" || st === "stopped") && was && !(st === "waiting" && askedNow(r.key))) {
      const text = st === "waiting" ? "waits on you" : st === "paused" ? holdWords(r.a) || "paused: holds at its next step" : st === "stopped" ? "stopped" : `failed${r.a.last_text ? ": " + r.a.last_text : ""}`;
      say({ key: r.key, kind: st === "failed" ? "error" : "state", text: text.slice(0, 300), state: st }, st === "failed" || st === "stopped" ? ended : null, now);
    }
  }
  primed = true;
  targets(s);
  echoes(s);
  if (seeding) backlog(s, here);
}

/** An ask card of `key` just landed: its "waits on you" line would say it twice. */
const askedNow = (key: AgentKey) => live.get().lines.slice(-12).some((l) => l.key === key && l.kind === "ask" && Date.now() - l.t0 < 8000);

/** A running tool row takes its target from the agent row's `current` ("Bash: git status"). */
function targets(s: ReturnType<typeof fleet.get>): void {
  const open = live.get().open;
  const keys = Object.keys(open);
  if (!keys.length) return;
  const patch: Record<number, string> = {};
  for (const r of allAgents(s)) {
    const o = open[r.key];
    const cur = String(r.a.current || "");
    if (!o || !cur.startsWith(o.tool + ":")) continue;
    const line = [...live.get().lines].reverse().find((l) => l.key === r.key && l.kind === "tool" && !l.ended);
    if (line && !line.target) patch[line.n] = cur.slice(o.tool.length + 1).trim();
  }
  if (Object.keys(patch).length) live.update((st) => ({ lines: st.lines.map((l) => (patch[l.n] ? { ...l, target: patch[l.n] } : l)) }));
}

const ticks = new Map<AgentKey, number>();

/** A steer typed in Studio: the stream echoes it (`you`), and so does the column, each entry once (only streams that moved are read). */
function echoes(s: ReturnType<typeof fleet.get>): void {
  for (const [key, st] of Object.entries(s.streams)) {
    if (ticks.get(key) === st.tick) continue;
    ticks.set(key, st.tick);
    for (const e of st.entries) {
      if (!e.you || echoed.has(e)) continue;
      echoed.add(e);
      const ts = Number(e.ts) || Date.now() / 1000;
      const ref = findAgent(s, key);
      if (ts >= since) addSteer(key, String(e.text || ""), ts, ref && ref.a.parent ? nameOf(ref.a) : "main");
    }
  }
}

/** Each live agent of this harness: its backlog once, then its entries before its first live line. */
function backlog(s: ReturnType<typeof fleet.get>, here: string): void {
  for (const r of allAgents(s)) {
    if (r.h.id !== here || seeded.has(r.key)) continue;
    const st = s.streams[r.key];
    if (!st?.loaded) {
      if (isLive(r.a) && !st?.loading) void loadTail(r.key);
      continue;
    }
    seeded.add(r.key);
    // 3.6.0.44: a line the tree placed by the row's own time (`own`) counts by when it LANDED here, as it always did
    // (its time was that moment): the backlog still fills what the agent did before this page first heard of it
    const mine = live.get().lines.filter((l) => l.key === r.key);
    const first = mine.length ? Math.min(...mine.map((l) => (l.own ? l.t0 / 1000 : l.ts))) : Infinity;
    for (const e of st.entries.filter((x) => !x.you && (Number(x.ts) || 0) < first).slice(-BACKLOG)) fromEntry(r.key, e, true);
  }
}

let treeOn = false;

/** Start the column's sources (idempotent): the feed's (liveFeed.ts), then the tree's; `seed` turns the backlog reading on (the Live panel shows). */
export function startLiveTree(seed = false): void {
  startLive();
  if (!treeOn) {
    treeOn = true;
    onEvent("thinking_chunk", onThink); // 3.3.16.2: THINK rows (liveThink.ts) and TALK rows (liveTalk.ts)
    onEvent("agent_talk", onTalk);
    since = Date.now() / 1000 - 1;
    fleet.subscribe(onTree);
    let was = studio.get().section;
    studio.subscribe(() => {
      const now = studio.get().section;
      if (now === was) return;
      was = now;
      if (now === "session") (seenTree = null), onTree();
    });
    onTree();
  }
  if (seed && !seeding) {
    seeding = true;
    seenTree = null; // read the tree again now: the backlogs start
    window.setTimeout(onTree, 0);
  }
}
