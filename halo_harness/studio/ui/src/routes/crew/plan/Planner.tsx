// Plan a project (3.6.0.28 P1, ruling 1's surface): opened by the door at the top of 2 · Workflows' list, in the
// Workflows stage's main place (Back hands it to the workflow form again; no tab, no key, nothing opens by itself). At
// its top: what it is, this project's plans to open again and New plan; under it the talk (the facts before any call,
// the planner's model, then a new plan's goal and depth, or the round being asked) beside the plan. Before the first
// question the head is on the page whole; an open plan's head is one line (a click shows every fact); nothing is drawn under it before GET planner has answered, so nothing moves when it
// lands (tests/helpers/studio_hold_still.py `planner`).
import { useEffect } from "react";
import { Button } from "../../../lib/ui";
import { HeadFold, HeadLines, ModelRow, NewPlan } from "./PlanHead";
import { PlanDoc } from "./PlanDoc";
import { PlanReview } from "./PlanReview";
import { PlanRound, TurnLine } from "./PlanRound";
import { PlanSetup } from "./PlanSetup";
import * as T from "./plannerWords";
import { closePlanner, loadIndex, newPlan, openPlan, usePlanner, wirePlanFeed } from "./planStore";

function Plans() {
  const plans = usePlanner((s) => s.index?.plans);
  const on = usePlanner((s) => s.view?.name || "");
  return (
    <div className="pl-plans" data-testid="plan-plans">
      <span className="cw-label pl-inline-label">{T.PLANS}</span>
      <Button size="sm" onClick={newPlan} disabled={!on} data-testid="plan-new-btn">{T.NEW_PLAN}</Button>
      {!plans ? <span className="cw-line">{T.READING}</span> : !plans.length ? <span className="cw-line" data-testid="plan-none">{T.NO_PLANS}</span> : null}
      {(plans || []).map((r) => (
        <button key={r.name} type="button" className="pl-row" aria-current={r.name === on} onClick={() => void openPlan(r.name)}
                title={T.rowHover(r)} data-testid="plan-row" data-name={r.name} data-state={r.state}>
          <b className="mono">{r.name}</b> <span className="muted">{r.state} · {r.round_n}/{r.rounds_max}</span>
        </button>
      ))}
    </div>
  );
}

function Talk() {
  const index = usePlanner((s) => s.index);
  const view = usePlanner((s) => s.view);
  const error = usePlanner((s) => s.error);
  const head = view?.head || index?.head;
  if (!head) return <div className="cw-line" data-testid="plan-reading">{error || T.READING}</div>;
  return (
    <>
      {view ? <HeadFold head={head} /> : <><HeadLines head={head} /><ModelRow head={head} /></>}
      {view ? <TurnLine v={view} /> : <NewPlan head={head} />}
      {error && <div className="cw-line" data-tone="bad" data-testid="plan-error">{error}</div>}
      {view?.round && view.state !== "done" && view.turn?.kind !== "review" && <PlanRound v={view} />}
      {view?.plan.state === "finished" && <PlanReview v={view} />}
      {view?.state === "done" && <PlanSetup v={view} />}
    </>
  );
}

export function Planner() {
  const view = usePlanner((s) => s.view);
  useEffect(() => {
    wirePlanFeed();
    void loadIndex();
  }, []);
  return (
    <div className="pl" data-testid="planner" data-state={view?.state || "new"} data-plan={view?.name || undefined}>
      <div className="pl-top">
        <div className="pl-top-words">
          <b className="pl-title">{T.DOOR}</b>
          <span className="cw-line" data-testid="plan-top-line">{T.TOP_LINE}</span>
        </div>
        <Button onClick={closePlanner} data-testid="plan-back">{T.BACK}</Button>
      </div>
      <Plans />
      <div className="pl-cols">
        <section className="pl-talk" aria-label="The talk" data-testid="plan-talk"><Talk /></section>
        <section className="pl-plan" aria-label="The plan" data-testid="plan-doc">
          {view ? <PlanDoc v={view} /> : <div className="cw-line pl-none">The plan fills in here as you answer.</div>}
        </section>
      </div>
    </div>
  );
}
