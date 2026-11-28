// Plan a project (3.6.0.28 P1, ruling 10): the plan beside the talk, as the engine keeps it (plan.yaml's data): the
// goal and who it is for, what is known / open / assumed, principles, the spec, decisions, tasks, risks, open questions,
// assumptions, done when, what the plan still lacks (its own list of problems) and where its two files are. Tasks are
// drawn by PlanList's rules (routes/crew/map/PlanList.tsx): one line each, its state a mark AND a word in a column of its
// own width, more than PLAN_ROWS scroll in their own box. Hover = summary (a task's or a decision's card in its title),
// click = detail (its files, check and order; a decision's options and why) unfolded under it.
import { useState, type ReactNode } from "react";
import { PLAN_ROWS } from "../map/planWords";
import * as T from "./plannerWords";
import type { Decision, Task, View } from "./planTypes";

function Section({ label, n, tid, children }: { label: string; n: number; tid: string; children: ReactNode }) {
  return (
    <section className="pl-sec" data-testid={tid} data-n={n}>
      <div className="cw-label">{label}</div>
      {n ? children : <div className="cw-line pl-none">{T.NONE_YET}</div>}
    </section>
  );
}

const Lines = ({ items, tid }: { items: string[]; tid: string }) => (
  <ul className="pl-list">{items.map((t, i) => <li key={i} data-testid={tid}>{t}</li>)}</ul>
);

function TaskRow({ t }: { t: Task }) {
  const [open, setOpen] = useState(false);
  const st = T.taskState(t);
  return (
    <li className="pl-task" data-testid="plan-task" data-id={t.id} data-whole={st.whole || undefined}>
      <button type="button" className="pl-task-btn" aria-expanded={open} onClick={() => setOpen(!open)} title={T.taskHover(t)} data-testid="plan-task-btn">
        <span className="mono pl-task-state" data-testid="plan-task-state"><span aria-hidden="true">{st.mark}</span> {st.word}</span>
        <span className="pl-task-title"><span className="mono muted">{t.id}</span> {t.title}</span>
      </button>
      {open && (
        <div className="pl-detail" data-testid="plan-task-detail">
          <div><span className="muted">files:</span> <span className="mono">{t.files.join(", ") || "none"}</span></div>
          <div><span className="muted">check:</span> {t.check || "none"}</div>
          {t.needs?.length ? <div><span className="muted">after:</span> <span className="mono">{t.needs.join(", ")}</span></div> : null}
        </div>
      )}
    </li>
  );
}

function DecisionRow({ d }: { d: Decision }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="pl-task" data-testid="plan-decision">
      <button type="button" className="pl-task-btn pl-dec-btn" aria-expanded={open} onClick={() => setOpen(!open)}
              title={`${d.question}\nchosen: ${d.chosen}${d.why ? `\nwhy: ${d.why}` : ""}`}>
        <span className="pl-task-title">{d.question} <b>{d.chosen}</b></span>
      </button>
      {open && (
        <div className="pl-detail" data-testid="plan-decision-detail">
          <div><span className="muted">options:</span> {d.options.join(" · ") || "none"}</div>
          {d.why && <div><span className="muted">why:</span> {d.why}</div>}
        </div>
      )}
    </li>
  );
}

export function PlanDoc({ v }: { v: View }) {
  const p = v.plan;
  return (
    <div className="pl-doc" data-testid="plan-doc-body" data-state={p.state}>
      <div className="pl-doc-head">
        <div className="cw-label">{T.SECTION.goal}</div>
        <div className="pl-goal" data-testid="plan-goal-text">{p.goal || T.NONE_YET}</div>
        <div className="cw-line"><span className="muted">{T.SECTION.forWhom}:</span> <span data-testid="plan-for">{p.for_whom || T.NONE_YET}</span></div>
        <div className="mono pl-counts" data-testid="plan-counts">{T.countsLine(v.counts)}</div>
      </div>
      <Section label={T.SECTION.principles} n={p.principles.length} tid="plan-principles"><Lines items={p.principles} tid="plan-principle" /></Section>
      <Section label={T.SECTION.inScope} n={p.spec.in_scope.length} tid="plan-in"><Lines items={p.spec.in_scope} tid="plan-in-item" /></Section>
      <Section label={T.SECTION.outScope} n={p.spec.out_of_scope.length} tid="plan-out"><Lines items={p.spec.out_of_scope} tid="plan-out-item" /></Section>
      <Section label={T.SECTION.decisions} n={p.decisions.length} tid="plan-decisions">
        <ul className="pl-tasks">{p.decisions.map((d, i) => <DecisionRow key={i} d={d} />)}</ul>
      </Section>
      <Section label={T.SECTION.tasks} n={p.tasks.length} tid="plan-tasks">
        <ul className="pl-tasks" data-long={p.tasks.length > PLAN_ROWS || undefined}>{p.tasks.map((t) => <TaskRow key={t.id} t={t} />)}</ul>
      </Section>
      <Section label={T.SECTION.risks} n={p.risks.length} tid="plan-risks"><Lines items={p.risks} tid="plan-risk" /></Section>
      <Section label={T.SECTION.open} n={p.open.length} tid="plan-open"><Lines items={p.open} tid="plan-open-item" /></Section>
      <Section label={T.SECTION.assumptions} n={p.assumptions.length} tid="plan-assumptions">
        <ul className="pl-list">{p.assumptions.map((a, i) => (
          <li key={i} data-testid="plan-assumption" title={a.why}>{a.question} <b>{a.took}</b></li>
        ))}</ul>
      </Section>
      <Section label={T.SECTION.done} n={p.done_when.length} tid="plan-done"><Lines items={p.done_when} tid="plan-done-item" /></Section>
      {p.problems.length > 0 && (
        <section className="pl-sec pl-problems" data-testid="plan-problems">
          <div className="cw-label">{T.SECTION.problems}</div>
          <Lines items={p.problems} tid="plan-problem" />
        </section>
      )}
      <section className="pl-sec" data-testid="plan-files">
        <div className="cw-label">{T.SECTION.files}</div>
        <div className="mono cw-line" data-testid="plan-file">{v.files.plan_yaml}</div>
        <div className="mono cw-line" data-testid="plan-file">{v.files.plan_md}</div>
      </section>
    </div>
  );
}
