// The live store (the lib/store pattern; named `fleet` since 3.0.5.0): this harness with its sessions and agent trees (GET live, then the
// feed: sync.ts), one stream per agent (streams.ts), what each agent is doing right now, the lit spawn edges, and the
// choices: the selected agent (the agent inspector follows it), the pinned one (the picture-in-picture mini stream),
// follow. A key is `harness|session|agent`. 3.1.4.0 R2: `scope` narrows the panels to one harness and session (scope.ts;
// Session sets it). Agents -> Live, Session and the shell read this store.
import { useEffect, useMemo, useState } from "react";
import { createStore, useStore, writeLocal } from "../../lib/store";
import { settle, type MotionState } from "../../lib/motion";
import { isGuest, WATCH_ONLY } from "../session/promptWords";
import { markState } from "../crew/live/nowWords";
import { LIVE_STATES, type Activity, type AgentKey, type AgentRef, type AgentRow, type Harness, type LitEdge, type SessionRow, type Stream } from "./types";

export type StreamTab = "thinking" | "working" | "output";
/** 3.6.0.2: where a Stop was asked (the step-in card, Agents' row, the Feed, the palette, the k key): an agent that ended
 *  before the Yes is said there in one line (`ended`). */
export type Door = "card" | "agents" | "feed" | "palette" | "key";
export type Confirm = { what: "stop" | "shutdown"; key: AgentKey; label: string; door?: Door } | null;
/** 3.1.4.0 R2: what the map, the activity, the attention rows and the costs show (scope.ts); {} = every session. */
export type Scope = { harness?: string; session?: string };

export type FleetState = {
  harnesses: Harness[];
  loaded: boolean;
  error: string;
  started: boolean;
  lastFrame: number;
  selected: AgentKey;
  pinned: AgentKey;
  follow: boolean;
  tab: StreamTab;
  columns: "tabs" | "columns";
  streams: Record<AgentKey, Stream>;
  activity: Record<AgentKey, Activity>;
  edges: LitEdge[];
  doneAt: Record<AgentKey, number>;
  /** Bumped to move the keyboard focus into the Steer box. */
  steerFocus: number;
  confirm: Confirm;
  /** A Stop confirmed after its agent ended: where it was asked and when the agent ended (s). */
  ended: { key: AgentKey; door: Door; t: number } | null;
  /** Bumped by each fresh read of the session list (GET live's answer, a sessions frame), never by an agent frame. */
  listReads: number;
  scope: Scope;
  /** 3.1.5.0 R3: the agent whose line the pointer is on in Session's Live column (its map node lights). */
  hover: AgentKey;
};

const OPTS = "halo.studio.fleet.opts";

function readOpts(): Partial<FleetState> {
  try {
    const raw = JSON.parse(localStorage.getItem(OPTS) || "{}");
    return { follow: raw.follow !== false, columns: raw.columns === "columns" ? "columns" : "tabs" };
  } catch {
    return {};
  }
}

export const fleet = createStore<FleetState>({
  harnesses: [],
  loaded: false,
  error: "",
  started: false,
  lastFrame: 0,
  selected: "",
  pinned: "",
  follow: true,
  tab: "thinking",
  columns: "tabs",
  streams: {},
  activity: {},
  edges: [],
  doneAt: {},
  steerFocus: 0,
  confirm: null,
  ended: null,
  listReads: 0,
  scope: {},
  hover: "",
  ...readOpts(),
});

export function useFleet<S>(select: (s: FleetState) => S): S {
  return useStore(fleet, select);
}

export function saveOpts(): void {
  const s = fleet.get();
  writeLocal(OPTS, JSON.stringify({ follow: s.follow, columns: s.columns }));
}

export const NONE: never[] = [];

// -- keys ----------------------------------------------------------------------------
export const keyOf = (h: string, s: string, a: string): AgentKey => `${h}|${s}|${a}`;

export function parseKey(key: AgentKey): { h: string; s: string; a: string } {
  const [h = "", s = "", ...rest] = key.split("|");
  return { h, s, a: rest.join("|") || "main" };
}

export function localId(s: FleetState = fleet.get()): string {
  return s.harnesses.find((h) => h.local)?.id || "";
}

// -- the tree -----------------------------------------------------------------------
/** A session's agents in tree order (each under its parent), with their depth. */
export function treeOf(rows: AgentRow[]): { a: AgentRow; depth: number }[] {
  const ids = new Set(rows.map((r) => r.agent_id));
  const kids = new Map<string, AgentRow[]>();
  for (const r of rows) {
    const p = r.parent && ids.has(r.parent) ? r.parent : "";
    if (!kids.has(p)) kids.set(p, []);
    kids.get(p)!.push(r);
  }
  const out: { a: AgentRow; depth: number }[] = [];
  const walk = (p: string, depth: number) => {
    for (const r of kids.get(p) || []) {
      out.push({ a: r, depth });
      if (depth < 8) walk(r.agent_id, depth + 1);
    }
  };
  walk("", 0);
  return out;
}

/** Every agent of every session, in tree order. */
export function allAgents(s: FleetState): AgentRef[] {
  const out: AgentRef[] = [];
  for (const h of s.harnesses)
    for (const ss of h.sessions || [])
      for (const { a, depth } of treeOf(ss.agents || [])) out.push({ key: keyOf(h.id, ss.session_id, a.agent_id), h, s: ss, a, depth });
  return out;
}

export const isLive = (a: AgentRow) => LIVE_STATES.includes(String(a.state || ""));

/** A session's name: its title, else what its main agent was asked, else the folder, else the id. */
export function sessionTitle(s: SessionRow): string {
  const main = (s.agents || []).find((a) => !a.parent);
  const folder = String(s.cwd || "").replace(/[\\/]+$/, "").split(/[\\/]/).pop();
  const title = String(s.title || main?.task || folder || s.session_id.slice(0, 8));
  return isGuest(s) ? `${title} · ${WATCH_ONLY}` : title; // 3.6.0.25 G: a Claude Code session's name, on every view
}

export function findAgent(s: FleetState, key: AgentKey): AgentRef | null {
  const { h, s: sid, a } = parseKey(key);
  const hh = s.harnesses.find((x) => x.id === h);
  const ss = hh?.sessions.find((x) => x.session_id === sid);
  const row = ss?.agents?.find((x) => x.agent_id === a);
  return hh && ss && row ? { key, h: hh, s: ss, a: row, depth: 0 } : null;
}

export function findSession(s: FleetState, hid: string, sid: string): { h: Harness; s: SessionRow } | null {
  const h = s.harnesses.find((x) => x.id === hid);
  const ss = h?.sessions.find((x) => x.session_id === sid);
  return h && ss ? { h, s: ss } : null;
}

export type Counts = { harnesses: number; sessions: number; agents: number; live: number; attention: number };

export function counts(s: Pick<FleetState, "harnesses">): Counts {
  let sessions = 0, agents = 0, live = 0, attention = 0;
  for (const h of s.harnesses)
    for (const ss of h.sessions || []) {
      sessions += 1;
      if (ss.status === "waiting") attention += 1;
      for (const a of ss.agents || []) {
        agents += 1;
        if (isLive(a)) live += 1;
        if (a.state === "waiting" && ss.status !== "waiting") attention += 1;
      }
    }
  return { harnesses: s.harnesses.length, sessions, agents, live, attention };
}

/** The selected agent's row (null when none), stable between renders. */
export function useSelected(): AgentRef | null {
  const key = useFleet((s) => s.selected);
  const harnesses = useFleet((s) => s.harnesses);
  return useMemo(() => (key ? findAgent({ harnesses } as FleetState, key) : null), [key, harnesses]);
}

/** Now (ms), ticking every `ms` while `on` (elapsed times). */
export function useNow(on: boolean, ms = 1000): number {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    if (!on) return;
    const id = window.setInterval(() => setNow(Date.now()), ms);
    return () => window.clearInterval(id);
  }, [on, ms]);
  return now;
}

// -- state -> motion (lib/motion's vocabulary) --------------------------------------
/** 3.1.5.0 R3: how long a finished agent stays green (it fades out over this) before it settles. */
export const DONE_MS = 10_000;

/** 3.6.0.40: a run's ended node moves as its run ended (nowWords.ts markState): `error` only for a run that failed,
 *  idle for one that ran to its end without a success (`ended`) or was stopped; its row says `failed` for both. */
export function agentMotion(a: AgentRow | undefined, doneAt = 0): MotionState {
  switch (a ? markState(a) : "") {
    case "running":
      return "working";
    case "waiting":
    case "paused":
      return "waiting";
    case "failed":
      return "error";
    case "done":
      return settle(doneAt, DONE_MS);
    case "queued":
    case "stopped":
    case "ended":
      return "idle";
    default:
      return "none";
  }
}

export function sessionMotion(ss: SessionRow): MotionState {
  if (ss.status === "waiting") return "waiting";
  if (ss.busy || ss.status === "busy" || (ss.agents || []).some((a) => a.state === "running")) return "working";
  return "idle";
}

/** The tool in flight from the row's `current` ("Bash: npm test" -> "Bash"), else from the frames. */
export function toolOf(a: AgentRow | undefined, act?: Activity): string {
  const cur = String(a?.current || "");
  if (cur && cur !== "thinking") return cur.split(":")[0].trim();
  return act?.kind === "tool" && act.tool ? act.tool : "";
}
