// The timeline strip of fleet-activity: one lane per live agent over the
// last 5, 15 or 60 minutes; a bar per state in its colour (working cyan,
// waiting / paused amber, done green, failed red, queued faint), each tool
// call a tick; hover says who, what and when; a click selects that agent on
// the map (and the Agent panel follows). Drawn in SVG from the lanes and
// ticks the panels' store keeps (pload.ts). 3.1.4.0 R1: drawn at its real
// width (one SVG unit per px), so the lane names keep their size and their
// 116 px column in a narrow Activity panel instead of shrinking with it.
// 3.1.4.0 R2: the lanes of the agents in scope only (scope.ts: Session's
// harness, or its chosen session). 3.1.7.0 R1: the same strip heads
// Session's Live column with its own props: `scope` (that session's lanes),
// `onPick` (a lane click pins the agent there), `marked` (the lane lit: the
// pinned agent, else the selected one) and `testid`. 3.3.0.0 R6: `extra` sits in
// its bar (Session's Export button); `marked` is the steer's target there. 3.3.16.2: `phases` draws each lane by
// what the agent did (session/phases.ts: thinking, a tool, writing, waiting on you, idle) instead of its states; a
// hover says the phase and its length, a click on a thinking segment calls `onPhase` (Live scrolls to that thought).
// 3.3.16.3: "by group" lists the lanes in Live's groups (routes/agents/live/laneGroups.ts), a title row over each.
// 3.6.0.41 (the gate on v3.6.0.40, 1c): a lane whose row carries its numbers says them on a line under its bars, exact
// (agentNums.ts: "2 turns · 2,593 in · 136 out" for a hand-out worker, "N calls · ..." for any other agent); the lane
// grows by that line, so it never sits over the bars.
import { useEffect, useMemo, useRef, useState, type MouseEvent, type ReactNode, type RefObject } from "react";
import { select } from "./actions";
import { numsLine, numsOf } from "./agentNums";
import { panels, usePanels, type Seg } from "./pstore";
import { sessionsIn, useScope } from "./scope";
import { allAgents, isLive, sessionTitle, useFleet, useNow, type Scope } from "./store";
import type { AgentKey } from "./types";
import { isWorker } from "./watchOnly";
import { byGroup } from "../crew/live/laneGroups";
import { toggleByGroup, useByGroup } from "../crew/live/groupStore";
import { PHASE_WORD, spanWords, type PhaseSeg } from "../session/phases";
import { WORDS } from "../crew/map/truthWords";

const LANE = 28; // 3.6.0.0 R7: a lane row is a control a person clicks (it pins its agent): 28 px tall
const NUMS = 16; // 3.6.0.41: the line under a lane's bars that says its numbers, when its row carries any
const BAR = 12; // a lane's bar, centred in its row
const LABEL_W = 116;
const MIN_W = 300;
const SPANS = [5, 15, 60] as const;

/** The strip's drawable width in px (its box minus the padding), followed as the panel resizes. */
function useWidth(): [RefObject<HTMLDivElement | null>, number] {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(640);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const measure = () => setW(Math.max(MIN_W, Math.floor(el.clientWidth - 12)));
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

type Tip = { x: number; y: number; text: string } | null;

function hhmm(ms: number): string {
  const d = new Date(ms);
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}:${String(d.getSeconds()).padStart(2, "0")}`;
}

/** The bars of one lane inside [from, to]: each segment from its start to the next one's (or now). */
function bars(segs: Seg[], from: number, to: number): { x0: number; x1: number; state: string; t: number }[] {
  const out = [];
  for (let i = 0; i < segs.length; i++) {
    const a = Math.max(from, segs[i].t);
    const b = Math.min(to, i + 1 < segs.length ? segs[i + 1].t : to);
    if (b > a) out.push({ x0: a, x1: b, state: segs[i].state, t: segs[i].t });
  }
  return out;
}

type Props = {
  scope?: Scope; onPick?: (key: AgentKey) => void; marked?: AgentKey; verb?: string; testid?: string; extra?: ReactNode;
  phases?: Map<AgentKey, PhaseSeg[]>; onPhase?: (s: PhaseSeg) => void;
};

export function Timeline({ scope: only, onPick = select, marked, verb = "select it on the map", testid = "fleet-timeline", extra, phases, onPhase }: Props = {}) {
  const harnesses = useFleet((s) => s.harnesses);
  const selected = useFleet((s) => s.selected);
  const lanes = usePanels((s) => s.lanes);
  const ticks = usePanels((s) => s.ticks);
  const span = usePanels((s) => s.span);
  const now = useNow(true, 1000);
  const [tip, setTip] = useState<Tip>(null);
  const [wrap, W] = useWidth();
  const current = useScope();
  const scope = only || current;
  const lit = marked ?? selected;
  const live = useMemo(() => allAgents({ harnesses: sessionsIn(harnesses, scope) } as never).filter((r) => isLive(r.a)), [harnesses, scope]);
  const grouped = useByGroup();
  const rows = useMemo(() => byGroup(live, grouped), [live, grouped]);
  // 3.6.0.41: each row's numbers line ("" for a group's title row or an agent with none) and each row's top
  const lines = useMemo(() => rows.map((row) => (row.r ? numsLine(numsOf(row.r.s, row.r.a)) : "")), [rows]);
  const tops = useMemo(() => lines.reduce((t, l) => [...t, t[t.length - 1] + LANE + (l ? NUMS : 0)], [0]), [lines]);
  const from = now - span * 60_000;
  const x = (t: number) => LABEL_W + ((t - from) / (now - from)) * (W - LABEL_W - 4);
  const height = Math.max(LANE, tops[rows.length]) + 18;
  const hover = (e: MouseEvent, text: string) => {
    const box = (e.currentTarget as SVGElement).ownerSVGElement?.getBoundingClientRect();
    if (box) setTip({ x: e.clientX - box.left + 10, y: e.clientY - box.top + 12, text });
  };
  return (
    <div className="ftl" data-testid={testid}>
      <div className="ftl-bar">
        <span className="rail-label mono">TIMELINE · ONE LANE PER LIVE AGENT</span>
        <span className="spacer" />
        {extra}
        <button className={grouped ? "on" : ""} aria-pressed={grouped} onClick={toggleByGroup} data-testid={`${testid}-by-group`}
                title={`List the lanes in the ${WORDS.feed}'s groups: a title row over the agents of one task or one square`}>by group</button>
        <div className="segmented" role="group" aria-label="How far back">
          {SPANS.map((m) => (
            <button key={m} className={span === m ? "on" : ""} aria-pressed={span === m} onClick={() => panels.update(() => ({ span: m }))} data-testid={`fleet-span-${m}`}>
              {m} min
            </button>
          ))}
        </div>
      </div>
      <div className="ftl-wrap" ref={wrap} onMouseLeave={() => setTip(null)}>
        <svg className="ftl-svg" viewBox={`0 0 ${W} ${height}`} width={W} height={height} role="img" aria-label="Agent timeline">
          {[0, 0.25, 0.5, 0.75, 1].map((k) => {
            const t = from + k * (now - from);
            return (
              <g key={k} className="ftl-grid">
                <line x1={x(t)} x2={x(t)} y1={0} y2={height - 14} />
                <text x={x(t)} y={height - 3} textAnchor={k === 0 ? "start" : k === 1 ? "end" : "middle"}>{k === 1 ? "now" : `-${Math.round((1 - k) * span)}m`}</text>
              </g>
            );
          })}
          {!live.length && <text className="ftl-none" x={LABEL_W} y={13}>no agent is live: a lane appears when one starts</text>}
          {rows.map((row, i) => {
            const y = tops[i];
            if (row.head) return (
              <text key={"g:" + row.head.id} className="ftl-name ftl-group" x={4} y={y + LANE / 2 + 4.5} data-testid="fleet-lane-group" data-group={row.head.id}>
                {`▾ ${row.head.title} · ${row.n}`}
              </text>
            );
            const r = row.r;
            const name = r.a.name || r.a.role || r.a.agent_id;
            const label = r.h.local ? name : `${name}@${(r.h.name || r.h.id).split("@")[0]}`;
            const where = `${r.h.name || r.h.id.slice(0, 8)} · ${sessionTitle(r.s)}`;
            const nums = lines[i];
            return (
              <g key={r.key} className="ftl-lane" data-testid="fleet-lane" data-key={r.key} data-selected={r.key === lit || undefined} onClick={() => onPick(r.key)} role="button" aria-label={`${name}: ${verb}`}>
                <rect className="ftl-hit" x={0} y={y} width={W} height={LANE + (nums ? NUMS : 0)} />
                <text className="ftl-name" x={4} y={y + LANE / 2 + 4.5}>{label.length > 18 ? label.slice(0, 17) + "…" : label}</text>
                {nums && (
                  <text className="ftl-nums" x={4} y={y + LANE + NUMS / 2 + 4} data-testid="fleet-lane-nums"
                        onMouseMove={(e) => hover(e, `${name} · ${nums}\n${isWorker(r.a) ? "its own count, as halo_job gives it" : "its own count, as each model call ends"}`)}>
                    {nums}
                  </text>
                )}
                {phases && (phases.get(r.key) || []).filter((p) => p.t1 > from && p.t0 < now).sort((a, b) => +(a.phase === "thinking") - +(b.phase === "thinking")).map((p) => (
                  <rect key={"p" + p.t0 + p.phase} className="ftl-seg ftl-phase" data-phase={p.phase} data-testid="live-phase" data-n={p.n}
                        x={x(Math.max(from, p.t0))} y={y + (p.phase === "idle" ? LANE / 2 - 1 : (LANE - BAR) / 2)} width={Math.max(p.phase === "thinking" ? 4 : 1.5, x(Math.min(now, p.t1)) - x(Math.max(from, p.t0)))}
                        height={p.phase === "idle" ? 2 : BAR} rx={p.phase === "idle" ? 1 : 2}
                        onMouseMove={(e) => hover(e, `${name} · ${PHASE_WORD[p.phase]} ${spanWords(Math.min(now, p.t1) - p.t0)} from ${hhmm(p.t0)}`)}
                        onClick={(e) => { if (p.n && onPhase) { e.stopPropagation(); onPhase(p); } }} />
                ))}
                {!phases && bars(lanes[r.key] || [], from, now).map((b) => (
                  <rect key={b.t} className="ftl-seg" data-state={b.state} x={x(b.x0)} y={y + (LANE - BAR) / 2} width={Math.max(1.5, x(b.x1) - x(b.x0))} height={BAR} rx={2}
                        onMouseMove={(e) => hover(e, `${name} · ${b.state} since ${hhmm(b.t)}\n${where}`)} />
                ))}
                {!phases && (ticks[r.key] || []).filter((t) => t >= from).map((t, j) => (
                  <line key={j} className="ftl-tick" x1={x(t)} x2={x(t)} y1={y + 4} y2={y + LANE - 4} onMouseMove={(e) => hover(e, `${name} · tool call at ${hhmm(t)}`)} />
                ))}
              </g>
            );
          })}
        </svg>
        {tip && <div className="ftl-tip mono" style={{ left: tip.x, top: tip.y }} data-testid="fleet-timeline-tip">{tip.text}</div>}
      </div>
    </div>
  );
}
